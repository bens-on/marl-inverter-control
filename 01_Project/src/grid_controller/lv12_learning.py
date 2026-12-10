"""Shared local actor + centralized critic, episodic clipped PPO with GAE.

Twelve agents receive a common feeder reward. PPO clips each agent's ratio;
advantages come from the centralized value function. This is a MAPPO-style
implementation for quasi-static daily episodes, not dynamic inverter control.
"""
import copy
import hashlib
import json
from datetime import datetime
from pathlib import Path
import numpy as np
import torch
from torch import nn
from torch.distributions import Normal
from grid_controller.lv12 import LV12Environment,ROOT
from grid_controller.lv12_availability import AvailabilityProbe
from grid_controller.lv12_control import valid_dispatch,curtailed_kw
from grid_controller.lv12_profiles import summarize

N_AGENTS=12
FEATURES=['voltage_deviation_over_0_05','available_ac_over_kva','local_load_kw_over_kva',
          'previous_p_over_kva','previous_q_over_kva','local_clock_sin','local_clock_cos']+[f'id_{i+1}' for i in range(12)]
OBS_DIM=len(FEATURES);STATE_DIM=N_AGENTS*OBS_DIM+1
CONTRACT_FILES=['src/grid_controller/lv12.py','src/grid_controller/lv12_availability.py',
                'src/grid_controller/lv12_learning.py','data/feeders/lv12/source/12housenew.dss']


def sha256(path):return hashlib.sha256(Path(path).read_bytes()).hexdigest()


def contract(profile_path,study_path):
    return dict(schema=1,features=FEATURES,agents=[f'pv_h{i}' for i in range(1,13)],
                input_scaling='fixed engineering scales, no fitted test statistics',
                actions='sigmoid P fraction; tanh Q fraction of remaining capability; per-device kvar limits',
                monitoring='explicit household line-to-line; native InvControls disabled for learned actions',
                profile_sha256=sha256(profile_path),study_sha256=sha256(study_path),
                files={path:sha256(ROOT/path) for path in CONTRACT_FILES})


class Actor(nn.Module):
    def __init__(self):
        super().__init__()
        self.net=nn.Sequential(nn.Linear(OBS_DIM,64),nn.Tanh(),nn.Linear(64,64),nn.Tanh(),nn.Linear(64,2))
        nn.init.orthogonal_(self.net[-1].weight,gain=.01)
        with torch.no_grad():self.net[-1].bias.copy_(torch.tensor([2.2,-.7]))
        self.logstd=nn.Parameter(torch.tensor([-.7,-.7]))
    def forward(self,obs):return self.net(obs)
    def distribution(self,obs):return Normal(self(obs),self.logstd.clamp(-2.5,.2).exp())
    @staticmethod
    def transform(z):return torch.stack((torch.sigmoid(z[...,0]),torch.tanh(z[...,1])),dim=-1)
    def statistics(self,obs,z):
        dist=self.distribution(obs)
        # P is irrelevant when no solar is available; remove nuisance variance.
        mask=torch.stack(((obs[...,1]>1e-6).to(obs.dtype),torch.ones_like(obs[...,1])),dim=-1)
        return (dist.log_prob(z)*mask).sum(-1),(dist.entropy()*mask).sum(-1)
    def sample(self,obs):
        z=self.distribution(obs).sample();lp,_=self.statistics(obs,z)
        return self.transform(z),z,lp
    def act(self,obs):return self.transform(self(obs))


class Critic(nn.Module):
    def __init__(self):
        super().__init__()
        self.net=nn.Sequential(nn.Linear(STATE_DIM,96),nn.Tanh(),nn.Linear(96,64),nn.Tanh(),nn.Linear(64,1))
    def forward(self,state):return self.net(state).squeeze(-1)


def gae(rewards,values,dones,gamma=.99,lam=.95):
    rewards=np.asarray(rewards);values=np.asarray(values);dones=np.asarray(dones)
    if rewards.shape!=values.shape or rewards.shape!=dones.shape:raise ValueError('Matching trajectory arrays required')
    advantages=np.zeros_like(rewards,dtype=np.float32);following=0.
    for t in range(len(rewards)-1,-1,-1):
        next_value=values[t+1] if t+1<len(values) else 0.
        live=1.-float(dones[t]);delta=rewards[t]+gamma*live*next_value-values[t]
        following=delta+gamma*lam*live*following;advantages[t]=following
    return advantages,advantages+values


def clipped_loss(new_logp,old_logp,advantages,epsilon=.2):
    ratio=(new_logp-old_logp).exp()
    a=advantages.unsqueeze(-1)
    loss=-torch.minimum(ratio*a,ratio.clamp(1-epsilon,1+epsilon)*a).mean()
    return loss,ratio


def reward_terms(result,available,settings):
    if not valid_dispatch(result):return dict(total=settings['solver_failure'],failed=True)
    excess=max(max(0.,result['pv_power'][name]['p_kw']-a) for name,a in available.items())
    if excess>.001:return dict(total=settings['solver_failure'],failed=True,availability_excess_kw=excess)
    v=result['worst_exceedance_pu'];t=max(0.,result['max_transformer_loading_pu']-1.)
    curtail=curtailed_kw(result,available)/max(sum(available.values()),1e-9)
    effort=float(np.mean([(x['q_kvar']/3.7)**2 for x in result['pv_power'].values()]))
    indicator=int(v>settings['feasibility_tolerance'])+int(t>settings['feasibility_tolerance'])
    total=-(settings['voltage_severity_weight']*(v/settings['voltage_scale_pu'])**2+
            settings['transformer_severity_weight']*(t/settings['transformer_scale_pu'])**2+
            settings['violation_indicator_weight']*indicator+settings['curtailment_weight']*curtail+
            settings['reactive_effort_weight']*effort)
    return dict(total=float(total),failed=False,voltage_exceedance_pu=v,transformer_exceedance_pu=t,
                curtailment_fraction=float(curtail),reactive_effort=effort)


class DayEpisode:
    def __init__(self,day,reward_settings):
        self.day=day;self.settings=reward_settings;self.env=LV12Environment()
        self.env.reset('external','line_to_line');self.probe=AvailabilityProbe(self.env.pv_specs)
        self.index=0;self.previous=np.zeros((12,2));self.rows=[];self.done=False
        self.start=datetime.fromisoformat(day['samples'][0]['timestamp'])
    def observe(self):
        sample=self.day['samples'][self.index]
        stamp=datetime.fromisoformat(sample['timestamp']);self.hour=(stamp-self.start).total_seconds()/3600
        self.env.engine.Solution.DblHour(self.hour)
        self.available=self.probe.measure(sample['irradiance_kw_m2'])
        pre=self.env.solve(np.asarray(sample['load_kw'])/6.25,sample['irradiance_kw_m2'])
        if not pre['success']:raise RuntimeError('Pre-control power flow failed; no valid observations')
        v=np.array(list(pre['household_voltage_pu'].values()))
        local=np.column_stack(((v-1.)/.05,np.array(list(self.available.values()))/8.4,
                               np.asarray(sample['load_kw'])/8.4,self.previous/8.4,
                               np.full(12,np.sin(2*np.pi*self.hour/24)),np.full(12,np.cos(2*np.pi*self.hour/24)),np.eye(12))).astype(np.float32)
        state=np.r_[local.ravel(),pre['max_transformer_loading_pu']].astype(np.float32)
        return local,state
    def step(self,actions):
        sample=self.day['samples'][self.index];result=self.env.dispatch(actions)
        terms=reward_terms(result,self.available,self.settings)
        self.rows.append(dict(timestamp=sample['timestamp'],duration_seconds=sample['duration_seconds'],
                              available_ac_kw=self.available.copy(),accounting_valid=not terms['failed'],
                              result=result,reward_terms=terms,actions=np.asarray(actions).tolist()))
        self.index+=1;self.done=terms['failed'] or self.index==len(self.day['samples'])
        if not terms['failed']:self.previous=np.array([[p['p_kw'],p['q_kvar']] for p in result['pv_power'].values()])
        return terms['total'],self.done
    def finish_failed(self,reason):
        # Remaining intervals are unknown, not invented zero-energy successes.
        for sample in self.day['samples'][self.index:]:
            available=self.probe.measure(sample['irradiance_kw_m2'])
            self.rows.append(dict(timestamp=sample['timestamp'],duration_seconds=sample['duration_seconds'],
                                  available_ac_kw=available,accounting_valid=False,
                                  result=dict(success=False,error=reason,not_simulated_after_termination=True),
                                  reward_terms=dict(total=self.settings['solver_failure'],failed=True)))
        self.done=True
    def report(self):
        return dict(day_id=self.day['id'],family=self.day.get('family'),rows=self.rows,summary=summarize(self.rows))


def evaluate(actor,days,reward_settings):
    actor.eval();runs=[]
    for day in days:
        episode=DayEpisode(day,reward_settings)
        while not episode.done:
            try:obs,_=episode.observe()
            except RuntimeError as error:episode.finish_failed(str(error));break
            with torch.no_grad():actions=actor.act(torch.tensor(obs)).numpy()
            _,done=episode.step(actions)
            if done and episode.index<len(day['samples']):episode.finish_failed('Episode terminated after invalid dispatch')
        runs.append(episode.report())
    return runs


def selection_score(runs):
    failed=sum(r['summary']['failed_hours'] for r in runs)
    violation=sum(r['summary']['constraint_violation_hours'] for r in runs)
    severity=sum(row['duration_seconds']/3600*(max(0.,row['result']['worst_exceedance_pu']-1e-6)/.05+
                max(0.,row['result']['max_transformer_loading_pu']-1.-1e-6)/.25)
                for run in runs for row in run['rows'] if row['accounting_valid'])
    curtailed=sum(r['summary']['observed_curtailed_kwh'] for r in runs)
    return (float(failed),float(violation),float(severity),float(curtailed))


def load_policy(path,expected_contract):
    data=torch.load(path,map_location='cpu',weights_only=True)
    if data['contract']!=expected_contract:raise ValueError('Policy/data/model contract mismatch')
    actor=Actor();actor.load_state_dict(data['actor']);actor.eval()
    return actor,data


def train(seed,days,validation,settings,expected_contract,output):
    torch.manual_seed(seed);rng=np.random.default_rng(seed);actor=Actor();critic=Critic()
    actor_optimizer=torch.optim.Adam(actor.parameters(),lr=settings['actor_learning_rate'])
    critic_optimizer=torch.optim.Adam(critic.parameters(),lr=settings['critic_learning_rate'])
    best=None;best_score=None;history=[];diagnostics=[]
    for update in range(settings['updates']+1):
        if update%settings['validation_interval']==0 or update==settings['updates']:
            runs=evaluate(actor,validation,settings['reward']);score=selection_score(runs)
            history.append(dict(update=update,selection_score=score))
            if best_score is None or score<best_score:
                best_score=score;best=dict(actor=copy.deepcopy(actor.state_dict()),critic=copy.deepcopy(critic.state_dict()),
                                         contract=expected_contract,metadata=dict(seed=seed,selected_update=update,validation_score=list(score),
                                         algorithm='shared local actor / centralized critic, episodic per-agent clipped PPO + GAE',torch_version=str(torch.__version__)))
            print('seed',seed,'update',update,'validation',np.round(score,4).tolist(),flush=True)
            actor.train()
        if update==settings['updates']:break
        observations=[];states=[];latents=[];old_logps=[];rewards=[];values=[];dones=[];failures=0
        for index in rng.integers(0,len(days),size=settings['rollout_days_per_update']):
            episode=DayEpisode(days[index],settings['reward']);episode_start=len(rewards)
            while not episode.done:
                try:obs,state=episode.observe()
                except RuntimeError:
                    failures+=1
                    if len(rewards)==episode_start:raise RuntimeError('Training day has no valid initial observation')
                    rewards[-1]+=settings['reward']['solver_failure'];dones[-1]=True
                    break
                with torch.no_grad():
                    action,z,lp=actor.sample(torch.tensor(obs));value=float(critic(torch.tensor(state)))
                reward,done=episode.step(action.numpy())
                observations.append(obs);states.append(state);latents.append(z.numpy());old_logps.append(lp.numpy())
                rewards.append(reward);values.append(value);dones.append(done)
                failures+=int(episode.rows[-1]['reward_terms']['failed'])
        advantages,returns=gae(rewards,values,dones,settings['gamma'],settings['gae_lambda'])
        advantages=(advantages-advantages.mean())/(advantages.std()+1e-8)
        obs=torch.tensor(np.array(observations));state=torch.tensor(np.array(states));z=torch.tensor(np.array(latents))
        old=torch.tensor(np.array(old_logps));adv=torch.tensor(advantages,dtype=torch.float32);target=torch.tensor(returns,dtype=torch.float32)
        actor_losses=[];critic_losses=[];entropies=[];clips=[];kls=[]
        for _ in range(settings['ppo_epochs']):
            order=rng.permutation(len(rewards))
            for start in range(0,len(order),settings['minibatch_steps']):
                idx=order[start:start+settings['minibatch_steps']]
                lp,entropy=actor.statistics(obs[idx],z[idx])
                loss,ratio=clipped_loss(lp,old[idx],adv[idx],settings['clip_ratio'])
                loss-=settings['entropy_coefficient']*entropy.mean()
                value=critic(state[idx]);value_loss=.5*((value-target[idx])**2).mean()
                if not torch.isfinite(loss+value_loss):raise RuntimeError('Nonfinite training loss')
                actor_optimizer.zero_grad();loss.backward();nn.utils.clip_grad_norm_(actor.parameters(),settings['gradient_clip']);actor_optimizer.step()
                critic_optimizer.zero_grad();value_loss.backward();nn.utils.clip_grad_norm_(critic.parameters(),settings['gradient_clip']);critic_optimizer.step()
                actor_losses.append(float(loss.detach()));critic_losses.append(float(value_loss.detach()));entropies.append(float(entropy.mean().detach()))
                clips.append(float(((ratio-1).abs()>settings['clip_ratio']).float().mean().detach()))
                kls.append(float(((ratio-1)-(lp-old[idx])).mean().detach()))
        diagnostics.append(dict(update=update+1,steps=len(rewards),mean_reward=float(np.mean(rewards)),failed_transitions=failures,
                                actor_loss=float(np.mean(actor_losses)),critic_loss=float(np.mean(critic_losses)),latent_entropy=float(np.mean(entropies)),
                                clip_fraction=float(np.mean(clips)),approximate_kl=float(np.mean(kls)),logstd=actor.logstd.detach().tolist()))
    output.mkdir(parents=True,exist_ok=True);path=output/f'seed_{seed}.pt';torch.save(best,path)
    (output/f'training_{seed}.json').write_text(json.dumps(dict(validation=history,diagnostics=diagnostics),indent=2)+'\n')
    loaded,_=load_policy(path,expected_contract)
    np.testing.assert_allclose(selection_score(evaluate(loaded,validation,settings['reward'])),
                               best['metadata']['validation_score'],atol=1e-7,rtol=0)
    return path
