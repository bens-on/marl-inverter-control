"""Policy response probes and maximum-Q baseline; no final-set access."""
from run_experiment import ROOT,evaluate,metrics
from grid_controller.experiment import load_policy,read_scenarios
from grid_controller.marl import Environment
import numpy as np
import torch,json
import matplotlib.pyplot as plt

def main():
    out=ROOT/'results/policy_behavior';out.mkdir(parents=True,exist_ok=True)
    splits=read_scenarios(ROOT/'configs/scenarios_v1.json')['splits']
    actors=[load_policy(ROOT/f'models/experiment_v1/seed_{s}.pt')[0] for s in (469,470,471)]
    rows=[];summaries=[];env=Environment()
    for split in ('core_evaluation','stress_evaluation'):
        baseline=[]
        for case in splits[split]:
            try:
                obs,_=env.reset(case['load'],case['solar'])
                reward,info=env.step(np.array([[1,1]]*3))
                baseline.append(dict(**case,policy='maximum_Q',failed=False,reward=reward,**info))
            except RuntimeError as exc:baseline.append(dict(**case,policy='maximum_Q',failed=True,reward=-100,error=str(exc)))
        summaries.append(dict(split=split,policy='maximum_Q',**metrics(baseline)))
        rows.extend([dict(split=split,**r) for r in baseline])
        for seed,actor in zip((469,470,471),actors):
            cases=evaluate(env,splits[split],actor)
            summaries.append(dict(split=split,policy=f'learned_{seed}',**metrics(cases)))
            rows.extend([dict(split=split,seed=seed,**r) for r in cases])
    probes=[]
    fig,axes=plt.subplots(2,3,figsize=(13,7),layout='constrained',sharex=True)
    colors=['#287d8e','#b65a16','#766299']
    volts=np.linspace(.88,1.08,81)
    for agent,bus in enumerate((6,18,33)):
        for solar,color in zip((.05,.5,1.),colors):
            obs=np.array([[v,solar,*np.eye(3)[agent]] for v in volts],dtype=np.float32)
            with torch.no_grad():actions=np.array([a.act(torch.tensor(obs)).numpy() for a in actors])
            for j in range(2):
                values=actions[:,:,j]*100
                axes[j,agent].plot(volts,values.mean(axis=0),color=color,label=f'{solar*100:g}% solar')
                axes[j,agent].fill_between(volts,values.min(axis=0),values.max(axis=0),color=color,alpha=.15)
                axes[j,agent].axvspan(.95,1.05,color='gray',alpha=.08)
                axes[j,agent].set_ylim((-105,105) if j else (0,105))
                axes[j,agent].set_ylabel('Q / remaining capability (%)' if j else 'P / available solar (%)')
                axes[j,agent].set_xlabel('Local voltage (pu)')
            axes[0,agent].set_title(f'Agent {agent+1} · bus {bus}');axes[0,agent].legend(fontsize=9)
            probes.append(dict(agent=agent+1,solar=solar,voltages=volts.tolist(),actions=actions.tolist()))
    fig.suptitle('Do agents respond to voltage?\nLines: mean of 3 seeds; shading: seed range. Synthetic input probes, not simulated operating points.')
    fig.savefig(out/'response.png',dpi=160);plt.close(fig)
    (out/'results.json').write_text(json.dumps(dict(summary=summaries,cases=rows,probes=probes),indent=2))
    for s in summaries:print(s)
    print('Probe Q fraction range:',min(np.array(p['actions'])[:,:,1].min() for p in probes),max(np.array(p['actions'])[:,:,1].max() for p in probes))
if __name__=='__main__':main()
