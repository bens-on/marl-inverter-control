"""Development-only baseline and centralized reference comparison."""
from pathlib import Path
import sys,json
import numpy as np
ROOT=Path(__file__).resolve().parents[1];sys.path.insert(0,str(ROOT/'src'))
from grid_controller.lv12 import LV12Environment
from grid_controller.lv12_availability import AvailabilityProbe
from grid_controller.lv12_control import fixed_q_actions,actions_from_result,centralized_search,curtailed_kw
from grid_controller.lv12_reference import PassiveReference


def main():
    cases=[dict(id='light_full_sun',load=[.2]*12,solar=[1.]*12),
           dict(id='moderate_full_sun',load=[.5]*12,solar=[1.]*12),
           dict(id='uneven_houses',load=[.65,.2,.6,.15,.55,.1,.5,.1,.4,.05,.3,.05],solar=[.65,1,.7,1,.75,1,.8,1,.85,1,.9,1]),
           dict(id='low_solar_demand',load=[1.]*12,solar=[.15]*12)]
    rows=[];ref=PassiveReference()
    for case in cases:
        env=LV12Environment();env.reset('external','line_to_line');env.solve(case['load'],case['solar'])
        available=AvailabilityProbe(env.pv_specs).measure(case['solar']);baselines=[];starts=[]
        for policy in ('unity','volt_var','volt_watt','combined'):
            base=LV12Environment();base.reset(policy,'line_to_line');result=base.solve(case['load'],case['solar'])
            row=dict(policy=policy,result=result)
            if result['success']:
                row['curtailed_kw']=curtailed_kw(result,available);starts.append(actions_from_result(env,result))
            baselines.append(row)
        for q in (-1.,-.5,0.,.5,1.):
            actions=fixed_q_actions(env,available,q);r=env.dispatch(actions)
            baselines.append(dict(policy=f'fixed_q_{q:+.1f}',actions=actions.tolist(),result=r,
                                  curtailed_kw=curtailed_kw(r,available) if r['success'] else None))
            starts.append(actions)
        best=centralized_search(env,available,starts,maxiter=50)
        uniform=centralized_search(env,available,starts,maxiter=80,uniform=True)
        uniform['reference']=ref.verify(uniform['result'],case['load'])
        best['reference']=ref.verify(best['result'],case['load'])
        if best['reference']['max_voltage_error_pu']>1e-5:raise AssertionError('Independent replay failed')
        rows.append(dict(scenario=case,available_ac_kw=available,baselines=baselines,centralized=best,uniform_reference=uniform))
        print(case['id'],'feasible',best['feasible'],'curtailed kW',best['curtailed_kw'],'exceedance',best['result']['worst_exceedance_pu'],'solves',best['evaluations'],flush=True)
    out=ROOT/'results/lv12';out.mkdir(parents=True,exist_ok=True)
    (out/'reference_comparison.json').write_text(json.dumps(dict(status='declared synthetic development cases; no final test or learned policy',cases=rows),indent=2,allow_nan=False)+'\n')


if __name__=='__main__':main()
