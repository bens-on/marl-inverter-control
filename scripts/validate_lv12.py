"""Tolerance/algorithm audit and independent fixed-P/Q numerical reference."""
from pathlib import Path
import sys,json
import numpy as np
ROOT=Path(__file__).resolve().parents[1];sys.path.insert(0,str(ROOT/'src'))
from grid_controller.lv12 import LV12Environment
from grid_controller.lv12_reference import PassiveReference


def main():
    ref=PassiveReference();rows=[]
    for load in (0.,.2,1.):
        for policy in ('unity','volt_var','volt_watt','combined'):
            for monitoring in ('supplied','line_to_line'):
                for label,tol,ctrl,algorithm in [('source_tolerances',1e-4,.025,'normal'),
                                                ('tight',1e-8,1e-5,'normal'),('tighter_newton',1e-9,1e-6,'newton')]:
                    env=LV12Environment(tolerance=tol,control_tolerance=ctrl,algorithm=algorithm)
                    env.reset(policy,monitoring)
                    # Original source uses 1e-4 voltage-change tolerance, .025 P/Q.
                    if label=='source_tolerances' and policy!='unity':
                        names=[{'volt_var':'vv_control','volt_watt':'vw_control','combined':'vv_vw_control'}[policy]] if monitoring=='supplied' else [f'll_{i}' for i in range(12)]
                        for name in names:env.engine.Text.Command(f'edit InvControl.{name} VoltageChangeTolerance=.0001')
                    r=env.solve(load,1)
                    row=dict(load=load,solar=1,setting=label,**r)
                    if r['success']:row['reference']=ref.verify(r,load)
                    rows.append(row)
    sensitivity=[]
    for vmax in (1.1,1.1001,1.2):
        env=LV12Environment(tolerance=1e-9,max_iterations=1000)
        env.reset('unity','line_to_line')
        for name in env.pvs:env.engine.Text.Command(f'edit PVSystem.{name} Vmaxpu={vmax}')
        r=env.solve(0,1)
        sensitivity.append(dict(vmaxpu=vmax,diagnostic_only=True,**r))
    mixed=[]
    for tolerance,algorithm in ((1e-8,'normal'),(1e-9,'normal'),(1e-9,'newton')):
        env=LV12Environment(tolerance=tolerance,algorithm=algorithm,max_iterations=1000)
        env.reset('external','line_to_line');load=np.linspace(.2,.6,12);env.solve(load,.8)
        r=env.dispatch(np.array([[.8,(-1)**i*.4] for i in range(12)]))
        entry=dict(tolerance=tolerance,algorithm=algorithm,**r)
        if r['success']:entry['reference']=ref.verify(r,load)
        mixed.append(entry)
    errors=[r['reference']['max_voltage_error_pu'] for r in rows if 'reference' in r]
    comparisons=[]
    for load in (0.,.2,1.):
        for policy in ('unity','volt_var','volt_watt','combined'):
            pair=[r for r in rows if r['load']==load and r['policy']==policy and r['monitoring']=='line_to_line' and r['setting'] in ('tight','tighter_newton')]
            if all(r['success'] for r in pair):
                comparisons.append(dict(load=load,policy=policy,max_voltage_delta_pu=max(abs(pair[0]['household_voltage_pu'][k]-pair[1]['household_voltage_pu'][k]) for k in pair[0]['household_voltage_pu'])))
    report=dict(status='numerical cross-check only; supplier confirmation and independent model/engine reproduction pending',
                reference_scope='Separate current-injection solver, shared OpenDSS-exported passive network/source, fixed delivered PV P/Q and voltage-dependent load model',
                max_reference_error_pu=max(errors),tight_solver_comparisons=comparisons,
                cases=rows,voltage_model_sensitivity=sensitivity,mixed_q_sensitivity=mixed)
    out=ROOT/'results/lv12';out.mkdir(parents=True,exist_ok=True)
    (out/'validation.json').write_text(json.dumps(report,indent=2,allow_nan=False)+'\n')
    print('Reference max error',max(errors),'successful',len(errors),'of',len(rows))
    print('Tight algorithm/tolerance max delta',max(r['max_voltage_delta_pu'] for r in comparisons))
    if max(errors)>1e-5:raise AssertionError('Numerical reference mismatch')


if __name__=='__main__':main()
