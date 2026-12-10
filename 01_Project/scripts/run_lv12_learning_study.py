"""Tune on validation, train three seeds, freeze artifacts, then explicit final test."""
from pathlib import Path
import sys,json,hashlib,argparse,time
ROOT=Path(__file__).resolve().parents[1];sys.path.insert(0,str(ROOT/'src'))
import numpy as np
import torch
from grid_controller.lv12_profiles import read_profiles,replay_day
from grid_controller.lv12_learning import contract,train,evaluate,load_policy,selection_score,reward_terms,sha256

STUDY=ROOT/'configs/lv12_learning_study_v1.json'
OUT=ROOT/'results/lv12_learning_v1';MODELS=ROOT/'models/lv12_learning_v1'


def subset(manifest,split):return [d for d in manifest['days'] if d['id'] in manifest['splits'][split]]


def baseline_runs(days,policy,shift,settings):
    runs=[]
    for day in days:
        r=replay_day(day,policy,curve_shift=shift);r['family']=day['family']
        for row in r['rows']:row['reward_terms']=reward_terms(row['result'],row['available_ac_kw'],settings['reward'])
        runs.append(r)
    return runs


def aggregate(runs):
    keys=['attempted_hours','valid_hours','failed_hours','violation_hours','overload_hours','constraint_violation_hours',
          'available_kwh','observed_curtailed_kwh','observed_losses_kwh']
    result={key:sum(r['summary'][key] for r in runs) for key in keys}
    result['complete']=result['failed_hours']==0
    result['curtailed_kwh']=result['observed_curtailed_kwh'] if result['complete'] else None
    result['losses_kwh']=result['observed_losses_kwh'] if result['complete'] else None
    result['worst_exceedance_pu']=max((r['summary']['worst_exceedance_pu'] for r in runs if r['summary']['worst_exceedance_pu'] is not None),default=None)
    result['mean_reward']=float(np.mean([row['reward_terms']['total'] for r in runs for row in r['rows']]))
    return result


def tune(manifest,settings,expected):
    validation=subset(manifest,'validation');candidates=[]
    for shift in settings['baseline_search']['combined_curve_shifts']:
        runs=baseline_runs(validation,'combined',shift,settings)
        candidates.append(dict(policy='combined',shift=shift,selection_score=selection_score(runs),summary=aggregate(runs)))
        print('baseline combined',shift,candidates[-1]['selection_score'],flush=True)
    for q in settings['baseline_search']['fixed_q_fractions']:
        policy=f'fixed_q_{q:+.1f}';runs=baseline_runs(validation,policy,0,settings)
        candidates.append(dict(policy=policy,shift=0,selection_score=selection_score(runs),summary=aggregate(runs)))
        print('baseline',policy,candidates[-1]['selection_score'],flush=True)
    combined=min((c for c in candidates if c['policy']=='combined'),key=lambda c:c['selection_score'])
    fixed=min((c for c in candidates if c['policy'].startswith('fixed_q_')),key=lambda c:c['selection_score'])
    result=dict(contract=expected,candidates=candidates,selected_combined=combined,selected_fixed=fixed)
    (OUT/'baseline_selection.json').write_text(json.dumps(result,indent=2)+'\n')
    return result


def main():
    parser=argparse.ArgumentParser(description=__doc__)
    parser.add_argument('phase',choices=['baseline','train','final'])
    args=parser.parse_args();torch.set_num_threads(1)
    settings=json.loads(STUDY.read_text());profile=ROOT/settings['profile_manifest'];manifest=read_profiles(profile)
    expected=contract(profile,STUDY);OUT.mkdir(parents=True,exist_ok=True)
    if args.phase=='baseline':
        if (OUT/'final_evaluation.json').exists():parser.error('Final results exist; version a new study before retuning')
        tune(manifest,settings,expected);return
    baseline=json.loads((OUT/'baseline_selection.json').read_text())
    if baseline['contract']!=expected:raise ValueError('Baseline contract mismatch')
    if args.phase=='train':
        if (OUT/'final_evaluation.json').exists():parser.error('Final results exist; version a new study before retraining')
        paths=[]
        for seed in settings['seeds']:
            path=MODELS/f'seed_{seed}.pt'
            if path.exists():
                load_policy(path,expected);print('Using completed compatible seed',seed,flush=True)
            else:path=train(seed,subset(manifest,'training'),subset(manifest,'validation'),settings,expected,MODELS)
            paths.append(path)
        freeze=dict(contract=expected,baseline_sha256=sha256(OUT/'baseline_selection.json'),
                    checkpoints={str(p.relative_to(ROOT)):sha256(p) for p in paths},
                    settings=settings,final_split='reserved_final',status='frozen before any final evaluation')
        (OUT/'freeze.json').write_text(json.dumps(freeze,indent=2)+'\n');print('Frozen. Final split has not been evaluated.');return
    if (OUT/'final_evaluation.json').exists():parser.error('Final evaluation already exists; refusing to overwrite')
    freeze=json.loads((OUT/'freeze.json').read_text())
    if freeze['contract']!=expected or freeze['baseline_sha256']!=sha256(OUT/'baseline_selection.json'):raise ValueError('Frozen experiment mismatch')
    for path,digest in freeze['checkpoints'].items():
        if sha256(ROOT/path)!=digest:raise ValueError('Frozen checkpoint changed')
    days=subset(manifest,'reserved_final');all_runs={};summaries={};selected=baseline['selected_combined']['shift']
    for label,policy,shift in [('unity','unity',0),('volt_var','volt_var',0),('volt_watt','volt_watt',0),('combined','combined',0),('tuned_combined','combined',selected)]+[(f'fixed_q_{q:+.1f}',f'fixed_q_{q:+.1f}',0) for q in settings['baseline_search']['fixed_q_fractions']]:
        runs=baseline_runs(days,policy,shift,settings);all_runs[label]=runs;summaries[label]=aggregate(runs)
        print('FINAL',label,summaries[label],flush=True)
    for path in freeze['checkpoints']:
        actor,data=load_policy(ROOT/path,expected);label=f'learned_{data["metadata"]["seed"]}'
        start=time.perf_counter();runs=evaluate(actor,days,settings['reward']);elapsed=time.perf_counter()-start
        all_runs[label]=runs;summaries[label]=dict(**aggregate(runs),evaluation_wall_seconds=elapsed,selected_update=data['metadata']['selected_update'])
        print('FINAL',label,summaries[label],flush=True)
    output=dict(status='frozen final synthetic evaluation; no measured-data or supplier-reproduction claim',
                freeze_sha256=sha256(OUT/'freeze.json'),contract=expected,profile_provenance=manifest['provenance'],
                final_day_ids=[d['id'] for d in days],selected_fixed_policy=baseline['selected_fixed']['policy'],
                summaries=summaries,runs=all_runs)
    (OUT/'final_evaluation.json').write_text(json.dumps(output,indent=2,allow_nan=False)+'\n')
    print('Saved frozen final evaluation',OUT/'final_evaluation.json')


if __name__=='__main__':main()
