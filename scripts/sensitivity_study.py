"""Controlled capacity, placement, and agent-count sensitivity study."""
from pathlib import Path
import sys,json
ROOT=Path(__file__).resolve().parents[1]
sys.path.insert(0,str(ROOT/'src'))
from centralized_reference import search
import numpy as np
import opendssdirect as dss
import matplotlib.pyplot as plt
from grid_controller.core import project_action,volt_var
from grid_controller.feeder import read_case,reference_flow

CONFIGS=[
 ('Baseline',[6,18,33],1500),
 ('Larger: 1800 kVA',[6,18,33],1800),
 ('Larger: 2250 kVA',[6,18,33],2250),
 ('Relocate: 14,18,33',[14,18,33],1500),
 ('Relocate: 14,30,33',[14,30,33],1500),
 ('6 agents: 1500 kVA',[6,14,18,26,30,33],1500),
]
class StudyEnvironment:
    def __init__(self,buses,total_kva):
        self.buses=buses;self.rating=total_kva/len(buses);self.pmax=1200/len(buses)
    def reset(self,load,solar):
        self.solar=solar
        dss.Text.Command(f'Redirect "{ROOT / "data/feeders/ieee33/Master.dss"}"')
        dss.Solution.LoadMult(load)
        dss.Text.Command('New XYCurve.eff Npts=2 Xarray=[0 1] Yarray=[1 1]')
        for b in self.buses:
            dss.Text.Command(f'New PVSystem.pv{b} Bus1=bus{b}.1.2.3 Phases=3 Conn=wye kV=12.66 kVA={self.rating} Pmpp={self.pmax} irradiance={solar} EffCurve=eff %CutIn=0 %CutOut=0 Model=1 Vminpu=.5 Vmaxpu=1.5 Balanced=yes WattPriority=yes PFPriority=no kvarMax={self.rating} kvarMaxAbs={self.rating} %PMinNoVars=0 %PMinkvarMax=0 kvar=0')
        dss.Solution.Solve()
        if not dss.Solution.Converged():raise RuntimeError('Reset failed')
        return self.voltages()
    def voltages(self):
        v=[]
        for b in range(1,34):
            dss.Circuit.SetActiveBus(f'bus{b}');v.append(np.mean(dss.Bus.puVmagAngle()[::2]))
        return np.array(v)
    def step(self,a):
        requested=[]
        for b,(p,q) in zip(self.buses,a):
            x=project_action(p,q,self.pmax*self.solar,self.rating);requested.append([x.p_kw,x.q_kvar])
            dss.Text.Command(f'Edit PVSystem.pv{b} %Pmpp={100*x.p_kw/self.pmax} kvar={x.q_kvar}')
        dss.Solution.Solve()
        if not dss.Solution.Converged():raise RuntimeError('Solve failed')
        actual=[]
        for b in self.buses:
            dss.Circuit.SetActiveElement(f'PVSystem.pv{b}');p=np.array(dss.CktElement.Powers());actual.append([-p[::2].sum(),-p[1::2].sum()])
        actual=np.array(actual);np.testing.assert_allclose(actual,requested,atol=.02,rtol=0)
        if np.any(np.hypot(actual[:,0],actual[:,1])>self.rating+.02):raise AssertionError('Capability violation')
        v=self.voltages();ex=np.maximum(np.maximum(.95-v,v-1.05),0)
        curtail=max(0,1-actual[:,0].sum()/(1200*self.solar))
        return -10*np.mean((ex/.05)**2)-curtail,dict(voltages=v.tolist(),worst_exceedance_pu=float(ex.max()),curtailment=curtail,p_kw=actual[:,0].tolist(),q_kvar=actual[:,1].tolist(),losses_kw=dss.Circuit.Losses()[0]/1000)

def main():
    source,branches=read_case(ROOT/'data/feeders/ieee33/source/case33bw.m')
    rows=[];summary=[]
    for name,buses,kva in CONFIGS:
        env=StudyEnvironment(buses,kva);n=len(buses)
        for load in (.5,1.35,1.5):
            for solar in (.05,.95,1.):
                v=env.reset(load,solar)
                rng=np.random.default_rng(469)
                starts=[np.array([[1,0]]*n),np.array([[1,volt_var(v[b-1])] for b in buses]),np.array([[1,1]]*n),np.array([[.5,1]]*n),np.array([[0,1]]*n)]
                starts += [np.column_stack((rng.uniform(0,1,n),rng.uniform(-1,1,n))) for _ in range(4)]
                result=search(env,starts,'voltage')
                net=source.copy();net[:,2:4]*=load
                for i,b in enumerate(buses):net[b-1,2:4]-=[result['p_kw'][i],result['q_kvar'][i]]
                ref,loss=reference_flow(net,branches)
                np.testing.assert_allclose(ref,result['voltages'],atol=1e-6,rtol=0)
                if abs(loss-result['losses_kw'])>.01:raise AssertionError('Loss mismatch')
                rows.append(dict(configuration=name,buses=buses,total_kva=kva,total_p_available_kw=1200*solar,load=load,solar=solar,**result))
        cases=[r for r in rows if r['configuration']==name]
        item=dict(configuration=name,violating_cases=sum(r['worst_exceedance_pu']>1e-6 for r in cases),mean_exceedance_pu=float(np.mean([r['worst_exceedance_pu'] for r in cases])),worst_exceedance_pu=max(r['worst_exceedance_pu'] for r in cases),mean_curtailment_percent=100*float(np.mean([r['curtailment'] for r in cases])),failed_search_trials=sum(r['solver_failures'] for r in cases))
        summary.append(item);print(item,flush=True)
    out=ROOT/'results/sensitivity';out.mkdir(parents=True,exist_ok=True)
    (out/'study.json').write_text(json.dumps({'method':'voltage-first multi-start coordinate search; best found, no global certificate','total_p_nameplate_kw':1200,'scenarios':9,'summary':summary,'cases':rows},indent=2))
    fig,axes=plt.subplots(1,3,figsize=(14,6),layout='constrained')
    labels=[r['configuration'] for r in summary];y=np.arange(len(labels))
    for ax,key,title,unit in zip(axes,['mean_exceedance_pu','violating_cases','mean_curtailment_percent'],['Voltage violation severity','Cases still outside band','Solar power curtailed'],['Mean worst exceedance (pu)','Count out of 9','Mean available power unused (%)']):
        vals=[r[key] for r in summary];bars=ax.barh(y,vals,color=['#666666','#397b9c','#397b9c','#568356','#568356','#996a3a'])
        ax.set_yticks(y,labels if ax==axes[0] else ['']*len(labels));ax.invert_yaxis()
        ax.set(title=title,xlabel=unit,xlim=(0,max(vals)*1.3 or 1));ax.spines[['top','right']].set_visible(False)
        ax.bar_label(bars,labels=[f'{v:.3g}' if v>1e-5 else '0' for v in vals],padding=3)
    fig.suptitle('Does capacity, location, or agent count help?\nSame 9 scenarios · 1200 kW total PV in every configuration · best-found centralized control')
    fig.savefig(out/'comparison.png',dpi=160);plt.close(fig)
if __name__=='__main__':main()
