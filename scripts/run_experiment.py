"""Three-seed training, validation-only checkpoint selection, core/stress evaluation."""
from pathlib import Path
import sys,json,argparse,time,copy,os
ROOT=Path(__file__).resolve().parents[1]
sys.path.insert(0,str(ROOT/'src'))
os.environ.setdefault('MPLCONFIGDIR',str(ROOT/'results/.matplotlib'))
import numpy as np
import torch
import matplotlib
matplotlib.use('Agg')
import matplotlib.pyplot as plt
from grid_controller.marl import Actor,Critic,Environment
from grid_controller.core import volt_var
from grid_controller.experiment import contract,load_policy,read_scenarios,sha256


def evaluate(env,cases,actor=None,policy='learned'):
    rows=[]
    for case in cases:
        try:
            obs,_=env.reset(case['load'],case['solar'])
            start=time.perf_counter()
            with torch.no_grad():
                a=actor.act(torch.tensor(obs)).numpy() if actor is not None else np.array([[1,volt_var(o[0]) if policy=='volt_var' else 0] for o in obs])
            duration=time.perf_counter()-start
            reward,info=env.step(a)
            rows.append(dict(**case,policy=policy,failed=False,reward=reward,inference_seconds=duration,**info))
        except RuntimeError as exc:
            rows.append(dict(**case,policy=policy,failed=True,reward=-100.,error=str(exc)))
    return rows


def metrics(rows):
    good=[r for r in rows if not r['failed']]
    return dict(attempted=len(rows),failed=len(rows)-len(good),
        mean_reward=float(np.mean([r['reward'] for r in rows])),
        violation_fraction_of_attempted=sum(r['voltage_violation'] for r in good)/len(rows),
        failure_or_violation_fraction=sum(r['failed'] or r.get('voltage_violation',False) for r in rows)/len(rows),
        mean_worst_exceedance_pu=float(np.mean([r['worst_exceedance_pu'] for r in good])) if good else None,
        mean_curtailment_percent=100*float(np.mean([r['curtailment'] for r in good])) if good else None,
        mean_losses_kw=float(np.mean([r['losses_kw'] for r in good])) if good else None)


def train(seed,updates,splits,manifest_path,out):
    torch.manual_seed(seed);rng=np.random.default_rng(seed)
    actor,critic,env=Actor(),Critic(),Environment()
    ao=torch.optim.Adam(actor.parameters(),lr=.003);co=torch.optim.Adam(critic.parameters(),lr=.003)
    best_score=-float('inf');best=None;history=[]
    for update in range(updates+1):
        if update%20==0 or update==updates:
            actor.eval();validation=evaluate(env,splits['validation'],actor)
            score=metrics(validation)['mean_reward']
            history.append(dict(update=update,validation_reward=score,failed=sum(r['failed'] for r in validation)))
            if score>best_score:
                best_score=score;best=dict(actor=copy.deepcopy(actor.state_dict()),critic=copy.deepcopy(critic.state_dict()),contract=contract(),metadata=dict(seed=seed,selected_update=update,validation_reward=score,manifest_sha256=sha256(manifest_path),algorithm='one-step centralized-baseline policy gradient',torch_version=str(torch.__version__)))
            actor.train()
        if update==updates:break
        logps=[];states=[];rewards=[]
        for index in rng.integers(0,len(splits['train']),size=16):
            case=splits['train'][index]
            obs,state=env.reset(case['load'],case['solar'])
            a,lp=actor.sample(torch.tensor(obs))
            reward,_=env.step(a.detach().numpy())
            logps.append(lp.sum());states.append(state);rewards.append(reward)
        values=critic(torch.tensor(np.array(states)));targets=torch.tensor(rewards,dtype=torch.float32)
        loss=-(torch.stack(logps)*(targets-values.detach())).mean()
        if not torch.isfinite(loss):raise RuntimeError('Nonfinite training loss')
        ao.zero_grad();loss.backward();torch.nn.utils.clip_grad_norm_(actor.parameters(),1);ao.step()
        closs=((values-targets)**2).mean();co.zero_grad();closs.backward();co.step()
    path=ROOT/f'models/experiment_v1/seed_{seed}.pt';path.parent.mkdir(parents=True,exist_ok=True)
    torch.save(best,path)
    (out/f'training_{seed}.json').write_text(json.dumps(history,indent=2))
    print(f'Seed {seed}: selected update {best["metadata"]["selected_update"]}, validation reward {best_score:.4f}',flush=True)
    return path


def main():
    parser=argparse.ArgumentParser();parser.add_argument('--updates',type=int,default=200)
    args=parser.parse_args()
    if args.updates<1:parser.error('updates must be positive')
    torch.set_num_threads(1)
    manifest_path=ROOT/'configs/scenarios_v1.json';manifest=read_scenarios(manifest_path);splits=manifest['splits']
    out=ROOT/'results/experiment_v1';out.mkdir(parents=True,exist_ok=True)
    # Finish checkpoint selection for every seed before reading evaluation cases.
    paths=[train(seed,args.updates,splits,manifest_path,out) for seed in (469,470,471)]
    report=dict(manifest_sha256=sha256(manifest_path),updates=args.updates,summary=[],cases=[])
    for split in ('core_evaluation','stress_evaluation'):
        env=Environment()
        for policy in ('unity','volt_var'):
            rows=evaluate(env,splits[split],policy=policy)
            report['summary'].append(dict(split=split,policy=policy,seed=None,**metrics(rows)))
            report['cases'] += [dict(split=split,seed=None,**r) for r in rows]
        for path in paths:
            actor,checkpoint=load_policy(path);seed=checkpoint['metadata']['seed']
            rows=evaluate(env,splits[split],actor)
            report['summary'].append(dict(split=split,policy='learned',seed=seed,**metrics(rows)))
            report['cases'] += [dict(split=split,seed=seed,**r) for r in rows]
    (out/'evaluation.json').write_text(json.dumps(report,indent=2))
    fig,axes=plt.subplots(1,2,figsize=(11,5),layout='constrained')
    for ax,split,title in zip(axes,('core_evaluation','stress_evaluation'),('Core: 75–120% load','Stress: 135–150% load')):
        rows=[r for r in report['summary'] if r['split']==split]
        if any(r['failed'] for r in rows):raise RuntimeError('Failures recorded; plot withheld')
        baseline=[r['mean_worst_exceedance_pu'] for r in rows[:2]]
        learned=[r['mean_worst_exceedance_pu'] for r in rows[2:]]
        ax.bar([0,1],baseline,color=['#777777','#007c83'],width=.6)
        ax.bar(2,np.mean(learned),color='#b65a16',width=.6)
        ax.scatter([1.9,2.,2.1],learned,c='black',s=30,zorder=3,label='Individual training seeds')
        ax.set(xticks=[0,1,2],xticklabels=['Unity PF','Volt–VAR','Learned'],ylabel='Mean worst voltage exceedance (pu)',title=title)
        ax.legend(fontsize=9);ax.spines[['top','right']].set_visible(False)
    fig.suptitle('Does the learning result repeat? Lower is better\nValidation-selected checkpoints; original three 500 kVA inverters')
    fig.savefig(out/'seed_comparison.png',dpi=160);plt.close(fig)
    for r in report['summary']:print(r)
    print('Reserved final split was not evaluated. Original three_agents.pt unchanged.')
if __name__=='__main__':main()
