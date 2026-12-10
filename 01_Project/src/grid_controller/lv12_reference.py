"""Independent numerical solve using OpenDSS-exported passive network data.

This checks a fixed delivered-P/Q operating point with a separate current-
injection algorithm. It is NOT a second engine or independent model conversion.
"""
import numpy as np
from scipy.linalg import lu_factor, lu_solve
from grid_controller.lv12 import LV12Environment


def complex_array(values):
    values = np.asarray(values, dtype=float)
    return values[::2] + 1j*values[1::2]


class PassiveReference:
    def __init__(self, source=None):
        self.env = LV12Environment(**({'source':source} if source else {}))
        self.env.reset('external','line_to_line')
        e = self.env.engine
        for name in self.env.pvs: e.Text.Command('disable PVSystem.'+name)
        for name in self.env.loads: e.Text.Command('disable Load.'+name)
        e.Solution.Solve()
        if not e.Solution.Converged(): raise RuntimeError('Passive network failed')
        self.order = [name.lower() for name in e.Circuit.YNodeOrder()]
        self.y = complex_array(e.Circuit.SystemY()).reshape(len(self.order),len(self.order))
        self.source_current = complex_array(e.Circuit.YCurrents())
        self.no_load_voltage = complex_array(e.Circuit.YNodeVArray())
        self.factor = lu_factor(self.y)
        self.pairs = {}
        for name, spec in self.env.pv_specs.items():
            bus,a,b=spec['Bus1'].split('.')
            self.pairs[name]=(self.order.index(bus+'.'+a),self.order.index(bus+'.'+b),float(spec['kV'])*1000)
        self.loads=[]
        for name,spec in self.env.base_loads.items():
            if spec['Model']!='1': raise ValueError('Reference supports supplied Model=1 loads only')
            bus,a,b=spec['Bus1'].split('.')
            self.loads.append((self.order.index(bus+'.'+a),self.order.index(bus+'.'+b),spec))

    def solve(self, pv_power, load_multipliers):
        multipliers=np.broadcast_to(np.asarray(load_multipliers,dtype=float),(len(self.loads),))
        v=self.no_load_voltage.copy()
        def injections(voltage):
            current=self.source_current.copy()
            for name,(i,j,_) in self.pairs.items():
                s=1000*complex(pv_power[name]['p_kw'],pv_power[name]['q_kvar'])
                amp=np.conj(s/(voltage[i]-voltage[j]));current[i]+=amp;current[j]-=amp
            for (i,j,spec),mult in zip(self.loads,multipliers):
                pu=abs(voltage[i]-voltage[j])/(float(spec['kV'])*1000)
                if pu<float(spec['VLowpu']): raise RuntimeError('Reference outside validated low-voltage range')
                lo,hi=float(spec['VMinpu']),float(spec['VMaxpu'])
                scale=(pu/lo)**2 if pu<lo else (pu/hi)**2 if pu>hi else 1.
                s=1000*mult*scale*complex(float(spec['kW']),float(spec['kvar']))
                amp=np.conj(s/(voltage[i]-voltage[j]));current[i]-=amp;current[j]+=amp
            return current
        for iteration in range(1000):
            new=lu_solve(self.factor,injections(v))
            # Test meaningful L-L changes; floating common-mode is ill-conditioned.
            error=max(abs((new[i]-new[j])-(v[i]-v[j]))/base for i,j,base in self.pairs.values())
            v=.5*(v+new)
            if error<1e-10: break
        else: raise RuntimeError('Independent reference did not converge')
        residual=float(max(abs(self.y@v-injections(v))))
        if not np.isfinite(v).all() or residual>1e-4: raise RuntimeError('Reference residual too large')
        return dict(household_voltage_pu={name:float(abs(v[i]-v[j])/base) for name,(i,j,base) in self.pairs.items()},
                    iterations=iteration+1,current_balance_residual_a=residual,
                    method='independent current injection; shared OpenDSS passive Y/source data; fixed delivered PV P/Q')

    def verify(self, result, load_multipliers):
        if not result['success']: raise ValueError('Cannot verify a failed power flow')
        ref=self.solve(result['pv_power'],load_multipliers)
        ref['max_voltage_error_pu']=max(abs(v-result['household_voltage_pu'][name]) for name,v in ref['household_voltage_pu'].items())
        return ref
