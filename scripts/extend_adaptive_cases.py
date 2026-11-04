"""Add contrasting conditions to challenge a shared fixed joint action."""
from centralized_reference import ROOT,search
from grid_controller.adaptive_scenarios import SpatialEnvironment
from grid_controller.core import volt_var
import numpy as np,json

def main():
    path=ROOT/'configs/adaptive_witnesses.json';data=json.loads(path.read_text());env=SpatialEnvironment()
    for id,load,solar,source in [('low_solar_demand',1.2,.1,1.),('high_solar_light_load',.25,1.,1.04)]:
        case=dict(id=id,regional_load=[load]*4,solar=[solar]*3,source_pu=source,pv_nameplate_kw=800,inverter_kva=1000)
        v=env.reset(case);controls=[np.array([[1,q]]*3) for q in (-1,0,1)]+[np.array([[1,volt_var(v[b-1])] for b in (6,18,33)])]
        baselines={}
        for name,a in zip(('negative_Q','zero_Q','positive_Q','local_volt_var'),controls):
            reward,r=env.step(a);baselines[name]=dict(actions=a.tolist(),reward=reward,**r)
        result=search(env,controls,'voltage');result['reference_error_pu']=env.verify(result)
        if result['worst_exceedance_pu']>1e-6:raise AssertionError('No feasible witness')
        data['selected']=[e for e in data['selected'] if e['scenario']['id']!=id]
        data['selected'].append(dict(scenario=case,baselines=baselines,coordinated=result))
    data['selection']='Five discovered asymmetric cases plus two designed contrasting load/solar cases. Selection is diagnostic, not unbiased testing.'
    path.write_text(json.dumps(data,indent=2))
if __name__=='__main__':main()
