"""Static HTML poster from the saved evaluation. Does not retrain."""
import json
from pathlib import Path
import matplotlib
matplotlib.use('Agg')
import matplotlib.pyplot as plt
import numpy as np
import torch
from grid_controller.marl import ROOT, Actor, Environment
from grid_controller.core import volt_var

POLICIES = ('unity', 'volt_var', 'learned')


def thermal_example():
    checkpoint = torch.load(ROOT / 'models/three_agents.pt', weights_only=True)
    actor = Actor()
    actor.load_state_dict(checkpoint['actor'])
    actor.eval()
    env = Environment()
    rows = []
    for load, solar in ((1.0, 0.5), (1.35, 0.05), (0.75, 1.0)):
        for name in POLICIES:
            obs, _ = env.reset(load, solar)
            if name == 'learned':
                with torch.no_grad():
                    actions = actor.act(torch.tensor(obs)).numpy()
            elif name == 'volt_var':
                actions = np.array([[1, volt_var(o[0])] for o in obs])
            else:
                actions = np.array([[1, 0.0]] * 3)
            _, info = env.step(actions)
            rows.append(dict(load=load, solar=solar, policy=name,
                             exceedance=info['worst_exceedance_pu'],
                             loading=info['max_loading_pu']))
    return rows


def main():
    evaluation = json.loads((ROOT / 'results/experiment_v1/evaluation.json').read_text())
    grouped = {}
    for row in evaluation['summary']:
        if row['policy'] not in POLICIES:
            continue
        grouped.setdefault((row['split'], row['policy']), []).append(row)
    summary = []
    for (split, policy), rows in grouped.items():
        summary.append(dict(
            split=split, policy=policy, attempted=rows[0]['attempted'], failed=rows[0]['failed'],
            violation_fraction_of_attempted=float(np.mean([r['violation_fraction_of_attempted'] for r in rows])),
            mean_worst_exceedance_pu=float(np.mean([r['mean_worst_exceedance_pu'] for r in rows])),
            mean_losses_kw=float(np.mean([r['mean_losses_kw'] for r in rows])),
        ))
    thermal = thermal_example()
    out = ROOT / 'report'
    out.mkdir(parents=True, exist_ok=True)
    fig, ax = plt.subplots(figsize=(8, 3.2))
    labels, values = [], []
    for split, title in (('core_evaluation', 'Core'), ('stress_evaluation', 'Stress')):
        for policy in POLICIES:
            row = next(item for item in summary if item['split'] == split and item['policy'] == policy)
            labels.append(f'{title}\n{policy.replace("_", " ")}')
            values.append(100 * row['violation_fraction_of_attempted'])
    ax.bar(labels, values, color=['#9aa0a6', '#1f7a4d', '#9a3412'] * 2)
    ax.set(ylabel='Cases outside 0.95–1.05 pu (%)', ylim=(0, 105),
           title='Held-out synthetic snapshots. Learned result is the three-seed mean.')
    fig.savefig(out / 'violation_comparison.png', dpi=140)
    plt.close(fig)

    def cell(text):
        return f'<td>{text}</td>'

    body = []
    for row in summary:
        body.append('<tr>' + ''.join(cell(x) for x in (
            row['split'].replace('_', ' '), row['policy'], row['attempted'], row['failed'],
            f"{100*row['violation_fraction_of_attempted']:.1f}%",
            f"{row['mean_worst_exceedance_pu']:.4f}",
            f"{row['mean_losses_kw']:.1f}",
        )) + '</tr>')
    thermal_rows = []
    for row in thermal:
        thermal_rows.append('<tr>' + ''.join(cell(x) for x in (
            row['load'], row['solar'], row['policy'],
            f"{row['exceedance']:.4f}", f"{row['loading']:.3f}",
        )) + '</tr>')
    html = f'''<!DOCTYPE html>
<html lang="en"><head><meta charset="utf-8"><title>Inverter voltage control</title>
<style>
body {{ font-family: Georgia, serif; max-width: 920px; margin: 32px auto; color: #1c1917; }}
h1 {{ font-size: 28px; margin-bottom: 0; }}
p {{ line-height: 1.45; }}
table {{ border-collapse: collapse; width: 100%; margin: 12px 0 24px; }}
td, th {{ border-bottom: 1px solid #d6d3d1; text-align: left; padding: 6px 8px; font-size: 14px; }}
img {{ width: 100%; }}
.note {{ font-size: 14px; color: #44403c; }}
</style></head><body>
<h1>Learned inverter control did not beat Volt–VAR</h1>
<p>Three PV inverters at buses 6, 18, and 33 on the Baran–Wu 33-bus feeder. Actions are active and reactive power. The shared reward penalizes voltage-band violations and unused solar. Training is one-step and centralized; execution uses only local measurements.</p>
<img src="violation_comparison.png" alt="Violation rates for unity, Volt–VAR, and learned control">
<table>
<tr><th>Set</th><th>Controller</th><th>Cases</th><th>Failed solves</th><th>Outside band</th><th>Mean worst exceedance (pu)</th><th>Mean losses (kW)</th></tr>
{''.join(body)}
</table>
<p>On the core set, Volt–VAR and the learned policies both leave 25% of cases outside the band. Unity power factor leaves 86%. On the heavy-load stress set, every controller leaves every case outside the band. The learned actors mostly request positive reactive power.</p>
<h2>Study current limit</h2>
<p class="note">case33bw has no branch ampacities. Every in-service line is given one study rating: 1.5 times the largest no-PV base-case current. The number below is the highest line current divided by that rating. The trained reward did not include it.</p>
<table>
<tr><th>Load</th><th>Solar</th><th>Controller</th><th>Voltage exceedance (pu)</th><th>Max study loading (pu)</th></tr>
{''.join(thermal_rows)}
</table>
<p class="note">OpenDSSDirect is the solver. PyDSS, measured load and solar profiles, and time-series control are not part of this result. A separate audit found no verified case on this placement where different inverter actions are required.</p>
</body></html>
'''
    (out / 'poster.html').write_text(html)
    print('Wrote', out / 'poster.html')


if __name__ == '__main__':
    main()
