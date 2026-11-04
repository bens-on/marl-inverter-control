"""Replay coordination-gap witnesses and refuse overstated collections."""
from centralized_reference import ROOT, search
from grid_controller.adaptive_scenarios import SpatialEnvironment
from grid_controller.core import volt_var
import numpy as np
import json
import matplotlib.pyplot as plt

UNIFORM = [(p, q) for p in (1.0, 0.5) for q in (-1.0, -0.5, 0.0, 0.5, 1.0)]
VIOLATION = 0.005
BUSES = (6, 18, 33)


class FixedAcrossCases:
    def __init__(self, cases):
        self.cases = cases
        self.env = SpatialEnvironment()

    def step(self, actions):
        results = []
        for case in self.cases:
            self.env.reset(case)
            _, result = self.env.step(actions)
            results.append(result)
        voltages = sum((result['voltages'] for result in results), [])
        return -sum(result['worst_exceedance_pu'] for result in results), dict(
            voltages=voltages,
            curtailment=float(np.mean([result['curtailment'] for result in results])),
            worst_exceedance_pu=float(max(result['worst_exceedance_pu'] for result in results)),
        )


def uniform_actions(p, q):
    return np.array([[p, q]] * 3, dtype=float)


def local_actions(voltages):
    return np.array([[1.0, volt_var(voltages[b - 1])] for b in BUSES], dtype=float)


def heterogeneous(actions):
    a = np.asarray(actions, dtype=float)
    return float(np.ptp(a[:, 1])) >= 0.25 or (np.any(a[:, 0] < 0.99) and np.any(a[:, 0] >= 0.99))


def main():
    manifest = json.loads((ROOT / 'configs/adaptive_witnesses.json').read_text())
    audit = json.loads((ROOT / 'results/coordination_gap/report.json').read_text())
    selected = manifest['selected']
    env = SpatialEnvironment()
    rows = []
    if selected:
        for entry in selected:
            case = entry['scenario']
            voltages = env.reset(case)
            for p, q in UNIFORM:
                _, result = env.step(uniform_actions(p, q))
                env.verify(result)
                if result['worst_exceedance_pu'] <= VIOLATION:
                    raise AssertionError(f'Uniform P={p} Q={q} no longer fails on {case["id"]}')
                rows.append(dict(id=case['id'], policy=f'p{p}_q{q}', **result))
            _, local = env.step(local_actions(voltages))
            env.verify(local)
            if local['worst_exceedance_pu'] <= VIOLATION:
                raise AssertionError(f'Local Volt–VAR no longer fails on {case["id"]}')
            rows.append(dict(id=case['id'], policy='local_volt_var', **local))
            _, coordinated = env.step(entry['coordinated']['actions'])
            if coordinated['worst_exceedance_pu'] > 1e-6:
                raise AssertionError('Witness no longer feasible')
            if env.verify(coordinated) > 1e-6:
                raise AssertionError('Independent power-flow mismatch')
            if not heterogeneous(entry['coordinated']['actions']):
                raise AssertionError('Witness action is not heterogeneous')
            rows.append(dict(id=case['id'], policy='coordinated', reference_error_pu=env.verify(coordinated), **coordinated))
        aggregate = FixedAcrossCases([entry['scenario'] for entry in selected])
        starts = [np.array(entry['coordinated']['actions']) for entry in selected]
        starts += [uniform_actions(1, q) for q in (-1, 0, 1)]
        fixed = search(aggregate, starts, 'voltage')
        if fixed['worst_exceedance_pu'] <= 1e-6:
            raise AssertionError('One fixed joint action solves the collection')
        q = np.array([entry['coordinated']['q_kvar'] for entry in selected])
        if not (np.any(q > 50) and np.any(q < -50)):
            raise AssertionError('Collection lacks both injection and absorption')
    out = ROOT / 'results/adaptive_verification'
    out.mkdir(parents=True, exist_ok=True)
    payload = dict(
        collection_accepted=bool(selected) and manifest.get('collection_accepted', True),
        selected_count=len(selected),
        audit=audit,
        rows=rows,
    )
    (out / 'report.json').write_text(json.dumps(payload, indent=2))
    fig, ax = plt.subplots(figsize=(8, 4), layout='constrained')
    counts = audit.get('status_counts', {})
    names = list(counts)
    values = [counts[name] for name in names] or [0]
    ax.bar(names or ['none'], values)
    ax.set(ylabel='Candidates', title='Coordination-gap audit outcomes\nAccepted only if constants and Volt–VAR fail and search helps')
    fig.savefig(out / 'comparison.png', dpi=160)
    plt.close(fig)
    if selected:
        print('Verified', len(selected), 'coordination witnesses.')
    else:
        print('No coordination witnesses. Local Volt–VAR or a uniform setting already meets the band wherever search does.')
        print('Audit status counts', counts)


if __name__ == '__main__':
    main()
