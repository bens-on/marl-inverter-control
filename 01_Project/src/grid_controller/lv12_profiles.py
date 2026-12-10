"""Validated whole-day profiles and explicit interval energy accounting.

Each sample is held constant over [timestamp, timestamp + duration_seconds).
Independent daily episodes reset controller state; days never cross splits.
"""
from datetime import datetime,date,timedelta,timezone
from zoneinfo import ZoneInfo
import json
from pathlib import Path
import numpy as np
from grid_controller.lv12 import LV12Environment
from grid_controller.lv12_availability import AvailabilityProbe
from grid_controller.lv12_control import fixed_q_actions,centralized_search,valid_dispatch


def read_profiles(path):
    payload=json.loads(Path(path).read_text())
    if payload.get('schema')!=1:raise ValueError('Unsupported profile schema')
    provenance=payload.get('provenance',{})
    if provenance.get('kind') not in ('measured','paper_supplied','synthetic') or not provenance.get('source'):
        raise ValueError('Explicit profile provenance required')
    zone=ZoneInfo(payload['timezone'])
    if payload.get('pv_ids')!=[f'pv_h{i}' for i in range(1,13)] or payload.get('load_ids')!=[f'l{i}' for i in range(1,13)]:
        raise ValueError('Explicit ordered model IDs required')
    ids=set();dates=set();groups={}
    for split,day_ids in payload['splits'].items():
        for day_id in day_ids:
            if day_id in groups:raise ValueError('A day cannot occur in multiple splits')
            groups[day_id]=split
    for day in payload['days']:
        if day['id'] in ids or day['date'] in dates:raise ValueError('Duplicate day or date')
        ids.add(day['id']);dates.add(day['date'])
        if day['id'] not in groups:raise ValueError('Unassigned day')
        local_date=date.fromisoformat(day['date'])
        start=datetime.combine(local_date,datetime.min.time(),zone).astimezone(timezone.utc)
        end=datetime.combine(local_date+timedelta(days=1),datetime.min.time(),zone).astimezone(timezone.utc)
        expected=start
        if not day['samples']:raise ValueError('Empty day')
        for sample in day['samples']:
            stamp=datetime.fromisoformat(sample['timestamp'])
            if stamp.tzinfo is None:raise ValueError('Timezone-aware timestamps required')
            if stamp.utcoffset()!=stamp.astimezone(zone).utcoffset():raise ValueError('Timestamp offset does not match declared timezone')
            stamp=stamp.astimezone(timezone.utc)
            duration=float(sample['duration_seconds'])
            if not np.isfinite(duration) or duration<=0:raise ValueError('Positive finite duration required')
            sample['duration_seconds']=duration
            if stamp!=expected:raise ValueError('Profile gap, overlap, or out-of-order timestamp')
            expected=stamp+timedelta(seconds=duration)
            for key in ('load_kw','irradiance_kw_m2'):
                values=np.asarray(sample[key],dtype=float)
                if values.shape!=(12,) or not np.isfinite(values).all() or np.any(values<0):
                    raise ValueError(f'Invalid {key}')
                sample[key]=values.tolist()
        if expected!=end:raise ValueError('Every profile must cover one complete local day')
    if set(groups)!=ids:raise ValueError('Split references missing days')
    return payload


def replay_day(day,policy,maxiter=30,curve_shift=0.):
    external=policy.startswith('fixed_q_') or policy=='centralized'
    env=LV12Environment();env.reset('external' if external else policy,'line_to_line')
    if curve_shift:
        if policy!='combined' or not -.05<=curve_shift<=0:
            raise ValueError('Curve shift is a bounded combined-control experiment')
        for name in ('vv_curve','vw_curve'):
            env.engine.XYCurves.Name(name)
            env.engine.XYCurves.XArray([float(x)+curve_shift for x in env.engine.XYCurves.XArray()])
    probe=AvailabilityProbe(env.pv_specs)
    rows=[];previous=None
    start=datetime.fromisoformat(day['samples'][0]['timestamp'])
    for sample in day['samples']:
        load=np.asarray(sample['load_kw'])/np.array([float(s['kW']) for s in env.base_loads.values()])
        solar=sample['irradiance_kw_m2']
        hour=(datetime.fromisoformat(sample['timestamp'])-start).total_seconds()/3600
        env.engine.Solution.DblHour(hour)
        available=probe.measure(solar)
        r=env.solve(load,solar)
        reference=None
        if policy.startswith('fixed_q_'):
            q=float(policy.removeprefix('fixed_q_'))
            r=env.dispatch(fixed_q_actions(env,available,q))
        elif policy=='centralized':
            reference=centralized_search(env,available,[] if previous is None else [previous],maxiter=maxiter)
            previous=reference['actions'];r=reference['result']
        accounting_ok=valid_dispatch(r)
        excess=0.
        if accounting_ok:
            excess=max(max(0.,r['pv_power'][name]['p_kw']-a) for name,a in available.items())
            accounting_ok=excess<=.001
        row=dict(timestamp=sample['timestamp'],duration_seconds=sample['duration_seconds'],
                 available_ac_kw=available,accounting_valid=accounting_ok,
                 max_available_power_excess_kw=excess,result=r)
        if reference:row['reference_search']={k:v for k,v in reference.items() if k!='result'}
        rows.append(row)
    return dict(day_id=day['id'],date=day['date'],policy=policy,curve_shift=curve_shift,rows=rows,summary=summarize(rows))


def summarize(rows):
    totals=dict(attempted_hours=0.,valid_hours=0.,failed_hours=0.,violation_hours=0.,
                overload_hours=0.,constraint_violation_hours=0.,available_kwh=0.,observed_delivered_kwh=0.,observed_curtailed_kwh=0.,
                observed_losses_kwh=0.,unknown_available_kwh=0.)
    per_house={};worst=[]
    for row in rows:
        hours=row['duration_seconds']/3600;available=row['available_ac_kw'];r=row['result']
        totals['attempted_hours']+=hours;totals['available_kwh']+=sum(available.values())*hours
        if not row['accounting_valid']:
            totals['failed_hours']+=hours;totals['unknown_available_kwh']+=sum(available.values())*hours
            continue
        totals['valid_hours']+=hours;totals['observed_losses_kwh']+=r['losses_kw']*hours
        voltage_violation=r['worst_exceedance_pu']>1e-6
        overload=r.get('max_transformer_loading_pu',0)>1.+1e-6
        totals['violation_hours']+=hours*voltage_violation
        totals['overload_hours']+=hours*overload
        totals['constraint_violation_hours']+=hours*(voltage_violation or overload)
        worst.append(r['worst_exceedance_pu'])
        for name,a in available.items():
            delivered=max(0.,r['pv_power'][name]['p_kw']);curtailed=max(0.,a-delivered)*hours
            totals['observed_delivered_kwh']+=delivered*hours
            totals['observed_curtailed_kwh']+=curtailed
            per_house[name]=per_house.get(name,0.)+curtailed
    complete=totals['failed_hours']==0
    totals.update(complete=complete,
                  curtailed_kwh=totals['observed_curtailed_kwh'] if complete else None,
                  delivered_kwh=totals['observed_delivered_kwh'] if complete else None,
                  losses_kwh=totals['observed_losses_kwh'] if complete else None,
                  worst_exceedance_pu=max(worst) if worst else None,
                  failure_or_violation_fraction=(totals['failed_hours']+totals['constraint_violation_hours'])/totals['attempted_hours'],
                  curtailed_kwh_lower_bound=totals['observed_curtailed_kwh'],
                  curtailed_kwh_upper_bound=totals['observed_curtailed_kwh']+totals['unknown_available_kwh'],
                  observed_household_curtailed_kwh=per_house)
    return totals
