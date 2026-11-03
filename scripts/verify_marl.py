"""Re-run frozen policies, independently check physics, and plot readable results."""
from pathlib import Path
import sys, json, hashlib, os
ROOT=Path(__file__).resolve().parents[1]
sys.path.insert(0,str(ROOT/'src'))
os.environ.setdefault('MPLCONFIGDIR',str(ROOT/'results/.matplotlib'))
import matplotlib
matplotlib.use('Agg')
import matplotlib.pyplot as plt
import numpy as np
import torch
from grid_controller.marl import Actor, Environment, BUSES
from grid_controller.feeder import read_case, reference_flow
from grid_controller.core import volt_var

POLICIES=('unity','volt_var','learned')
LABELS=('Unity PF','Volt–VAR','Learned')
COLORS=('#666666','#007c83','#b65a16')

def verify():
    checkpoint=torch.load(ROOT/'models/three_agents.pt',weights_only=True)
    expected=hashlib.sha256((ROOT/'data/feeders/ieee33/Lines.dss').read_bytes()).hexdigest()
    if checkpoint['metadata']['feeder_hash']!=expected or checkpoint['metadata']['buses']!=list(BUSES):
        raise ValueError('Checkpoint feeder or inverter identity mismatch; retrain deliberately')
    actor=Actor();actor.load_state_dict(checkpoint['actor']);actor.eval()
    env=Environment()
    buses,branches=read_case(ROOT/'data/feeders/ieee33/source/case33bw.m')
    rows=[]
    for load in (.5,1.35,1.5):
        for solar in (.05,.95,1.):
            for policy in POLICIES:
                try:
                    obs,_=env.reset(load,solar)
                    with torch.no_grad():
                        action=actor.act(torch.tensor(obs)).numpy() if policy=='learned' else np.array([[1,volt_var(o[0]) if policy=='volt_var' else 0] for o in obs])
                    reward,info=env.step(action)
                    p,q=np.array(info['p_kw']),np.array(info['q_kvar'])
                    if np.any(p<-.02) or np.any(p>400*solar+.02) or np.any(np.hypot(p,q)>500.02):
                        raise AssertionError('Delivered inverter capability violated')
                    net=buses.copy();net[:,2:4]*=load
                    for i,b in enumerate(BUSES): net[b-1,2:4]-=[p[i],q[i]]
                    v,loss=reference_flow(net,branches)
                    error=float(np.max(abs(v-np.array(info['voltages']))))
                    if error>1e-6 or abs(loss-info['losses_kw'])>.01:
                        raise AssertionError('Independent power-flow mismatch')
                    # Fresh reset plus the identical command must reproduce results.
                    env.reset(load,solar);_,again=env.step(action)
                    np.testing.assert_allclose(info['voltages'],again['voltages'],atol=1e-8,rtol=0)
                    rows.append(dict(load=load,solar=solar,policy=policy,failed=False,reward=reward,reference_error_pu=error,**info))
                except RuntimeError as exc:
                    rows.append(dict(load=load,solar=solar,policy=policy,failed=True,error=str(exc)))
    output=ROOT/'results/verification';output.mkdir(parents=True,exist_ok=True)
    (output/'checks.json').write_text(json.dumps({'checkpoint_metadata':checkpoint['metadata'],'cases':rows},indent=2))
    if any(r['failed'] for r in rows):
        raise RuntimeError('Solver failures recorded in checks.json; plots withheld to avoid hiding cases')
    plt.rcParams.update({'font.size':11,'axes.spines.top':False,'axes.spines.right':False})
    # A clearly labeled held-out stress condition, not a typical-case claim.
    selected=[next(r for r in rows if r['policy']==p and r['load']==1.5 and r['solar']==.95) for p in POLICIES]
    fig,ax=plt.subplots(figsize=(11,5),layout='constrained')
    ax.axhspan(.95,1.05,color='#dceede',label='Study band: 0.95–1.05 pu')
    for r,label,color in zip(selected,LABELS,COLORS):
        ax.plot(range(1,34),r['voltages'],label=label,color=color,marker='.',linewidth=2)
    for b in BUSES: ax.axvline(b,color='#bbbbbb',linestyle=':',linewidth=1)
    ax.set(xlabel='Bus number (dotted lines mark inverters at 6, 18, 33)',ylabel='Voltage (pu)',title='Where do voltages remain too low?\nHeld-out case: 150% base load, 95% solar availability')
    ax.legend(loc='upper center',ncol=2);ax.grid(axis='y',alpha=.2)
    fig.savefig(output/'voltage_profile.png',dpi=160);plt.close(fig)
    fig,axes=plt.subplots(1,2,figsize=(11,4.8),layout='constrained')
    for j,(key,title,unit) in enumerate([('p_kw','Delivered active power','kW'),('q_kvar','Delivered reactive power','kvar')]):
        for i,(r,label,color) in enumerate(zip(selected,LABELS,COLORS)):
            axes[j].bar(np.arange(3)+(i-1)*.24,r[key],width=.24,label=label,color=color)
        axes[j].set(xticks=np.arange(3),xticklabels=['Agent 1\nBus 6','Agent 2\nBus 18','Agent 3\nBus 33'],ylabel=unit,title=title)
        axes[j].axhline(0,color='black',linewidth=.7)
    axes[0].axhline(380,color='black',linestyle='--',label='Available: 380 kW each')
    axes[0].legend(fontsize=9,loc='upper center',bbox_to_anchor=(.5,-.18),ncol=2);axes[1].legend(fontsize=9,loc='upper center',bbox_to_anchor=(.5,-.18),ncol=3)
    fig.suptitle('What did each inverter deliver?\nSame 150% load / 95% solar case; positive Q means injection')
    fig.savefig(output/'inverter_actions.png',dpi=160);plt.close(fig)
    fig,axes=plt.subplots(1,3,figsize=(12,4.8),layout='constrained')
    values=[[],[],[]]
    for p in POLICIES:
        cases=[r for r in rows if r['policy']==p]
        values[0].append(sum(r['voltage_violation'] for r in cases))
        values[1].append(np.mean([r['worst_exceedance_pu'] for r in cases]))
        values[2].append(100*np.mean([r['curtailment'] for r in cases]))
    for ax,vals,title,unit in zip(axes,values,['Cases outside voltage band','Mean worst voltage exceedance','Mean solar curtailment'],['Cases out of 9','pu beyond nearest band limit','% of available active power']):
        bars=ax.bar(LABELS,vals,color=COLORS)
        ax.bar_label(bars,labels=[('0' if abs(v)<1e-5 else f'{v:.3g}') for v in vals],padding=4)
        ax.set(title=title,ylabel=unit,ylim=(0,max(vals)*1.3 if max(vals)>0 else 1))
        ax.tick_params(axis='x',labelrotation=20)
    axes[0].set_ylim(0,10)
    fig.suptitle('Held-out comparison: lower is better in every panel\n9 equally weighted scenarios; one trained seed; no thermal-limit claims')
    fig.savefig(output/'held_out_comparison.png',dpi=160);plt.close(fig)
    print(f'PASS: {len(rows)} policy/scenario cases; capability, delivered P/Q, independent physics, repeatability.')
    print('Maximum voltage reference error:',max(r['reference_error_pu'] for r in rows))
    print('Visuals and JSON:',output)

if __name__=='__main__':verify()
