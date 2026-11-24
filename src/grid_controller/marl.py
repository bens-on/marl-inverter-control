"""Three-agent CTDE, one-step contextual actor-critic voltage control."""
from pathlib import Path
import numpy as np
import torch
from torch import nn
from torch.distributions import Normal
import opendssdirect as dss
from grid_controller.core import project_action
from grid_controller.thermal import branch_loading

BUSES = (6,18,33)
ROOT = Path(__file__).resolve().parents[2]

class Environment:
    def reset(self, load=1., solar=1.):
        self.solar = solar
        dss.Text.Command(f'Redirect "{ROOT / "data/feeders/ieee33/Master.dss"}"')
        dss.Text.Command(f'Redirect "{ROOT / "data/feeders/ieee33/MultiPV.dss"}"')
        dss.Solution.LoadMult(load)
        for b in BUSES: dss.Text.Command(f'Edit PVSystem.pv{b} irradiance={solar} kvar=0')
        self.solve()
        self.volts = self.voltages()
        obs = np.array([[self.volts[b-1],solar,*np.eye(3)[i]] for i,b in enumerate(BUSES)],dtype=np.float32)
        state = np.array([*self.volts,load,solar],dtype=np.float32)
        return obs,state
    def solve(self):
        dss.Solution.Solve()
        if not dss.Solution.Converged(): raise RuntimeError('Power flow failed')
    def voltages(self):
        values=[]
        for b in range(1,34):
            dss.Circuit.SetActiveBus(f'bus{b}')
            values.append(np.mean(dss.Bus.puVmagAngle()[::2]))
        return np.array(values)
    def step(self, actions):
        actions=np.asarray(actions)
        if actions.shape!=(3,2) or not np.isfinite(actions).all(): raise ValueError('Expected finite 3x2 actions')
        requested=[]
        for b,(p,q) in zip(BUSES,actions):
            x=project_action(p,q,400*self.solar,500)
            requested.append([x.p_kw,x.q_kvar])
            dss.Text.Command(f'Edit PVSystem.pv{b} %Pmpp={100*x.p_kw/400} kvar={x.q_kvar}')
        self.solve()
        actual=[]
        for b in BUSES:
            dss.Circuit.SetActiveElement(f'PVSystem.pv{b}')
            powers=np.array(dss.CktElement.Powers())
            actual.append([-powers[::2].sum(),-powers[1::2].sum()])
        actual=np.array(actual)
        np.testing.assert_allclose(actual,requested,atol=.02,rtol=0)
        v=self.voltages()
        excess=np.maximum(np.maximum(.95-v,v-1.05),0)
        curtail=max(0,1-actual[:,0].sum()/(1200*self.solar)) if self.solar else 0
        reward=-10*np.mean((excess/.05)**2)-curtail
        loading=branch_loading()
        return float(reward),dict(voltages=v.tolist(),p_kw=actual[:,0].tolist(),q_kvar=actual[:,1].tolist(),curtailment=curtail,voltage_violation=bool(excess.max()>0),worst_exceedance_pu=float(excess.max()),losses_kw=dss.Circuit.Losses()[0]/1000,max_loading_pu=float(loading.max()),overloaded=bool(loading.max()>1),branch_loading_pu=loading.tolist())

class Actor(nn.Module):
    def __init__(self):
        super().__init__()
        self.net=nn.Sequential(nn.Linear(5,32),nn.Tanh(),nn.Linear(32,32),nn.Tanh(),nn.Linear(32,2))
        self.logstd=nn.Parameter(torch.full((2,),-.7))
    def forward(self,x): return self.net(x)
    def sample(self,x):
        dist=Normal(self(x),self.logstd.exp())
        z=dist.sample()
        return self.transform(z),dist.log_prob(z).sum(-1)
    @staticmethod
    def transform(z): return torch.stack((torch.sigmoid(z[...,0]),torch.tanh(z[...,1])),dim=-1)
    def act(self,x): return self.transform(self(x))

class Critic(nn.Module):
    def __init__(self):
        super().__init__()
        self.net=nn.Sequential(nn.Linear(35,64),nn.Tanh(),nn.Linear(64,32),nn.Tanh(),nn.Linear(32,1))
    def forward(self,x): return self.net(x).squeeze(-1)
