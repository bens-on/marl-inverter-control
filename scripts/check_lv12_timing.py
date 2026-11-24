"""Subdivide held intervals to check replay timing, energy and convergence."""
from pathlib import Path
from datetime import datetime,timedelta
import sys,json,copy
ROOT=Path(__file__).resolve().parents[1];sys.path.insert(0,str(ROOT/'src'))
from grid_controller.lv12_profiles import read_profiles,replay_day
from grid_controller.lv12_reference import PassiveReference


def main():
    profiles=read_profiles(ROOT/'configs/lv12_synthetic_profiles.json')
    day=next(d for d in profiles['days'] if d['id'] in profiles['splits']['development'])
    fine=copy.deepcopy(day);fine['samples']=[]
    for sample in day['samples']:
        for i in range(2):
            new=copy.deepcopy(sample);new['duration_seconds']/=2
            new['timestamp']=(datetime.fromisoformat(sample['timestamp'])+timedelta(seconds=i*new['duration_seconds'])).isoformat()
            fine['samples'].append(new)
    checks=[]
    for policy in ('unity','volt_var','volt_watt','combined','fixed_q_-1.0'):
        coarse=replay_day(day,policy);refined=replay_day(fine,policy)
        delta=max(abs(a['result']['max_voltage_pu']-b['result']['max_voltage_pu']) for a,b in zip(coarse['rows'],refined['rows'][1::2]) if a['accounting_valid'] and b['accounting_valid'])
        energy=abs(coarse['summary']['curtailed_kwh']-refined['summary']['curtailed_kwh'])
        checks.append(dict(policy=policy,max_voltage_difference_pu=delta,curtailed_energy_difference_kwh=energy))
        if delta>1e-5 or energy>.01:raise AssertionError('Held-interval refinement changed results materially')
    original=json.loads((ROOT/'results/lv12/profile_replay.json').read_text())
    reference=PassiveReference();errors=[]
    central=next(run for run in original['runs'] if run['policy']=='centralized')
    for sample,row in zip(day['samples'],central['rows']):
        if row['accounting_valid']:
            load=[x/6.25 for x in sample['load_kw']]
            check=reference.verify(row['result'],load);errors.append(check['max_voltage_error_pu'])
    if max(errors)>1e-6:raise AssertionError('Centralized day numerical verification failed')
    report=dict(status='same piecewise-constant waveform subdivided; not an independent finer-resolution weather profile',
                checks=checks,centralized_day_reference_max_error_pu=max(errors),verified_centralized_intervals=len(errors))
    (ROOT/'results/lv12/timing_checks.json').write_text(json.dumps(report,indent=2)+'\n')
    print(report)


if __name__=='__main__':main()
