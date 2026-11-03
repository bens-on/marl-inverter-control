"""Check the real OpenDSS base case, reduced load, and restoration."""
from pathlib import Path
import sys
import json
import csv
import numpy as np
import opendssdirect as dss
ROOT = Path(__file__).resolve().parents[1]
sys.path.insert(0, str(ROOT/'src'))
from grid_controller.feeder import read_case, reference_flow


def check():
    folder = ROOT/'data/feeders/ieee33'
    buses, branches = read_case(folder/'source/case33bw.m')
    dss.Text.Command(f'Redirect "{folder / "Master.dss"}"')
    rows, reports = [], []
    profiles = []
    for label, multiplier in [('base', 1.0), ('reduced_load', .9), ('restored', 1.0)]:
        dss.Solution.LoadMult(multiplier)
        dss.Solution.Solve()
        if not dss.Solution.Converged():
            raise RuntimeError(f'{label}: OpenDSS did not converge')
        if dss.Circuit.NumBuses() != 33:
            raise AssertionError('Expected 33 buses')
        active = 0
        for name in dss.Lines.AllNames():
            dss.Circuit.SetActiveElement('Line.'+name)
            active += bool(dss.CktElement.Enabled())
        if active != 32:
            raise AssertionError('Expected 32 enabled branches')
        reference, ref_loss = reference_flow(buses, branches, multiplier)
        volts = []
        for bus in range(1, 34):
            dss.Circuit.SetActiveBus(f'bus{bus}')
            phase_v = np.array(dss.Bus.puVmagAngle()[::2])
            if len(phase_v) != 3 or not np.isfinite(phase_v).all():
                raise AssertionError('Invalid phase voltages')
            if np.ptp(phase_v) > 1e-6:
                raise AssertionError('Unexpected phase imbalance')
            volts.append(float(phase_v.mean()))
            rows.append([label, bus, *phase_v, reference[bus-1]])
        volts = np.array(volts)
        loss = dss.Circuit.Losses()[0]/1000
        error = float(np.max(abs(volts-reference)))
        if error > 1e-6 or abs(loss-ref_loss) > .01:
            raise AssertionError(f'Reference mismatch: voltage={error}, losses={loss-ref_loss}')
        profiles.append(volts)
        report = dict(case=label, load_multiplier=multiplier, converged=True, buses=33, active_branches=active, min_voltage_pu=float(volts.min()), min_bus=int(volts.argmin()+1), max_voltage_pu=float(volts.max()), losses_kw=loss, reference_losses_kw=ref_loss, max_voltage_error_pu=error)
        reports.append(report)
        print(f'{label}: min={volts.min():.6f} pu at bus {volts.argmin()+1}; losses={loss:.4f} kW; reference error={error:.2e} pu')
    if not (profiles[1].min() > profiles[0].min() and reports[1]['losses_kw'] < reports[0]['losses_kw']):
        raise AssertionError('Reduced-load response failed')
    np.testing.assert_allclose(profiles[0], profiles[2], atol=1e-8, rtol=0)
    output = ROOT/'results/feeder_check'
    output.mkdir(parents=True, exist_ok=True)
    with (output/'voltages.csv').open('w') as f:
        writer = csv.writer(f)
        writer.writerow(['case', 'bus', 'phase1_pu', 'phase2_pu', 'phase3_pu', 'reference_pu'])
        writer.writerows(rows)
    (output/'summary.json').write_text(json.dumps({'engine': dss.Basic.Version(), 'cases': reports}, indent=2)+'\n')
    print(f'PASS: reference comparison, load reduction, and restoration. Results: {output}')

if __name__ == '__main__':
    check()
