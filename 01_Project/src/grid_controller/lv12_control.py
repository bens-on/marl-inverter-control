"""Conventional fixed-Q and bounded constrained reference control."""
import numpy as np
from scipy.optimize import minimize


def fixed_q_actions(env, available, q_fraction):
    """Common fraction of kvar cap, with Q-priority active-power reduction."""
    if not np.isfinite(q_fraction) or abs(q_fraction)>1:
        raise ValueError('Fixed Q fraction must be in [-1,1]')
    actions=[]
    for name,spec in env.pv_specs.items():
        rating=float(spec['kVA']); cap=float(spec['kvarMax'] if q_fraction>=0 else spec['kvarMaxAbs'])
        q=q_fraction*cap
        ceiling=min(float(spec['Pmpp'])*env.solar[len(actions)],rating)
        p=min(available[name],np.sqrt(max(0.,rating**2-q**2)))
        room=min(cap,np.sqrt(max(0.,rating**2-p**2)))
        actions.append([p/ceiling if ceiling>1e-9 else 1., q/room if room>1e-9 else 0.])
    return np.clip(np.array(actions),[0,-1],[1,1])


def actions_from_result(env, result):
    actions=[]
    for i,(name,spec) in enumerate(env.pv_specs.items()):
        p,q=result['pv_power'][name]['p_kw'],result['pv_power'][name]['q_kvar']
        rating=float(spec['kVA']); ceiling=min(float(spec['Pmpp'])*env.solar[i],rating)
        cap=float(spec['kvarMax'] if q>=0 else spec['kvarMaxAbs'])
        room=min(cap,np.sqrt(max(0.,rating**2-p**2)))
        actions.append([p/ceiling if ceiling>1e-9 else 1.,q/room if room>1e-9 else 0.])
    return np.clip(np.array(actions),[0,-1],[1,1])


def valid_dispatch(result):
    return result['success'] and result.get('max_delivery_error_kw_kvar',0.)<=.02


def curtailed_kw(result, available):
    return sum(max(0.,a-max(0.,result['pv_power'][name]['p_kw'])) for name,a in available.items())


def centralized_search(env, available, starts=(), maxiter=60, uniform=False):
    """SLSQP plus included starts; best-found, no global optimality certificate.

    Voltage constraints use a 2e-6 pu interior margin. Failure to find feasibility
    does not prove infeasibility. Final choice is re-solved and checked.
    """
    n=len(env.pvs);cache={};evaluations=0
    def evaluate(x):
        nonlocal evaluations
        x=np.clip(np.asarray(x).reshape(1 if uniform else n,2),[0,-1],[1,1])
        dispatched=np.repeat(x,n,axis=0) if uniform else x
        key=tuple(np.round(x.ravel(),10))
        if key not in cache:
            r=env.dispatch(dispatched);evaluations+=1
            if valid_dispatch(r):
                v=np.array(list(r['household_voltage_pu'].values()))
                constraints=np.r_[v-(.95+2e-6),(1.05-2e-6)-v,1.-2e-6-r['max_transformer_loading_pu']]
                obj=curtailed_kw(r,available)/max(sum(available.values()),1.)
                violation=max(r['worst_exceedance_pu'],max(0.,r['max_transformer_loading_pu']-1.))
                score=(0.,obj) if violation<=1e-6 else (1.,violation,obj)
            else:
                constraints=np.full(2*n+1,-1.);obj=10.;score=(2.,10.)
            cache[key]=(obj,constraints,score,r,x.copy())
        return cache[key]
    starts=[np.asarray(a) for a in starts]+[fixed_q_actions(env,available,q) for q in (0.,-.5,-1.)]
    starts+=[np.array([[.7,-.7]]*n)]
    if uniform: starts=[a.mean(axis=0,keepdims=True) for a in starts]
    candidates=[evaluate(a.ravel()) for a in starts]
    # Three different starting points bound computation; all starts remain candidates.
    ranked=sorted(candidates,key=lambda z:z[2])[:3]
    runs=[]
    for value in ranked:
        answer=minimize(lambda x:evaluate(x)[0],value[4].ravel(),method='SLSQP',
                        bounds=[bound for _ in range(1 if uniform else n) for bound in ((0.,1.),(-1.,1.))],
                        constraints=[{'type':'ineq','fun':lambda x:evaluate(x)[1]}],
                        options={'maxiter':maxiter,'ftol':1e-8,'eps':1e-4})
        evaluate(answer.x)
        runs.append(dict(success=bool(answer.success),message=str(answer.message),iterations=int(answer.nit)))
    best=min(cache.values(),key=lambda z:z[2])
    selected=np.repeat(best[4],n,axis=0) if uniform else best[4]
    final=env.dispatch(selected)
    if not valid_dispatch(final):raise RuntimeError('Selected reference action failed replay')
    return dict(actions=selected.tolist(),uniform=uniform,result=final,evaluations=evaluations,optimizer_runs=runs,
                feasible=final['worst_exceedance_pu']<=1e-6 and final['max_transformer_loading_pu']<=1.+1e-6,curtailed_kw=curtailed_kw(final,available),
                claim='best found constrained reference; not global optimum or infeasibility certificate')
