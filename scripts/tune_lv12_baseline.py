"""Select a common local-curve voltage shift using validation days only."""
from pathlib import Path
import sys,json
ROOT=Path(__file__).resolve().parents[1];sys.path.insert(0,str(ROOT/'src'))
from grid_controller.lv12_profiles import read_profiles,replay_day


def main():
    profiles=read_profiles(ROOT/'configs/lv12_synthetic_profiles.json')
    validation=[d for d in profiles['days'] if d['id'] in profiles['splits']['validation']]
    records=[]
    for shift in (0.,-.01,-.02,-.03):
        runs=[replay_day(day,'combined',curve_shift=shift) for day in validation]
        score=(sum(r['summary']['failed_hours'] for r in runs),sum(r['summary']['constraint_violation_hours'] for r in runs),
               sum(r['summary']['observed_curtailed_kwh'] for r in runs))
        records.append(dict(shift=shift,selection_score=score,validation_summaries=[r['summary'] for r in runs]))
    selected=min(records,key=lambda r:r['selection_score'])
    # Selection is now frozen before replay on development. This is still development evidence.
    runs=[replay_day(day,'combined',curve_shift=selected['shift']) for day in profiles['days'] if day['id'] in profiles['splits']['development']]
    output=dict(provenance=profiles['provenance'],selection_split='validation',evaluation_split='development',
                search_space='common shift of all x breakpoints of both supplied curves: 0,-.01,-.02,-.03 pu',
                status='experimental tuning, not standards-compliance claim; reserved final untouched',
                candidates=records,selected_shift=selected['shift'],development_runs=runs)
    (ROOT/'results/lv12/tuned_baseline.json').write_text(json.dumps(output,indent=2,allow_nan=False)+'\n')
    print('Selected shift',selected['shift'])
    for r in runs:print('Development',r['summary'])


if __name__=='__main__':main()
