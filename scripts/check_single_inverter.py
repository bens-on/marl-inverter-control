"""Hold P=400 kW and compare Q=-200, 0, +200 kvar at bus 18."""
from pathlib import Path
import sys
import csv
import json
import numpy as np
import opendssdirect as dss
ROOT = Path(__file__).resolve().parents[1]
sys.path.insert(0, str(ROOT/'src'))
from grid_controller.feeder import read_case, reference_flow


def run_comparison(output=None):
    folder = ROOT/'data/feeders/ieee33'
    buses, branches = read_case(folder/'source/case33bw.m')
    reports, voltage_rows = [], []
    for q in (-200., 0., 200.):
        # Reload for every case so only Q differs, not inherited solver/control state.
        dss.Text.Command(f'Redirect "{folder / "Master.dss"}"')
        dss.Text.Command(f'Redirect "{folder / "SinglePV.dss"}"')
        dss.Text.Command(f'Edit PVSystem.pv18 kvar={q}')
        dss.Solution.Solve()
        if not dss.Solution.Converged():
            raise RuntimeError(f'Power flow failed at Q={q}')
        if dss.PVsystems.Count() != 1:
            raise AssertionError('Expected exactly one inverter')
        dss.Circuit.SetActiveElement('PVSystem.pv18')
        power = np.asarray(dss.CktElement.Powers())
        # OpenDSS terminal power is positive INTO an element; negate for injection.
        p_actual, q_actual = -power[::2].sum(), -power[1::2].sum()
        np.testing.assert_allclose([p_actual, q_actual], [400, q], atol=.001, rtol=0)
        if np.hypot(p_actual, q_actual) > 500.001:
            raise AssertionError('Inverter apparent-power limit exceeded')
        net_buses = buses.copy()
        net_buses[17, 2] -= 400
        net_buses[17, 3] -= q
        reference, ref_loss = reference_flow(net_buses, branches)
        volts = []
        for bus in range(1, 34):
            dss.Circuit.SetActiveBus(f'bus{bus}')
            phases = np.asarray(dss.Bus.puVmagAngle()[::2])
            if len(phases) != 3 or not np.isfinite(phases).all():
                raise AssertionError('Invalid voltage results')
            np.testing.assert_allclose(phases, reference[bus-1], atol=1e-6, rtol=0)
            volts.append(float(phases.mean()))
            voltage_rows.append([q, bus, *phases, reference[bus-1]])
        losses = dss.Circuit.Losses()[0]/1000
        if abs(losses-ref_loss) > .01:
            raise AssertionError('Independent loss comparison failed')
        reports.append(dict(q_requested_kvar=q, p_delivered_kw=float(p_actual), q_delivered_kvar=float(q_actual), local_voltage_pu=volts[17], minimum_voltage_pu=min(volts), minimum_bus=int(np.argmin(volts)+1), maximum_voltage_pu=max(volts), losses_kw=losses, max_reference_error_pu=float(np.max(abs(np.array(volts)-reference))), converged=True))
    local = [r['local_voltage_pu'] for r in reports]
    if not local[0] < local[1] < local[2]:
        raise AssertionError('Expected bus 18 voltage to rise with Q injection')
    zero = reports[1]['local_voltage_pu']
    for r in reports:
        r['local_voltage_change_from_zero_q_pu'] = r['local_voltage_pu']-zero
    if output is not None:
        output = Path(output)
        output.mkdir(parents=True, exist_ok=True)
        (output/'summary.json').write_text(json.dumps({'engine': dss.Basic.Version(), 'inverter_bus':18, 'rating_kva':500, 'cases':reports}, indent=2)+'\n')
        with (output/'voltages.csv').open('w') as f:
            writer = csv.writer(f)
            writer.writerow(['q_requested_kvar','bus','phase1_pu','phase2_pu','phase3_pu','reference_pu'])
            writer.writerows(voltage_rows)
    return reports


if __name__ == '__main__':
    output = ROOT/'results/single_inverter'
    for r in run_comparison(output):
        print(f"Q={r['q_delivered_kvar']:+.3f} kvar; P={r['p_delivered_kw']:.3f} kW; bus18={r['local_voltage_pu']:.6f} pu; feeder min={r['minimum_voltage_pu']:.6f} at bus {r['minimum_bus']}; losses={r['losses_kw']:.3f} kW")
    print(f'PASS: fixed delivered P, Q signs, capability, voltage response, independent reference. Results: {output}')
