"""Isolated adapter for Rachana's 240-V line-to-line household feeder.

Original controls and an explicit line-to-line monitoring variant are separate
experiments. This module does not infer ampacities or claim IEEE compliance.
"""
from pathlib import Path
import hashlib
import numpy as np
import opendssdirect as dss

ROOT = Path(__file__).resolve().parents[2]
SOURCE = ROOT / 'data/feeders/lv12/source/12housenew.dss'
CONTROLS = {'volt_var': 'vv_control', 'volt_watt': 'vw_control',
            'combined': 'vv_vw_control'}


class LV12Environment:
    def __init__(self, source=SOURCE, *, tolerance=1e-8, control_tolerance=1e-5,
                 max_iterations=500, max_control_iterations=300, algorithm="normal"):
        if tolerance <= 0 or control_tolerance <= 0 or algorithm not in ("normal", "newton"):
            raise ValueError("Invalid solver configuration")
        self.solver_settings = dict(tolerance=tolerance, control_tolerance=control_tolerance,
                                    max_iterations=max_iterations, max_control_iterations=max_control_iterations,
                                    algorithm=algorithm)
        self.source = Path(source).resolve()
        if not self.source.is_file():
            raise FileNotFoundError(f'Missing supplied feeder: {self.source}')
        self.engine = dss.NewContext()
        self.engine.Basic.AllowChangeDir(False)
        self.engine.Basic.AllowForms(False)
        self.engine.Basic.AllowEditor(False)
        self.engine.Basic.AllowDOScmd(False)
        self.policy = None

    def properties(self, element):
        if self.engine.Circuit.SetActiveElement(element) < 0:
            raise ValueError(f'Unknown element {element}')
        return {name: self.engine.Properties.Value(name)
                for name in self.engine.Element.AllPropertyNames()}

    def reset(self, policy='unity', monitoring='supplied'):
        if policy not in ('unity', 'external', *CONTROLS):
            raise ValueError('Unknown control policy')
        if monitoring not in ('supplied', 'line_to_line'):
            raise ValueError('Unknown monitoring variant')
        self.engine.Text.Command(f'Redirect [{self.source}]')
        self.policy, self.monitoring = policy, monitoring
        if hasattr(self, 'solar'):
            del self.solar
        self.pvs = list(self.engine.PVsystems.AllNames())
        if not self.pvs or self.pvs == ['NONE']:
            raise ValueError('Model has no PV inverters')
        self.loads = list(self.engine.Loads.AllNames())
        self.pv_specs = {name: self.properties('PVSystem.' + name) for name in self.pvs}
        # Fail explicitly if a different connection model is supplied.
        for spec in self.pv_specs.values():
            if int(spec['Phases']) != 1 or len(spec['Bus1'].split('.')) != 3:
                raise ValueError('This adapter requires single-phase two-node PV connections')
        self.base_loads = {name: self.properties('Load.' + name) for name in self.loads}
        self.native_controls = {name: self.properties('InvControl.' + name)
                                for name in CONTROLS.values()}
        for name in CONTROLS.values():
            self.engine.Text.Command(f'Edit InvControl.{name} enabled=no')
        if monitoring == 'line_to_line':
            # Original calls CalcVoltageBases before creating downstream buses.
            self.engine.Text.Command('CalcVoltageBases')
        if policy in CONTROLS:
            if monitoring == 'supplied':
                self.engine.Text.Command(f'Edit InvControl.{CONTROLS[policy]} enabled=yes')
            else:
                original = self.native_controls[CONTROLS[policy]]
                for index, name in enumerate(self.pvs):
                    spec = self.pv_specs[name]
                    setting = 'CombiMode=VV_VW' if policy == 'combined' else (
                        'Mode=VOLTVAR' if policy == 'volt_var' else 'Mode=VOLTWATT')
                    # One controller/DER: each house measures its own L-L voltage.
                    cmd = (f'New InvControl.ll_{index} DERList=[PVSystem.{name}] '
                           f'{setting} MonBus=[{spec["Bus1"]}] '
                           f'MonBusesVBase=[{float(spec["kV"])*1000}] ')
                    fields = ['Voltage_CurveX_Ref', 'RefReactivePower',
                              'VoltageChangeTolerance', 'VarChangeTolerance',
                              'ActivePChangeTolerance', 'DeltaQ_Factor', 'DeltaP_Factor']
                    if policy in ('volt_var', 'combined'):
                        fields += ['VVC_Curve1']
                    if policy in ('volt_watt', 'combined'):
                        fields += ['VoltWatt_Curve', 'VoltWattYAxis']
                    cmd += ' '.join(f'{key}={original[key]}' for key in fields)
                    self.engine.Text.Command(cmd)
        settings = self.solver_settings
        self.engine.Text.Command(f'set tolerance={settings["tolerance"]} maxiterations={settings["max_iterations"]} '
                                 f'maxcontroliter={settings["max_control_iterations"]} algorithm={settings["algorithm"]}')
        active = ([CONTROLS[policy]] if monitoring == 'supplied' else
                  [f'll_{i}' for i in range(len(self.pvs))]) if policy in CONTROLS else []
        for name in active:
            t = settings['control_tolerance']
            self.engine.Text.Command(f'edit InvControl.{name} VoltageChangeTolerance={t} '
                                    f'VarChangeTolerance={t} ActivePChangeTolerance={t}')
        self.engine.Solution.Solve()
        return self.measure()

    def solve(self, load=1., solar=1.):
        """Set supplied base-load multipliers and per-PV irradiance, then settle.

        Scalars or arrays follow loads/pvs order. Solar is irradiance kW/m²,
        not a guaranteed available AC kW fraction. No profile is fabricated.
        """
        if self.policy is None:
            raise RuntimeError('Call reset first')
        load = np.broadcast_to(np.asarray(load, dtype=float), (len(self.loads),))
        solar = np.broadcast_to(np.asarray(solar, dtype=float), (len(self.pvs),))
        if not np.isfinite(load).all() or not np.isfinite(solar).all() or min(load) < 0 or min(solar) < 0:
            raise ValueError('Load and irradiance must be finite and nonnegative')
        self.solar = solar.copy()
        self.load_multipliers = load.copy()
        self.engine.Solution.LoadMult(1.)
        for name, scale in zip(self.loads, load):
            spec = self.base_loads[name]
            self.engine.Text.Command(f'Edit Load.{name} kW={float(spec["kW"])*scale} kvar={float(spec["kvar"])*scale}')
        for name, irradiance in zip(self.pvs, solar):
            self.engine.Text.Command(f'Edit PVSystem.{name} irradiance={irradiance}')
        self.engine.Solution.Solve()
        return self.measure()

    def dispatch(self, actions):
        """Dispatch normalized P/Q after solve(load, solar), external mode only.

        Supplied model assumes fixed temperature and no efficiency curve. Requests
        use DC availability as its nominal AC ceiling; delivered powers are
        always measured and discrepancies retained for validation.
        """
        if self.policy != 'external' or not hasattr(self, 'solar'):
            raise RuntimeError('Reset external mode and set load/solar before dispatch')
        actions = np.asarray(actions, dtype=float)
        if actions.shape != (len(self.pvs), 2) or not np.isfinite(actions).all():
            raise ValueError('Expected finite (number of PVs, 2) actions')
        if np.any((actions[:,0] < 0) | (actions[:,0] > 1)) or np.any(abs(actions[:,1]) > 1):
            raise ValueError('P fractions must be in [0,1], Q fractions in [-1,1]')
        requests = {}
        for name, irradiance, (p_fraction, q_fraction) in zip(self.pvs, self.solar, actions):
            spec = self.pv_specs[name]
            rating, pmpp = float(spec['kVA']), float(spec['Pmpp'])
            p = p_fraction * min(pmpp*irradiance, rating)
            cap = float(spec['kvarMax'] if q_fraction >= 0 else spec['kvarMaxAbs'])
            q = q_fraction * min(cap, np.sqrt(max(0., rating**2-p**2)))
            requests[name] = dict(p_kw=float(p), q_kvar=float(q))
            self.engine.Text.Command(f'Edit PVSystem.{name} %Pmpp={100*p/pmpp} kvar={q}')
        self.engine.Solution.Solve()
        result = self.measure()
        result['requested_power'] = requests
        if result['success']:
            result['max_delivery_error_kw_kvar'] = max(
                abs(result['pv_power'][name][key]-requests[name][key])
                for name in self.pvs for key in ('p_kw','q_kvar'))
        return result

    def measure(self):
        e = self.engine
        success = bool(e.Solution.Converged() and e.Solution.ControlActionsDone())
        result = dict(policy=self.policy, monitoring=self.monitoring,
                      solver_settings=self.solver_settings.copy(),
                      power_flow_iterations=e.Solution.Iterations(),
                      power_flow_converged=bool(e.Solution.Converged()),
                      controls_converged=bool(e.Solution.ControlActionsDone()),
                      success=success, control_iterations=e.Solution.ControlIterations())
        if not success:
            # No stale electrical metrics reported as valid after a failed solve.
            return result
        voltages, powers = {}, {}
        for name, spec in self.pv_specs.items():
            bus, first, second = spec['Bus1'].split('.')
            e.Circuit.SetActiveBus(bus)
            z = np.array(e.Bus.Voltages()).reshape(-1, 2)
            phasors = dict(zip(e.Bus.Nodes(), z[:, 0] + 1j*z[:, 1]))
            voltages[name] = float(abs(phasors[int(first)]-phasors[int(second)]) / (1000*float(spec['kV'])))
            e.Circuit.SetActiveElement('PVSystem.'+name)
            terminal = np.array(e.CktElement.Powers()).reshape(-1, 2)[:e.CktElement.NumConductors()]
            p, q = -terminal.sum(axis=0)
            powers[name] = {'p_kw': float(p), 'q_kvar': float(q)}
        currents = {}
        for name in e.Lines.AllNames():
            e.Circuit.SetActiveElement('Line.'+name)
            if e.CktElement.Enabled():
                currents[name] = float(max(e.CktElement.CurrentsMagAng()[::2]))
        transformer_loading = {}
        for name in e.Transformers.AllNames():
            e.Transformers.Name(name)
            e.Circuit.SetActiveElement('Transformer.'+name)
            count=e.CktElement.NumConductors()
            terminal_powers=np.array(e.CktElement.Powers()).reshape(-1,count,2).sum(axis=1)
            winding=[]
            for index,power in enumerate(terminal_powers,1):
                e.Transformers.Wdg(index)
                winding.append(float(np.hypot(*power)/e.Transformers.kVA()))
            transformer_loading[name]=max(winding)
        v = np.array(list(voltages.values()))
        if not np.isfinite(v).all() or np.any(v <= 0):
            raise RuntimeError('Invalid household voltage measurement')
        result.update(household_voltage_pu=voltages, pv_power=powers,
                      min_voltage_pu=float(v.min()), max_voltage_pu=float(v.max()),
                      worst_exceedance_pu=float(np.maximum(np.maximum(.95-v, v-1.05), 0).max()),
                      above_reference_1_058_pu=bool(np.any(v > 1.058+1e-6)),
                      losses_kw=float(e.Circuit.Losses()[0]/1000),
                      line_current_a=currents,
                      transformer_loading_pu=transformer_loading,
                      max_transformer_loading_pu=max(transformer_loading.values(),default=0.),
                      total_p_kw=sum(x['p_kw'] for x in powers.values()),
                      total_q_kvar=sum(x['q_kvar'] for x in powers.values()))
        return result

    def inventory(self):
        if self.policy is None:
            raise RuntimeError('Call reset first')
        return dict(source=str(self.source), source_sha256=hashlib.sha256(self.source.read_bytes()).hexdigest(),
                    engine_version=self.engine.Basic.Version(), pvs=self.pv_specs,
                    loads=self.base_loads, supplied_controls=self.native_controls,
                    voltage_measurement='abs(V(node1)-V(node2)) / PV rated line-to-line volts',
                    line_ampacities='not established; current only',
                    profiles='not included in supplied DSS',
                    transformers={name: self.properties('Transformer.'+name)
                                  for name in self.engine.Transformers.AllNames()},
                    lines={name:self.properties('Line.'+name)
                           for name in self.engine.Lines.AllNames()},
                    curve_definitions={name:self._curve(name) for name in ('vv_curve','vw_curve')})

    def _curve(self, name):
        self.engine.XYCurves.Name(name)
        return dict(x=list(self.engine.XYCurves.XArray()), y=list(self.engine.XYCurves.YArray()))
