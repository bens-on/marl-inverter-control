"""Publish frozen synthetic-study results, model artifacts, and presentation figures."""
from pathlib import Path
import sys,json,shutil,os,platform
from importlib.metadata import version
ROOT=Path(__file__).resolve().parents[1];sys.path.insert(0,str(ROOT/'src'))
os.environ.setdefault('MPLCONFIGDIR',str(ROOT/'results/.matplotlib'))
import numpy as np
import matplotlib
matplotlib.use('Agg')
import matplotlib.pyplot as plt
from grid_controller.lv12_learning import sha256


def main():
    source=ROOT/'results/lv12_learning_v1';out=ROOT/'report/lv12_learning';out.mkdir(parents=True,exist_ok=True)
    result=json.loads((source/'final_evaluation.json').read_text());freeze=json.loads((source/'freeze.json').read_text())
    baseline=json.loads((source/'baseline_selection.json').read_text());summary=result['summaries']
    names=['unity','volt_var','volt_watt','combined','tuned_combined',result['selected_fixed_policy']]+[f'learned_{seed}' for seed in (469,470,471)]
    labels=['Unity PF','Volt–VAR','Volt–Watt','Combined','Tuned combined','Selected fixed Q']+[f'Learned seed {seed}' for seed in (469,470,471)]
    colors=['#a1a1aa']*4+['#0f766e','#d97706']+['#4338ca']*3
    with plt.rc_context({'font.size':10,'axes.spines.top':False,'axes.spines.right':False}):
        fig,axes=plt.subplots(1,3,figsize=(15,6.5),layout='constrained',sharey=True)
        for ax,key,title,unit in zip(axes,['failed_hours','constraint_violation_hours','curtailed_kwh'],
                                    ['Failed / unknown coverage','Voltage or transformer violations','Curtailed energy'],['hours','hours','kWh']):
            values=[summary[n][key] or 0 for n in names]
            bars=ax.barh(np.arange(len(names)),values,color=colors)
            texts=['unknown' if summary[n][key] is None else f'{summary[n][key]:.2f}' for n in names]
            ax.bar_label(bars,labels=texts,padding=4,fontsize=9)
            ax.set(title=title,xlabel=unit,xlim=(0,max(values)*1.22 or 1))
        axes[0].set_yticks(np.arange(len(names)),labels);axes[0].invert_yaxis()
        fig.suptitle('Frozen final evaluation: 8 synthetic days, 192 hours per controller\nThree validation-selected learning seeds • no measured-data claim',fontsize=14)
        fig.savefig(out/'final_comparison.png',dpi=180);plt.close(fig)
        fig,axes=plt.subplots(1,2,figsize=(12,4.8),layout='constrained')
        logs={}
        for seed,color in zip((469,470,471),('#4338ca','#0f766e','#d97706')):
            data=json.loads((ROOT/f'models/lv12_learning_v1/training_{seed}.json').read_text());logs[str(seed)]=data
            history=data['validation'];updates=[h['update'] for h in history]
            axes[0].plot(updates,[h['selection_score'][0]+h['selection_score'][1] for h in history],label=str(seed),color=color)
            safe=[h['selection_score'][3] if h['selection_score'][0]+h['selection_score'][1]==0 else np.nan for h in history]
            axes[1].plot(updates,safe,label=str(seed),color=color)
        axes[0].set(title='Validation failure or violation hours',xlabel='PPO update',ylabel='hours across 4 validation days')
        axes[1].axhline(baseline['selected_combined']['summary']['curtailed_kwh'],ls='--',color='#111827',label='Tuned local baseline')
        axes[1].set(title='Curtailment only at fully safe validation checkpoints',xlabel='PPO update',ylabel='kWh across 4 validation days')
        for ax in axes:ax.legend(title='Seed',fontsize=9)
        fig.savefig(out/'learning_curves.png',dpi=180);plt.close(fig)
    pilot={}
    for seed in (469,470,471):
        p=ROOT/f'models/lv12_learning_pilot240/training_{seed}.json'
        if p.exists():
            h=json.loads(p.read_text())['validation']
            pilot[str(seed)]=dict(validation=h,selected=min(h,key=lambda x:x['selection_score']))
    stats={}
    for name in [f'learned_{seed}' for seed in (469,470,471)]:
        actions=np.array([row['actions'] for run in result['runs'][name] for row in run['rows'] if 'actions' in row])
        stats[name]=dict(p_fraction_min=float(actions[:,:,0].min()),p_fraction_max=float(actions[:,:,0].max()),
                         q_fraction_min=float(actions[:,:,1].min()),q_fraction_max=float(actions[:,:,1].max()),
                         mean_within_step_q_fraction_range=float(np.ptp(actions[:,:,1],axis=1).mean()),
                         fraction_p_above_099=float((actions[:,:,0]>.99).mean()),
                         fraction_q_magnitude_above_095=float((abs(actions[:,:,1])>.95).mean()))
    (out/'models').mkdir(exist_ok=True)
    for path,digest in freeze['checkpoints'].items():
        p=ROOT/path
        if sha256(p)!=digest:raise ValueError('Frozen checkpoint changed')
        shutil.copyfile(p,out/'models'/p.name)
    package=dict(environment=dict(python=platform.python_version(),packages={name:version(name) for name in ('torch','numpy','scipy','OpenDSSDirect.py','dss-python','dss-python-backend')}),
                 pilot240=pilot,status=result['status'],contract=result['contract'],freeze=freeze,baseline_selection=baseline,
                 final_day_ids=result['final_day_ids'],summaries=summary,
                 day_summaries={name:[dict(day_id=r['day_id'],family=r['family'],**r['summary']) for r in runs] for name,runs in result['runs'].items()},
                 action_statistics=stats,
                 training_diagnostics={seed:dict(validation=log['validation'],last=log['diagnostics'][-1],
                    simulated_training_steps=sum(r['steps'] for r in log['diagnostics']),failed_training_transitions=sum(r['failed_transitions'] for r in log['diagnostics'])) for seed,log in logs.items()},
                 source_sha256={str(p.relative_to(ROOT)):sha256(p) for p in [*sorted((ROOT/'src/grid_controller').glob('lv12*.py')), ROOT/'scripts/run_lv12_learning_study.py', ROOT/'scripts/make_lv12_learning_profiles.py']},
                 full_result_sha256=sha256(source/'final_evaluation.json'))
    (out/'study_summary.json').write_text(json.dumps(package,indent=2,allow_nan=False)+'\n')
    tuned=summary['tuned_combined'];lines=[
        '# Synthetic 12-house study: presentation results',
        '', 'This is a controlled synthetic study of the documented feeder adaptation, not reproduction of the supplied paper or a measured-data result.',
        '', '## Frozen evaluation',
        '', '12 training days, 4 validation days, 8 final days; four scenario families appear in every split. Selection uses validation only. The final set has now been consumed and must not be reused for tuning.',
        '', f'Tuned local combined control: {tuned["failed_hours"]:.2f} failed hours, {tuned["constraint_violation_hours"]:.2f} violation hours, {tuned["curtailed_kwh"]:.2f} kWh curtailed across 192 hours.',
        '', '## Learned policies']
    for seed in (469,470,471):
        s=summary[f'learned_{seed}'];energy='unknown' if s['curtailed_kwh'] is None else f"{s['curtailed_kwh']:.2f}";lines+=['',f'- Seed {seed}, checkpoint update {s["selected_update"]}: {s["failed_hours"]:.2f} failed hours, {s["constraint_violation_hours"]:.2f} violation hours, voltage violation hours {s["violation_hours"]:.2f}, transformer overload hours {s["overload_hours"]:.2f}, curtailed energy {energy} kWh.']
    safe_better=[seed for seed in (469,470,471) if summary[f'learned_{seed}']['failed_hours']==0 and summary[f'learned_{seed}']['constraint_violation_hours']==0 and summary[f'learned_{seed}']['curtailed_kwh']<tuned['curtailed_kwh']] if tuned['complete'] else []
    lines+=['', '## Interpretation', '',
            (f'Learning seeds {safe_better} achieved zero failed/violation hours and lower curtailment than tuned local control on these final days.' if safe_better else 'No learned seed achieved both zero failed/violation hours and lower curtailment than tuned local control on these final days. This experiment does not establish an overall learned-control advantage.'),
            '', 'All three learned policies eliminated voltage violations on the final days. Seed 470 also avoided transformer overloads, at higher curtailment than tuned local control. Seeds 469 and 471 incurred transformer overloads. Tuned local control retained 1.5 hours of small voltage violations (maximum excess 0.0002465 pu). These are safety–energy tradeoffs, not evidence of an across-the-board winner.',
            '', 'The study demonstrates an end-to-end, reproducible twelve-agent control evaluation with realistic electrical constraints and honest negative outcomes. Earlier centralized-search headroom is not evidence that this trained policy captured it. No claim of learned coordination superiority or measured-network generalization follows from action diversity.',
            '', 'Compare safety and energy together; energy totals are unknown if any daily coverage failed. Different action outputs do not by themselves demonstrate useful coordination.',
            '', '## Artifacts', '', '- final_comparison.png: final conventional and learned results.', '- learning_curves.png: validation progress, with unsafe curtailment checkpoints omitted from the energy panel.',
            '- study_summary.json: day-level metrics, seed diagnostics, provenance, and frozen hashes.', '- models/: the three validation-selected inference checkpoints.', '- numerical_crosscheck.json: numerical consistency checks of final learned and tuned-local operating points (shared network data, not a second engine).', '- demonstration.html: executed saved-model notebook with validation-day replay and final figures.',
            '', 'See ../../docs/LV12_SYNTHETIC_STUDY.md for algorithm, feedback timing, reward, failure policy, scope, and reproducibility commands.']
    (out/'RESULTS.md').write_text('\n'.join(lines)+'\n')
    print('Published',out)


if __name__=='__main__':main()
