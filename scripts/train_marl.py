"""Train a shared local actor with centralized baseline; save and evaluate."""
import sys,json,argparse,time,hashlib
from pathlib import Path
ROOT=Path(__file__).resolve().parents[1]
sys.path.insert(0,str(ROOT/'src'))
import numpy as np
import torch
from grid_controller.marl import Actor,Critic,Environment
from grid_controller.core import volt_var

def main():
    parser=argparse.ArgumentParser()
    parser.add_argument('--updates',type=int,default=100)
    parser.add_argument('--seed',type=int,default=469)
    args=parser.parse_args()
    torch.set_num_threads(1);torch.manual_seed(args.seed)
    rng=np.random.default_rng(args.seed)
    actor,critic,env=Actor(),Critic(),Environment()
    ao=torch.optim.Adam(actor.parameters(),lr=.003)
    co=torch.optim.Adam(critic.parameters(),lr=.003)
    history=[]
    for update in range(args.updates):
        logs=[];states=[];rewards=[]
        for _ in range(16):
            obs,state=env.reset(rng.uniform(.65,1.2),rng.uniform(.15,.85))
            action,logp=actor.sample(torch.tensor(obs))
            reward,_=env.step(action.detach().numpy())
            logs.append(logp.sum());states.append(state);rewards.append(reward)
        values=critic(torch.tensor(np.array(states)))
        targets=torch.tensor(rewards,dtype=torch.float32)
        advantage=targets-values.detach()
        loss=-(torch.stack(logs)*advantage).mean()
        ao.zero_grad();loss.backward();torch.nn.utils.clip_grad_norm_(actor.parameters(),1);ao.step()
        closs=((values-targets)**2).mean()
        co.zero_grad();closs.backward();co.step()
        history.append(float(targets.mean()))
    actor.eval()
    path=ROOT/'models/three_agents.pt'
    metadata={'seed':args.seed,'updates':args.updates,'algorithm':'one-step centralized-baseline policy gradient','buses':[6,18,33],'features':['local_voltage_pu','solar_fraction','id0','id1','id2'],'thermal_constraints':'not evaluated; ampacities unavailable','training_region':{'load':[.65,1.2],'solar':[.15,.85]},'feeder_hash':hashlib.sha256((ROOT/'data/feeders/ieee33/Lines.dss').read_bytes()).hexdigest()}
    torch.save({'actor':actor.state_dict(),'critic':critic.state_dict(),'metadata':metadata},path)
    loaded=Actor();loaded.load_state_dict(torch.load(path,weights_only=True)['actor']);loaded.eval()
    rows=[]
    for load in (.5,1.35,1.5):
        for solar in (.05,.95,1.):
            for policy in ('unity','volt_var','learned'):
                obs,_=env.reset(load,solar)
                start=time.perf_counter()
                with torch.no_grad():
                    action=loaded.act(torch.tensor(obs)).numpy() if policy=='learned' else np.array([[1,volt_var(o[0]) if policy=='volt_var' else 0] for o in obs])
                latency=time.perf_counter()-start
                try:
                    reward,info=env.step(action)
                    rows.append(dict(load=load,solar=solar,policy=policy,reward=reward,inference_seconds=latency,failed=False,**info))
                except RuntimeError:
                    rows.append(dict(load=load,solar=solar,policy=policy,failed=True))
    out=ROOT/'results/marl';out.mkdir(parents=True,exist_ok=True)
    (out/'evaluation.json').write_text(json.dumps({'metadata':metadata,'training_rewards':history,'held_out_cases':rows},indent=2))
    for policy in ('unity','volt_var','learned'):
        cases=[r for r in rows if r['policy']==policy and not r['failed']]
        print(policy,'mean reward',np.mean([r['reward'] for r in cases]),'voltage violations',sum(r['voltage_violation'] for r in cases),'/',len(cases))
    print('Saved',path)
if __name__=='__main__':main()
