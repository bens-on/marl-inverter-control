"""Numerically cross-check final learned and tuned-local delivered operating points.

Uses the existing separate current-injection solve with shared OpenDSS Y data;
this is not a second engine or an independent physical-model validation.
"""
from pathlib import Path
import sys,json
import numpy as np
ROOT=Path(__file__).resolve().parents[1];sys.path.insert(0,str(ROOT/'src'))
from grid_controller.lv12_reference import PassiveReference
from grid_controller.lv12_learning import sha256
from grid_controller.lv12_profiles import read_profiles


def main():
    source=ROOT/'results/lv12_learning_v1/final_evaluation.json'
    data=json.loads(source.read_text())
    settings=json.loads((ROOT/'configs/lv12_learning_study_v1.json').read_text())
    days={d['id']:d for d in read_profiles(ROOT/settings['profile_manifest'])['days']}
    ref=PassiveReference();checks={};failed=False
    for name in ['tuned_combined']+[f'learned_{seed}' for seed in settings['seeds']]:
        errors=[];failures=[]
        for run in data['runs'][name]:
            samples={s['timestamp']:s for s in days[run['day_id']]['samples']}
            for row in run['rows']:
                if not row['accounting_valid']:continue
                try:
                    check=ref.verify(row['result'],np.array(samples[row['timestamp']]['load_kw'])/6.25)
                    errors.append(check['max_voltage_error_pu'])
                except (RuntimeError,ValueError) as error:
                    failures.append(dict(day=run['day_id'],timestamp=row['timestamp'],error=str(error)))
        maximum=max(errors,default=None)
        checks[name]=dict(verified_intervals=len(errors),max_voltage_error_pu=maximum,failures=failures)
        failed |= bool(failures) or maximum is None or maximum>1e-5
        print(name,checks[name],flush=True)
    output=ROOT/'report/lv12_learning';output.mkdir(parents=True,exist_ok=True)
    (output/'numerical_crosscheck.json').write_text(json.dumps(dict(final_result_sha256=sha256(source),
        scope='Separate current-injection solver; shared OpenDSS passive network data; fixed delivered P/Q; not a second engine',
        tolerance_pu=1e-5,passed=not failed,checks=checks),indent=2)+'\n')
    if failed:raise AssertionError('Final numerical cross-check failed; inspect output')


if __name__=='__main__':main()
