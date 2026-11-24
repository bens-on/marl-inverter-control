"""Audit supplied and explicit L-L controls on declared diagnostic snapshots."""
import argparse
import json
from pathlib import Path
import sys
ROOT = Path(__file__).resolve().parents[1]
sys.path.insert(0, str(ROOT/'src'))
from grid_controller.lv12 import LV12Environment


def main():
    parser = argparse.ArgumentParser(description=__doc__)
    parser.add_argument('--output', type=Path, default=ROOT/'results/lv12')
    args = parser.parse_args()
    args.output.mkdir(parents=True, exist_ok=True)
    env = LV12Environment()
    original = env.reset()
    inventory = env.inventory()
    rows = []
    for load in (0., .2, .5, 1.):
        for solar in (.0, .5, 1.):
            for monitoring in ('supplied', 'line_to_line'):
                for policy in ('unity', 'volt_var', 'volt_watt', 'combined'):
                    try:
                        env.reset(policy, monitoring)
                        result = env.solve(load, solar)
                    except RuntimeError as error:
                        result = dict(success=False, error=str(error), policy=policy, monitoring=monitoring)
                    rows.append(dict(load_multiplier=load, irradiance_kw_m2=solar, **result))
    # Compare delivered AC output to unity at the same operating point. This is
    # not intrinsic curtailment: voltage-dependent conversion can affect output.
    for row in rows:
        unity = next(x for x in rows if x['policy']=='unity' and x['monitoring']==row['monitoring']
                     and x['load_multiplier']==row['load_multiplier'] and x['irradiance_kw_m2']==row['irradiance_kw_m2'])
        if row['success'] and unity['success']:
            row['delivered_p_reduction_vs_unity_kw'] = unity['total_p_kw']-row['total_p_kw']
    report = dict(status='diagnostic snapshots; not a paper replication or time-series evaluation',
                  study_voltage_band=[.95,1.05], strict_tolerance_pu=1e-6,
                  secondary_reference_upper_voltage_pu=1.058,
                  supplied_source_snapshot=original, inventory=inventory, cases=rows)
    (args.output/'baseline_audit.json').write_text(json.dumps(report, indent=2, allow_nan=False)+'\n')
    for monitoring in ('supplied','line_to_line'):
        for policy in ('unity','volt_var','volt_watt','combined'):
            cases=[r for r in rows if r['monitoring']==monitoring and r['policy']==policy]
            print(monitoring, policy, 'successful', sum(r['success'] for r in cases), '/', len(cases),
                  'voltage_and_transformer_feasible',sum(r['success'] and r['worst_exceedance_pu']<=1e-6 and r['max_transformer_loading_pu']<=1.+1e-6 for r in cases))
    print('Saved',args.output/'baseline_audit.json')


if __name__=='__main__':
    main()
