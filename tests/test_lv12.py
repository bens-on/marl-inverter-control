import unittest
from unittest.mock import patch
import numpy as np
import opendssdirect as dss
from grid_controller.lv12 import LV12Environment
from grid_controller.marl import Environment
from grid_controller import thermal


class LV12Tests(unittest.TestCase):
    def test_isolation_and_line_to_line_measurement(self):
        legacy=Environment(); legacy.reset(1.35,.5)
        before=dss.Circuit.AllBusVolts()
        env=LV12Environment(); r=env.reset()
        self.assertTrue(r['success'])
        self.assertEqual(len(env.pvs),12)
        np.testing.assert_allclose(dss.Circuit.AllBusVolts(),before)
        self.assertEqual(dss.PVsystems.Count(),3)
        self.assertEqual(dss.Solution.LoadMult(),1.35)
        env.engine.Circuit.SetActiveBus('h12')
        z=env.engine.Bus.Voltages()
        expected=abs(complex(z[0]-z[2],z[1]-z[3]))/240
        self.assertAlmostEqual(r['household_voltage_pu']['pv_h12'],expected)

    def test_controls_reduce_light_load_overvoltage(self):
        env=LV12Environment(); env.reset('unity','line_to_line'); unity=env.solve(.2,1)
        env.reset('combined','line_to_line'); combined=env.solve(.2,1)
        self.assertTrue(combined['success'])
        self.assertLess(combined['max_voltage_pu'],unity['max_voltage_pu']-.01)
        self.assertLess(combined['total_q_kvar'],0)
        self.assertLess(combined['total_p_kw'],unity['total_p_kw'])
        env.reset('external','line_to_line')
        for name in ('vv_control','vw_control','vv_vw_control'):
            self.assertEqual(env.properties('InvControl.'+name)['Enabled'].lower(),'no')
        again=env.solve(.2,1)
        np.testing.assert_allclose(list(again['household_voltage_pu'].values()),
                                   list(unity['household_voltage_pu'].values()),atol=1e-7)

    def test_bad_inputs_and_repeatability(self):
        env=LV12Environment(); env.reset()
        with self.assertRaises(ValueError): env.solve(-1,1)
        with self.assertRaises(ValueError): env.solve(1,float('nan'))
        with self.assertRaises(ValueError): env.reset('bogus')
        env.reset(); a=env.solve(.2,1)
        env.reset(); b=env.solve(.2,1)
        self.assertAlmostEqual(a['losses_kw'],b['losses_kw'],places=8)
        self.assertEqual(a['household_voltage_pu'],b['household_voltage_pu'])

    def test_cold_thermal_cache_does_not_replace_active_circuit(self):
        env=Environment(); env.reset(1.35,.5)
        with patch.object(thermal,'_ratings',None):
            _,a=env.step(np.array([[1,0]]*3))
            self.assertEqual(dss.PVsystems.Count(),3)
            self.assertEqual(dss.Solution.LoadMult(),1.35)
            env.reset(1.35,.5); _,b=env.step(np.array([[1,0]]*3))
            self.assertAlmostEqual(a['losses_kw'],b['losses_kw'],places=7)
            np.testing.assert_allclose(a['branch_loading_pu'],b['branch_loading_pu'])

    def test_external_dispatch_respects_caps_and_control_ownership(self):
        env=LV12Environment(); env.reset('external','line_to_line'); env.solve(.5,.5)
        actions=np.array([[.8,(-1)**i*.5] for i in range(12)])
        result=env.dispatch(actions)
        self.assertTrue(result['success'])
        self.assertLess(result['max_delivery_error_kw_kvar'],.02)
        for power in result['pv_power'].values():
            self.assertLessEqual(abs(power['q_kvar']),3.7+.02)
            self.assertLessEqual(np.hypot(power['p_kw'],power['q_kvar']),8.4+.02)
        env.reset('combined','line_to_line')
        with self.assertRaises(RuntimeError): env.dispatch(actions)
        env.reset('external','line_to_line')
        with self.assertRaises(RuntimeError): env.dispatch(actions)
