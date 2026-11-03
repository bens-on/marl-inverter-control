"""Inspect nominal and intermediate loads; this is diagnostic, not final testing."""
from sensitivity_study import StudyEnvironment, ROOT, read_case, reference_flow, search
import numpy as np
import json

def main():
    source,branches=read_case(ROOT/'data/feeders/ieee33/source/case33bw.m')
    rows=[]
    for kva in (1500,2250):
        env=StudyEnvironment([6,18,33],kva)
        for load in (.75,1.,1.2):
            for solar in (.05,.5,1.):
                env.reset(load,solar)
                starts=[np.array([[1,0]]*3),np.array([[1,1]]*3),np.array([[.5,1]]*3),np.array([[0,1]]*3)]
                result=search(env,starts,'voltage')
                net=source.copy();net[:,2:4]*=load
                for i,b in enumerate((6,18,33)):net[b-1,2:4]-=[result['p_kw'][i],result['q_kvar'][i]]
                v,loss=reference_flow(net,branches)
                np.testing.assert_allclose(v,result['voltages'],atol=1e-6,rtol=0)
                if abs(loss-result['losses_kw'])>.01:raise AssertionError('Loss mismatch')
                row=dict(total_kva=kva,load=load,solar=solar,min_voltage=min(result['voltages']),**result)
                rows.append(row)
                print(f'{kva} kVA | load {load:.2f}, solar {solar:.2f} | minimum {row["min_voltage"]:.6f} pu',flush=True)
    out=ROOT/'results/operating_range';out.mkdir(parents=True,exist_ok=True)
    (out/'checks.json').write_text(json.dumps(rows,indent=2))
if __name__=='__main__':main()
