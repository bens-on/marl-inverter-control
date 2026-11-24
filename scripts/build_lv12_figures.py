"""Generate presentation figures and a compact reproducibility evidence bundle."""
from pathlib import Path
import json,hashlib,importlib.metadata,os
ROOT=Path(__file__).resolve().parents[1]
os.environ.setdefault("MPLCONFIGDIR",str(ROOT/"results/.matplotlib"))
import numpy as np
import matplotlib
matplotlib.use('Agg')
import matplotlib.pyplot as plt
ROOT=Path(__file__).resolve().parents[1]


def main():
    folder=ROOT/'results/lv12';out=ROOT/'report/lv12';out.mkdir(parents=True,exist_ok=True)
    reports={name:json.loads((folder/(name+'.json')).read_text()) for name in ('validation','profile_replay','reference_comparison','timing_checks','tuned_baseline')}
    if not reports['profile_replay']['complete']:raise ValueError('Replay is incomplete')
    runs={r['policy']:r for r in reports['profile_replay']['runs']}
    runs['tuned_combined']=reports['tuned_baseline']['development_runs'][0]
    names=['unity','volt_var','volt_watt','combined','fixed_q_-1.0','tuned_combined','centralized']
    labels=['Unity PF','Volt–VAR','Volt–Watt','Combined','Fixed full absorption','Tuned combined','Centralized reference']
    colors=['#a1a1aa','#64748b','#64748b','#64748b','#d97706','#0f766e','#4338ca']
    with plt.rc_context({'font.size':10,'axes.spines.top':False,'axes.spines.right':False}):
        fig,axes=plt.subplots(1,3,figsize=(14,5.8),layout='constrained',sharey=True)
        y=np.arange(len(names))
        for ax,metric,title,unit in zip(axes,['curtailed_kwh','violation_hours','overload_hours'],
                                        ['PV energy curtailed','Voltage outside 0.95–1.05 pu','Transformer above 75 kVA'],['kWh','hours','hours']):
            values=[runs[n]['summary'][metric] for n in names]
            ax.barh(y,values,color=colors)
            ax.bar_label(ax.containers[0],labels=[f'{v:.2f}' for v in values],padding=4,fontsize=9)
            ax.set(title=title,xlabel=unit,xlim=(0,max(values)*1.2 or 1))
        axes[0].set_yticks(y,labels);axes[0].invert_yaxis()
        fig.suptitle('A constrained reference leaves room to improve PV utilization\nOne synthetic development day • no learned policy • final split untouched',fontsize=14)
        fig.savefig(out/'daily_comparison.png',dpi=180);plt.close(fig)
        fig,axes=plt.subplots(2,1,figsize=(11,7),layout='constrained',sharex=True)
        for name,color in [('unity','#a1a1aa'),('combined','#64748b'),('fixed_q_-1.0','#d97706'),('tuned_combined','#0f766e'),('centralized','#4338ca')]:
            rows=runs[name]['rows'];hours=np.cumsum([r['duration_seconds']/3600 for r in rows]);x=np.r_[0,hours]
            vmax=[r['result']['max_voltage_pu'] if r['accounting_valid'] else np.nan for r in rows]
            loading=[r['result']['max_transformer_loading_pu'] if r['accounting_valid'] else np.nan for r in rows]
            axes[0].step(x,np.r_[vmax,vmax[-1]],where='post',label=labels[names.index(name)],color=color)
            axes[1].step(x,np.r_[loading,loading[-1]],where='post',color=color)
        axes[0].axhline(1.05,ls='--',color='#b91c1c',label='Study limit')
        axes[1].axhline(1.,ls='--',color='#b91c1c')
        axes[0].set(ylabel='Highest household voltage (pu)',title='Voltage control and transformer loading must be evaluated together')
        axes[0].legend(ncol=3,fontsize=9,loc='upper left');axes[0].set_ylim(.99,1.115)
        axes[1].set(ylabel='Maximum winding loading (pu)',xlabel='Elapsed hours',xlim=(0,24))
        fig.suptitle('Synthetic development day • 30-minute held intervals',fontsize=14)
        fig.savefig(out/'daily_traces.png',dpi=180);plt.close(fig)
        cases=reports['reference_comparison']['cases'];fig,ax=plt.subplots(figsize=(10,5),layout='constrained')
        x=np.arange(len(cases));width=.35
        for offset,key,label,color in [(-width/2,'uniform_reference','Best-found common P/Q','#64748b'),(width/2,'centralized','Best-found per-inverter P/Q','#4338ca')]:
            values=[c[key]['curtailed_kw'] for c in cases]
            bars=ax.bar(x+offset,values,width,label=label,color=color)
            ax.bar_label(bars,labels=[f'{v:.2f}' for v in values],padding=3)
        ax.set_xticks(x,['Light load\nfull solar','Moderate load\nfull solar','Uneven\nhouseholds','Low solar\nhigh demand'])
        ax.set(ylabel='Curtailed power (kW)',title='Heterogeneous actions improve best-found feasible reference choices\nFour synthetic development snapshots • voltage and transformer constraints')
        ax.legend();fig.savefig(out/'reference_headroom.png',dpi=180);plt.close(fig)
    paths=[folder/(name+'.json') for name in reports]
    paths += [ROOT/'configs/lv12_synthetic_profiles.json',ROOT/'data/feeders/lv12/source/12housenew.dss']
    paths += list((ROOT/'src/grid_controller').glob('lv12*.py'))
    bundle=dict(status='synthetic development evidence; not paper reproduction or learned performance',
                source_hashes={str(p.relative_to(ROOT)):hashlib.sha256(p.read_bytes()).hexdigest() for p in paths},
                versions={n:importlib.metadata.version(n) for n in ('numpy','scipy','OpenDSSDirect.py','dss-python','matplotlib')},
                validation={k:v for k,v in reports['validation'].items() if k not in ('cases','voltage_model_sensitivity','mixed_q_sensitivity')},
                timing_checks=reports['timing_checks'],
                day_summaries={name:run['summary'] for name,run in runs.items()},
                tuning_candidates=reports['tuned_baseline']['candidates'],
                selected_curve_shift=reports['tuned_baseline']['selected_shift'],
                reference_snapshots=[dict(id=c['scenario']['id'],heterogeneous_curtailed_kw=c['centralized']['curtailed_kw'],heterogeneous_feasible=c['centralized']['feasible'],uniform_curtailed_kw=c['uniform_reference']['curtailed_kw'],uniform_feasible=c['uniform_reference']['feasible'],reference_error_pu=c['centralized']['reference']['max_voltage_error_pu']) for c in cases])
    (out/'evidence_summary.json').write_text(json.dumps(bundle,indent=2,allow_nan=False)+'\n')
    print('Wrote presentation figures and evidence summary to',out)


if __name__=='__main__':main()
