"""Separate synthetic spatial-demand/irradiance scenario model for feasibility audits."""
import numpy as np
import opendssdirect as dss
from grid_controller.marl import ROOT, BUSES
from grid_controller.core import project_action
from grid_controller.feeder import read_case,reference_flow

# Four-region map: trunk (PV 6), far main (PV 18), both no-PV laterals, lower lateral (PV 33).
# Five-region map splits the no-PV laterals (19-22 from bus 2, 23-25 from bus 3).
def region(bus, n=4):
    if n == 4:
        return 0 if bus <= 6 else 1 if bus <= 18 else 2 if bus <= 25 else 3
    if n == 5:
        return 0 if bus <= 6 else 1 if bus <= 18 else 2 if bus <= 22 else 3 if bus <= 25 else 4
    raise ValueError('Expected 4 or 5 load regions')

class SpatialEnvironment:
    def reset(self,case):
        self.case=case
        self.pmax=case.get("pv_nameplate_kw",400)
        self.rating=case.get("inverter_kva",500)
        factors=np.array(case['regional_load'],dtype=float);self.solar=np.array(case['solar'],dtype=float)
        if factors.ndim!=1 or factors.shape[0] not in (4,5) or self.solar.shape!=(3,) or not np.isfinite([*factors,*self.solar,case['source_pu']]).all():raise ValueError('Invalid scenario')
        if np.any(factors<0) or np.any(self.solar<=0) or np.any(self.solar>1) or not .98<=case['source_pu']<=1.05:raise ValueError('Scenario out of range')
        self.n_regions=int(factors.shape[0])
        self.buses,self.branches=read_case(ROOT/'data/feeders/ieee33/source/case33bw.m')
        self.loads=self.buses.copy()
        dss.Text.Command(f'Redirect "{ROOT / "data/feeders/ieee33/Master.dss"}"')
        dss.Text.Command(f'Edit Vsource.source pu={case["source_pu"]}')
        for row in self.loads:
            b=int(row[0]);row[2:4]*=factors[region(b,self.n_regions)]
            if b>1:dss.Text.Command(f'Edit Load.load{b} kW={row[2]} kvar={row[3]}')
        dss.Text.Command(f'Redirect "{ROOT / "data/feeders/ieee33/MultiPV.dss"}"')
        for b,solar in zip(BUSES,self.solar):dss.Text.Command(f'Edit PVSystem.pv{b} irradiance={solar} Pmpp={self.pmax} kVA={self.rating} kvarMax={self.rating} kvarMaxAbs={self.rating} kvar=0')
        self.solve()
        return self.voltages()
    def solve(self):
        dss.Solution.Solve()
        if not dss.Solution.Converged():raise RuntimeError('Spatial solve failed')
    def voltages(self):
        v=[]
        for b in range(1,34):
            dss.Circuit.SetActiveBus(f'bus{b}');v.append(np.mean(dss.Bus.puVmagAngle()[::2]))
        return np.array(v)
    def step(self,actions):
        actions=np.asarray(actions)
        if actions.shape!=(3,2) or not np.isfinite(actions).all():raise ValueError('Invalid action')
        requested=[]
        for b,solar,(p,q) in zip(BUSES,self.solar,actions):
            x=project_action(p,q,self.pmax*solar,self.rating);requested.append([x.p_kw,x.q_kvar])
            dss.Text.Command(f'Edit PVSystem.pv{b} %Pmpp={100*x.p_kw/self.pmax} kvar={x.q_kvar}')
        self.solve();actual=[]
        for b in BUSES:
            dss.Circuit.SetActiveElement(f'PVSystem.pv{b}');p=np.array(dss.CktElement.Powers());actual.append([-p[::2].sum(),-p[1::2].sum()])
        actual=np.array(actual);np.testing.assert_allclose(actual,requested,atol=.02,rtol=0)
        if np.any(np.hypot(actual[:,0],actual[:,1])>self.rating+.02):raise AssertionError('Capability failed')
        v=self.voltages();ex=np.maximum(np.maximum(.95-v,v-1.05),0)
        c=max(0,1-actual[:,0].sum()/(self.pmax*self.solar.sum()))
        return -10*np.mean((ex/.05)**2)-c,dict(voltages=v.tolist(),p_kw=actual[:,0].tolist(),q_kvar=actual[:,1].tolist(),worst_exceedance_pu=float(ex.max()),curtailment=c,losses_kw=dss.Circuit.Losses()[0]/1000)
    def verify(self,result):
        net=self.loads.copy()
        for i,b in enumerate(BUSES):net[b-1,2:4]-=[result['p_kw'][i],result['q_kvar'][i]]
        v,loss=reference_flow(net,self.branches,slack_pu=self.case['source_pu'])
        np.testing.assert_allclose(v,result['voltages'],atol=1e-6,rtol=0)
        if abs(loss-result['losses_kw'])>.01:raise AssertionError('Reference loss mismatch')
        return float(np.max(abs(v-np.array(result['voltages']))))
