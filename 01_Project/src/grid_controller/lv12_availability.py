"""Nominal-voltage, unity-PF AC availability probe for supplied PV parameters."""
import numpy as np
import opendssdirect as dss


class AvailabilityProbe:
    def __init__(self, specs):
        self.specs=specs
        self.engine=dss.NewContext();e=self.engine
        e.Basic.AllowChangeDir(False);e.Basic.AllowForms(False)
        e.Text.Command('new circuit.availability phases=1 bus1=grid.1 basekv=.24 pu=1 r1=1e-6 x1=1e-6 r0=1e-6 x0=1e-6')
        for name,spec in specs.items():
            if spec['EffCurve'] or spec['P-TCurve'] or float(spec['kV'])!=.24:
                raise ValueError('Availability probe requires supplied 240 V, no efficiency/temperature curve configuration')
            fields=['kVA','Pmpp','Temperature','%CutIn','%CutOut','%IdlingkW']
            properties=' '.join(f'{key}={spec[key]}' for key in fields if key in spec)
            e.Text.Command(f'new pvsystem.{name} phases=1 bus1=grid.1.0 conn=wye kv=.24 {properties} pf=1 irradiance=0')
        e.Text.Command('set mode=snapshot controlmode=off tolerance=1e-10 maxiterations=100')

    def measure(self, irradiance):
        solar=np.broadcast_to(np.asarray(irradiance,dtype=float),(len(self.specs),))
        if not np.isfinite(solar).all() or np.any(solar<0):raise ValueError('Invalid irradiance')
        for name,value in zip(self.specs,solar):self.engine.Text.Command(f'edit pvsystem.{name} irradiance={value} %Pmpp=100 pf=1')
        self.engine.Solution.Solve()
        if not self.engine.Solution.Converged():raise RuntimeError('Availability probe failed')
        result={}
        for name in self.specs:
            self.engine.Circuit.SetActiveElement('PVSystem.'+name)
            power=np.array(self.engine.CktElement.Powers()).reshape(-1,2).sum(axis=0)
            result[name]=max(0.,float(-power[0]))
        return result
