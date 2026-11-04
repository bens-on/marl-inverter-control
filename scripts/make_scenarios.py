"""Create the fixed v1 split manifest once; refuse accidental replacement."""
from pathlib import Path
import json
import numpy as np
ROOT=Path(__file__).resolve().parents[1]

def main():
    path=ROOT/'configs/scenarios_v1.json'
    if path.exists():raise SystemExit('Manifest already exists; create a new version for changed scenarios.')
    rng=np.random.default_rng(20261104)
    splits={}
    for name,n,low,high in [('train',256,.75,1.2),('validation',24,.75,1.2),('core_evaluation',36,.75,1.2),('stress_evaluation',24,1.35,1.5),('reserved_final',48,.75,1.5)]:
        splits[name]=[dict(id=f'{name}_{i:03}',load=round(float(rng.uniform(low,high)),6),solar=round(float(rng.uniform(.05,1)),6)) for i in range(n)]
    path.write_text(json.dumps(dict(version=1,seed=20261104,description='Synthetic independent snapshots. Core splits share a range but no exact cases; stress holds out a load region. Reserved final is not run by the experiment script.',splits=splits),indent=2)+'\n')
    print(path)
if __name__=='__main__':main()
