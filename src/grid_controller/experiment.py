"""Reproducible scenario manifests and strict policy checkpoint contracts."""
from pathlib import Path
import hashlib
import json
import torch
from grid_controller.marl import Actor, BUSES, ROOT

FEATURES=['local_voltage_pu','solar_fraction','id0','id1','id2']
MODEL_FILES=['data/feeders/ieee33/Master.dss','data/feeders/ieee33/Lines.dss',
             'data/feeders/ieee33/Loads.dss','data/feeders/ieee33/MultiPV.dss',
             'src/grid_controller/core.py','src/grid_controller/marl.py']


def sha256(path):
    return hashlib.sha256(Path(path).read_bytes()).hexdigest()


def contract():
    return dict(schema=1,buses=list(BUSES),rating_kva=[500]*3,p_nameplate_kw=[400]*3,
                features=FEATURES,action_transform='sigmoid_P_tanh_Q_then_capability_projection',
                model_hashes={p:sha256(ROOT/p) for p in MODEL_FILES})


def load_policy(path):
    checkpoint=torch.load(path,map_location='cpu',weights_only=True)
    if checkpoint.get('contract')!=contract():
        raise ValueError('Policy contract differs from current feeder, features, or implementation; use a matching checkout or retrain')
    actor=Actor();actor.load_state_dict(checkpoint['actor']);actor.eval()
    return actor,checkpoint


def read_scenarios(path):
    manifest=json.loads(Path(path).read_text())
    ids=set();points=set()
    for name,cases in manifest['splits'].items():
        if not cases:raise ValueError(f'Empty split: {name}')
        for case in cases:
            point=(case['load'],case['solar'])
            if case['id'] in ids or point in points:raise ValueError('Duplicate scenario across splits')
            if not (.5<=point[0]<=1.5 and 0<point[1]<=1):raise ValueError('Scenario outside declared range')
            ids.add(case['id']);points.add(point)
    return manifest
