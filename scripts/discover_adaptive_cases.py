"""Exploratory scenario selection; not held-out performance evaluation."""
from centralized_reference import ROOT,search
from grid_controller.adaptive_scenarios import SpatialEnvironment
from grid_controller.core import volt_var
import numpy as np,json

def main():
    rng=np.random.default_rng(9127);env=SpatialEnvironment();selected=[];audit=[]
    for index in range(300):
        # Synthetic feeder regions permit a heavily loaded lateral alongside a lightly loaded one.
        factors=[float(rng.uniform(.2,.8)),float(rng.uniform(.05,.2)),float(rng.uniform(.3,.8)),float(rng.uniform(1.1,1.8))]
        if index%2:factors[1],factors[3]=factors[3],factors[1]
        case=dict(id=f'spatial_{index:03}',source_pu=float(rng.uniform(1.00,1.04)),regional_load=np.round(factors,3).tolist(),solar=np.round(rng.uniform(.5,1.,3),3).tolist(),pv_nameplate_kw=800,inverter_kva=1000)
        v=env.reset(case)
        starts=[np.array([[1,q]]*3) for q in (-1,0,1)]
        local=np.array([[1,volt_var(v[b-1])] for b in (6,18,33)])
        baselines={}
        for name,a in zip(('negative_Q','zero_Q','positive_Q','local_volt_var'),starts+[local]):
            reward,info=env.step(a);baselines[name]=dict(actions=a.tolist(),reward=reward,**info)
        audit.append(dict(**case,baseline_exceedances={k:v['worst_exceedance_pu'] for k,v in baselines.items()}))
        # Seek gap over three uniform constants; retain local Volt-VAR as an honest comparator.
        if min(baselines[k]['worst_exceedance_pu'] for k in ('negative_Q','zero_Q','positive_Q'))<.0001:continue
        starts += [local]+[np.column_stack((rng.uniform(.7,1,3),rng.uniform(-1,1,3))) for _ in range(3)]
        result=search(env,starts,'voltage')
        if result['worst_exceedance_pu']<1e-6:
            result['reference_error_pu']=env.verify(result)
            selected.append(dict(scenario=case,baselines=baselines,coordinated=result))
            print('FOUND',case,'Q',np.round(result['q_kvar'],2),'curtail',result['curtailment'],flush=True)
        if len(selected)>=5:break
    out=ROOT/'results/adaptive_discovery';out.mkdir(parents=True,exist_ok=True)
    (out/'audit.json').write_text(json.dumps(dict(candidates=audit,selected=selected),indent=2))
    print('Selected',len(selected),'of',len(audit))
if __name__=='__main__':main()
