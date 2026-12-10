"""Frozen analytic study design; 12 training, 4 validation, 8 final whole days."""
from pathlib import Path
from datetime import datetime,timedelta
from zoneinfo import ZoneInfo
import numpy as np
import json
ROOT=Path(__file__).resolve().parents[1]


def main():
    output=ROOT/'configs/lv12_learning_profiles_v1.json'
    if output.exists():raise FileExistsError('Refusing to overwrite frozen study inputs')
    rng=np.random.default_rng(20261123);families=['sunny','cloudy','high_demand','uneven_households']
    days=[];splits={'training':[],'validation':[],'reserved_final':[]}
    for repetition in range(6):
        for family in families:
            index=len(days);begin=datetime(2026,7,1,tzinfo=ZoneInfo('America/Chicago'))+timedelta(days=index)
            split='training' if repetition<3 else 'validation' if repetition==3 else 'reserved_final'
            day_id=f'{family}_{repetition+1:02}';splits[split].append(day_id)
            sunrise=rng.uniform(5.5,6.5);daylight=rng.uniform(12.,14.)
            solar_scale=rng.uniform(.85,1.03);house_solar=rng.uniform(.85,1.0,12)
            house_demand=rng.uniform(.85,1.15,12)
            cloud_centers=rng.uniform(9,16,3);cloud_depths=rng.uniform(.2,.65,3);cloud_widths=rng.uniform(.4,1.0,3)
            if family=='uneven_households':
                house_solar=rng.uniform(.35,1.05,12);house_demand=rng.uniform(.6,1.45,12)
            samples=[]
            for step in range(48):
                h=step/2;angle=np.pi*(h-sunrise)/daylight
                daylight_value=max(0.,np.sin(angle)) if sunrise<=h<=sunrise+daylight else 0.
                solar=solar_scale*daylight_value*house_solar
                if family=='cloudy':
                    cloud=1-sum(depth*np.exp(-((h-center)/width)**2) for center,depth,width in zip(cloud_centers,cloud_depths,cloud_widths))
                    solar*=max(.15,cloud)
                base=.22+.12*np.exp(-((h-7)/1.8)**2)+.30*np.exp(-((h-19.5)/2.3)**2)
                if family=='high_demand':base+=.30*np.exp(-((h-20)/3.)**2)+.12
                load=6.25*np.clip(base*house_demand,.12,.95)
                samples.append(dict(timestamp=(begin+timedelta(minutes=30*step)).isoformat(),duration_seconds=1800,
                                    load_kw=np.round(load,6).tolist(),irradiance_kw_m2=np.round(solar,6).tolist()))
            days.append(dict(id=day_id,date=begin.date().isoformat(),family=family,samples=samples))
    payload=dict(schema=1,timezone='America/Chicago',provenance=dict(kind='synthetic',source='Analytic generator scripts/make_lv12_learning_profiles.py, RNG seed 20261123',limitations='Controlled synthetic study, not measured weather or reproduction of published profiles. Calendar dates identify splits only.',design='Four families, all present in each split; whole-day generalization within specified distributions, not unseen-family generalization.'),
                 pv_ids=[f'pv_h{i}' for i in range(1,13)],load_ids=[f'l{i}' for i in range(1,13)],splits=splits,days=days)
    output.write_text(json.dumps(payload,indent=2)+'\n');print(output)


if __name__=='__main__':main()
