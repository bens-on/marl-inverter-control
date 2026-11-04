"""Bounded search for cases where constants and local Volt–VAR fail.

Selection is diagnostic. Search results are not learned coordination.
"""
from pathlib import Path
import json
import sys
import os
import numpy as np

ROOT = Path(__file__).resolve().parents[1]
sys.path.insert(0, str(ROOT / 'src'))
os.environ.setdefault('MPLCONFIGDIR', str(ROOT / 'results/.matplotlib'))

from centralized_reference import search
from grid_controller.adaptive_scenarios import SpatialEnvironment
from grid_controller.core import volt_var

UNIFORM = [(p, q) for p in (1.0, 0.5) for q in (-1.0, -0.5, 0.0, 0.5, 1.0)]
VIOLATION = 0.005
TARGET = 3
CANDIDATE_CAP = 120
BUSES = (6, 18, 33)


def uniform_actions(p, q):
    return np.array([[p, q]] * 3, dtype=float)


def local_volt_var(voltages):
    return np.array([[1.0, volt_var(voltages[b - 1])] for b in BUSES], dtype=float)


def worst(env, actions):
    _, result = env.step(actions)
    return float(result['worst_exceedance_pu']), result


def heterogeneous(actions):
    a = np.asarray(actions, dtype=float)
    return float(np.ptp(a[:, 1])) >= 0.25 or (np.any(a[:, 0] < 0.99) and np.any(a[:, 0] >= 0.99))


def constants_fail(env):
    worsts = {}
    for p, q in UNIFORM:
        exceedance, _ = worst(env, uniform_actions(p, q))
        worsts[f'p{p}_q{q}'] = exceedance
        if exceedance <= VIOLATION:
            return False, worsts
    return True, worsts


def evaluate_case(env, case, rng):
    voltages = env.reset(case)
    ok, constant_worsts = constants_fail(env)
    if not ok:
        return dict(status='constant_ok', constants=constant_worsts)
    local = local_volt_var(voltages)
    local_ex, local_result = worst(env, local)
    if local_ex <= VIOLATION:
        return dict(status='volt_var_ok', constants=constant_worsts, local_exceedance=local_ex)
    starts = [uniform_actions(p, q) for p, q in UNIFORM] + [local]
    starts += [np.column_stack((rng.uniform(0, 1, 3), rng.uniform(-1, 1, 3))) for _ in range(4)]
    result = search(env, starts, 'voltage')
    result['reference_error_pu'] = env.verify(result)
    if result['worst_exceedance_pu'] > 1e-6:
        return dict(status='search_infeasible', constants=constant_worsts, local_exceedance=local_ex)
    if not heterogeneous(result['actions']):
        return dict(
            status='homogeneous_solution',
            constants=constant_worsts,
            local_exceedance=local_ex,
            coordinated=result,
        )
    return dict(
        status='accepted_candidate',
        constants=constant_worsts,
        local_exceedance=local_ex,
        local_volt_var=dict(actions=local.tolist(), **local_result),
        coordinated=result,
    )


def sample_high_pv(rng, index):
    # Oppose a high-PV path with a sagging no-PV lateral.
    loads = [
        float(rng.uniform(0.2, 0.7)),
        float(rng.choice((rng.uniform(0.15, 0.45), rng.uniform(1.2, 1.7)))),
        float(rng.uniform(1.3, 1.9)),
        float(rng.uniform(0.15, 0.55)),
        float(rng.choice((rng.uniform(0.15, 0.45), rng.uniform(1.2, 1.7)))),
    ]
    if index % 2:
        loads[2], loads[3] = loads[3], loads[2]
    solar = [float(rng.uniform(0.75, 1.0)), float(rng.uniform(0.75, 1.0)), float(rng.uniform(0.2, 0.7))]
    if index % 3 == 1:
        solar = [solar[2], solar[0], solar[1]]
    if index % 3 == 2:
        solar = [solar[1], solar[2], solar[0]]
    return dict(
        id=f'gap_hpv_{index:03}',
        source_pu=float(rng.uniform(1.00, 1.04)),
        regional_load=np.round(loads, 3).tolist(),
        solar=np.round(solar, 3).tolist(),
        pv_nameplate_kw=800,
        inverter_kva=1000,
        variant='800kw_1000kva',
    )


def sample_low_headroom(rng, index):
    loads = [
        float(rng.uniform(0.25, 0.8)),
        float(rng.uniform(0.2, 1.6)),
        float(rng.uniform(1.2, 1.9)),
        float(rng.uniform(0.2, 0.8)),
        float(rng.uniform(0.2, 1.6)),
    ]
    solar = np.round(rng.uniform(0.85, 1.0, 3), 3).tolist()
    if index % 2:
        solar[2] = float(np.round(rng.uniform(0.15, 0.45), 3))
    return dict(
        id=f'gap_lowh_{index:03}',
        source_pu=float(rng.uniform(1.01, 1.04)),
        regional_load=np.round(loads, 3).tolist(),
        solar=solar,
        pv_nameplate_kw=950,
        inverter_kva=1000,
        variant='950kw_1000kva_low_headroom',
    )


def original_rating_extremes():
    """Original 400 kW / 500 kVA sites with sagging no-PV laterals."""
    return [
        dict(
            id='orig_heavy_nopv_laterals',
            source_pu=1.0,
            regional_load=[0.2, 0.15, 1.9, 2.0, 1.8],
            solar=[0.2, 1.0, 0.2],
            pv_nameplate_kw=400,
            inverter_kva=500,
            variant='400kw_500kva_original',
        ),
        dict(
            id='orig_heavy_main_and_nopv',
            source_pu=1.0,
            regional_load=[0.3, 1.8, 1.9, 1.9, 0.2],
            solar=[0.2, 0.2, 1.0],
            pv_nameplate_kw=400,
            inverter_kva=500,
            variant='400kw_500kva_original',
        ),
        dict(
            id='orig_heavy_ends',
            source_pu=1.0,
            regional_load=[1.6, 0.2, 1.9, 0.2, 1.6],
            solar=[0.2, 1.0, 0.2],
            pv_nameplate_kw=400,
            inverter_kva=500,
            variant='400kw_500kva_original',
        ),
    ]


def designed_cases():
    return original_rating_extremes() + [
        dict(
            id='designed_sag_lateral_high_far_pv',
            source_pu=1.02,
            regional_load=[0.35, 0.25, 1.75, 0.3, 1.45],
            solar=[0.3, 1.0, 0.25],
            pv_nameplate_kw=800,
            inverter_kva=1000,
            variant='800kw_1000kva',
        ),
        dict(
            id='designed_high_bus18_low_bus33',
            source_pu=1.03,
            regional_load=[0.4, 0.2, 1.6, 1.6, 1.55],
            solar=[0.95, 1.0, 0.2],
            pv_nameplate_kw=800,
            inverter_kva=1000,
            variant='800kw_1000kva',
        ),
        dict(
            id='designed_curtail_far_support_lower',
            source_pu=1.04,
            regional_load=[0.3, 0.2, 0.35, 0.35, 1.6],
            solar=[1.0, 1.0, 0.35],
            pv_nameplate_kw=950,
            inverter_kva=1000,
            variant='950kw_1000kva_low_headroom',
        ),
        dict(
            id='designed_absorb_18_inject_33',
            source_pu=1.035,
            regional_load=[0.45, 0.15, 1.7, 0.25, 1.5],
            solar=[0.4, 1.0, 0.25],
            pv_nameplate_kw=950,
            inverter_kva=1000,
            variant='950kw_1000kva_low_headroom',
        ),
    ]


def transfer_fails(env, selected):
    if len(selected) < 2:
        return False
    for i, a in enumerate(selected):
        for j, b in enumerate(selected):
            if i == j:
                continue
            env.reset(b['scenario'])
            exceedance, _ = worst(env, np.array(a['coordinated']['actions']))
            if exceedance > VIOLATION:
                return True
    return False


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


def signs_cover_both(selected):
    q = np.array([entry['coordinated']['q_kvar'] for entry in selected])
    return bool(np.any(q > 50) and np.any(q < -50))


def collection_ok(env, selected, rng):
    if len(selected) < TARGET:
        return False, 'fewer than three accepted scenarios'
    if not signs_cover_both(selected):
        return False, 'collection lacks both injection and absorption'
    if not transfer_fails(env, selected):
        return False, 'one coordinated action still transfers to every other case'
    aggregate = FixedAcrossCases([entry['scenario'] for entry in selected])
    starts = [np.array(entry['coordinated']['actions']) for entry in selected]
    starts += [uniform_actions(1, q) for q in (-1, 0, 1)]
    starts += [np.column_stack((rng.uniform(0, 1, 3), rng.uniform(-1, 1, 3))) for _ in range(4)]
    fixed = search(aggregate, starts, 'voltage')
    if fixed['worst_exceedance_pu'] <= 1e-6:
        return False, dict(reason='one fixed joint action solves the collection', actions=fixed['actions'])
    return True, dict(best_fixed_actions=fixed['actions'], best_fixed_exceedance=fixed['worst_exceedance_pu'])


def run_pass(env, cases, rng, audit, selected):
    for case in cases:
        if len(audit) >= CANDIDATE_CAP or len(selected) >= TARGET:
            return
        try:
            outcome = evaluate_case(env, case, rng)
        except RuntimeError as error:
            audit.append(dict(scenario=case, status='solve_failed', error=str(error)))
            continue
        audit.append(dict(scenario=case, **{k: v for k, v in outcome.items() if k != 'coordinated' or outcome['status'] != 'accepted_candidate'}))
        if outcome['status'] == 'accepted_candidate':
            selected.append(dict(
                scenario=case,
                constants=outcome['constants'],
                local_exceedance=outcome['local_exceedance'],
                baselines={'local_volt_var': outcome['local_volt_var']},
                coordinated=outcome['coordinated'],
            ))
            print('CANDIDATE', case['id'], 'Q', np.round(outcome['coordinated']['q_kvar'], 1),
                  'P', np.round(outcome['coordinated']['p_kw'], 1),
                  'local', outcome['local_exceedance'], flush=True)


def main():
    rng = np.random.default_rng(20261103)
    env = SpatialEnvironment()
    audit = []
    selected = []
    designed = designed_cases()
    run_pass(env, designed, rng, audit, selected)
    remaining = max(0, CANDIDATE_CAP - len(audit))
    high_pv = [sample_high_pv(rng, i) for i in range(min(70, remaining))]
    run_pass(env, high_pv, rng, audit, selected)
    low_headroom_used = False
    if len(selected) < TARGET and len(audit) < CANDIDATE_CAP:
        low_headroom_used = True
        extra = [sample_low_headroom(rng, i) for i in range(CANDIDATE_CAP - len(audit))]
        run_pass(env, extra, rng, audit, selected)
    ok, collection = collection_ok(env, selected, np.random.default_rng(77)) if selected else (False, 'no accepted candidates')
    if not ok:
        selected = []
    out = ROOT / 'results/coordination_gap'
    out.mkdir(parents=True, exist_ok=True)
    payload = dict(
        candidate_cap=CANDIDATE_CAP,
        examined=len(audit),
        low_headroom_pass=low_headroom_used,
        collection_accepted=ok,
        collection=collection,
        selected=selected,
        status_counts={},
    )
    for row in audit:
        payload['status_counts'][row['status']] = payload['status_counts'].get(row['status'], 0) + 1
    (out / 'audit.json').write_text(json.dumps(dict(candidates=audit, **payload), indent=2))
    (out / 'report.json').write_text(json.dumps(payload, indent=2))
    print('examined', len(audit), 'accepted', len(selected), 'collection', ok, collection)


if __name__ == '__main__':
    main()
