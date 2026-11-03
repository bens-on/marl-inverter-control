"""Bounded multi-start search: diagnostic reference, not a global optimum proof."""
from pathlib import Path
import sys, json, os
ROOT=Path(__file__).resolve().parents[1]
sys.path.insert(0,str(ROOT/'src'))
os.environ.setdefault('MPLCONFIGDIR',str(ROOT/'results/.matplotlib'))
import numpy as np
import torch
import matplotlib
matplotlib.use('Agg')
import matplotlib.pyplot as plt
from grid_controller.marl import Environment,Actor
from grid_controller.core import volt_var
from grid_controller.feeder import read_case, reference_flow


def search(env, starts, objective):
    """Coordinate pattern search with several seeds; all trials use AC solves.

    P fractions stay within [0,1], Q fractions within [-1,1]. The environment
    maps Q fractions to available capability. Initial candidates are included,
    so a completed search cannot be worse than its best initial candidate.
    """
    cache={}; failures=0
    def evaluate(a):
        nonlocal failures
        key=tuple(np.round(a.ravel(),9))
        if key not in cache:
            try:
                reward,info=env.step(a)
                # Voltage-first uses worst violation, then mean violation, then curtailment.
                v=np.array(info['voltages']);ex=np.maximum(np.maximum(.95-v,v-1.05),0)
                score=(-reward,) if objective=='reward' else (float(ex.max()),float(np.mean(ex**2)),info['curtailment'])
                cache[key]=(score,reward,info)
            except RuntimeError:
                failures+=1;cache[key]=((float('inf'),)* (1 if objective=='reward' else 3),None,None)
        return cache[key]
    best=None
    for start in starts:
        a=np.array(start,dtype=float).copy();value=evaluate(a)
        for step in (.5,.25,.125,.0625,.03125,.015625):
            for _ in range(3):
                changed=False
                for i in range(len(a)):
                    for j in range(2):
                        for sign in (-1,1):
                            trial=a.copy();trial[i,j]=np.clip(trial[i,j]+sign*step,0 if j==0 else -1,1)
                            candidate=evaluate(trial)
                            if candidate[0]<value[0]:a,value,changed=trial,candidate,True
                if not changed:break
        if best is None or value[0]<best[1][0]:best=(a.copy(),value)
    if best[1][2] is None:raise RuntimeError('No successful search candidate')
    # Re-solve selected candidate rather than leaving solver at last trial.
    reward,info=env.step(best[0])
    return dict(actions=best[0].tolist(),reward=reward,**info,evaluations=len(cache),solver_failures=failures)


def main():
    checkpoint=torch.load(ROOT/'models/three_agents.pt',weights_only=True)
    actor=Actor();actor.load_state_dict(checkpoint['actor']);actor.eval()
    env=Environment();rows=[]
    source_buses,branches=read_case(ROOT/'data/feeders/ieee33/source/case33bw.m')
    rng=np.random.default_rng(20261103)
    # Previously inspected held-out grid is now a diagnostic set, not an untouched final test.
    for load in (.5,1.35,1.5):
        for solar in (.05,.95,1.):
            obs,_=env.reset(load,solar)
            with torch.no_grad(): learned=actor.act(torch.tensor(obs)).numpy()
            starts=[np.array([[1,0]]*3),np.array([[1,volt_var(o[0])] for o in obs]),learned,np.array([[1,1]]*3),np.array([[.5,1]]*3),np.array([[0,1]]*3)]
            for name,a in zip(('unity','volt_var','learned'),starts[:3]):
                reward,info=env.step(a);rows.append(dict(load=load,solar=solar,policy=name,reward=reward,actions=a.tolist(),**info))
            starts += [np.column_stack((rng.uniform(0,1,3),rng.uniform(-1,1,3))) for _ in range(4)]
            for objective in ('reward','voltage'):
                env.reset(load,solar)
                result=search(env,starts,objective)
                if objective=='reward':
                    baseline=max(r['reward'] for r in rows if r['load']==load and r['solar']==solar)
                    if result['reward']<baseline-1e-6:raise AssertionError('Search regressed from initial candidates')
                p,q=np.array(result['p_kw']),np.array(result['q_kvar'])
                net=source_buses.copy();net[:,2:4]*=load
                for i,b in enumerate((6,18,33)):net[b-1,2:4]-=[p[i],q[i]]
                ref,ref_loss=reference_flow(net,branches)
                np.testing.assert_allclose(ref,result['voltages'],atol=1e-6,rtol=0)
                if abs(ref_loss-result['losses_kw'])>.01:raise AssertionError('Reference loss mismatch')
                result['apparent_power_kva']=np.hypot(p,q).tolist()
                result['reactive_headroom_kvar']=(np.sqrt(np.maximum(500**2-p**2,0))-abs(q)).tolist()
                rows.append(dict(load=load,solar=solar,policy='search_'+objective,**result))
            print(f'Completed load={load}, solar={solar}',flush=True)
    out=ROOT/'results/centralized_reference';out.mkdir(parents=True,exist_ok=True)
    report={'seed_of_frozen_actor':checkpoint['metadata']['seed'],'status':'best found; not a global optimality or infeasibility certificate','cases':rows}
    (out/'comparison.json').write_text(json.dumps(report,indent=2))
    fig,axes=plt.subplots(1,2,figsize=(12,5),layout='constrained')
    names=['unity','volt_var','learned','search_reward','search_voltage']
    labels=['Unity PF','Volt–VAR','Learned','Search\nreward','Search\nvoltage first']
    colors=['#777777','#007c83','#b65a16','#6c5594','#365e36']
    for ax,key,title,unit in [(axes[0],'worst_exceedance_pu','Remaining voltage violation','Mean worst exceedance (pu)'),(axes[1],'curtailment','Cost in unused solar power','Mean curtailment (%)')]:
        values=[np.mean([r[key] for r in rows if r['policy']==n])*(100 if key=='curtailment' else 1) for n in names]
        bars=ax.bar(labels,values,color=colors)
        ax.bar_label(bars,labels=[f'{v:.3g}' if v>1e-5 else '0' for v in values],padding=4)
        ax.set(title=title,ylabel=unit,ylim=(0,max(values)*1.25 or 1))
        ax.spines[['top','right']].set_visible(False)
    fig.suptitle('Can better P/Q choices improve this feeder?\nNine diagnostic scenarios · centralized search has more information than local actors')
    fig.savefig(out/'comparison.png',dpi=160);plt.close(fig)
    for n in names:
        cases=[r for r in rows if r['policy']==n]
        print(n,'mean reward',np.mean([r['reward'] for r in cases]),'violations',sum(r['worst_exceedance_pu']>1e-6 for r in cases),'mean curtailment',np.mean([r['curtailment'] for r in cases]))

if __name__=='__main__':main()
