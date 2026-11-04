"""Conversion of the literal MATPOWER case33bw tables; not a generic .m parser."""
import hashlib
import json
import re
from pathlib import Path
import numpy as np


def read_case(path):
    text = Path(path).read_text()
    if 'specified in kW & kVAr here' not in text or 'specified in ohms here' not in text:
        raise ValueError('Expected original case33bw literal tables in kW/kvar/ohms')
    def table(name):
        match = re.search(r'mpc\.' + name + r'\s*=\s*\[(.*?)\];', text, re.S)
        if not match:
            raise ValueError(f'Missing {name} table')
        clean = re.sub(r'%[^\n]*', '', match[1])
        return np.array([[float(x) for x in row.split()] for row in clean.split(';') if row.strip()])
    buses, branches = table('bus'), table('branch')
    if buses.shape != (33, 13) or branches.shape != (37, 13):
        raise ValueError('Expected 33 buses and 37 branches')
    if not np.isfinite(buses).all() or not np.isfinite(branches).all():
        raise ValueError('Nonfinite case data')
    if not np.array_equal(buses[:, 0], np.arange(1, 34)):
        raise ValueError('Expected ordered bus labels 1..33')
    if not (np.all(buses[:, 9] == 12.66) and np.all(buses[:, 4:6] == 0)):
        raise ValueError('Unsupported voltage or bus shunt')
    if not (np.all(branches[:, 4:10] == 0) and np.all(np.isin(branches[:, 10], [0, 1]))):
        raise ValueError('Unsupported shunts, ratings, transformers, or branch status')
    # Also validates connected radial topology.
    tree(branches)
    return buses, branches


def tree(branches):
    active = branches[branches[:, 10] == 1]
    if len(active) != 32:
        raise ValueError('Expected 32 active branches')
    children = {i: [] for i in range(1, 34)}
    for row in active:
        a, b = map(int, row[:2])
        if a not in children or b not in children or row[2] <= 0 or row[3] < 0:
            raise ValueError('Invalid branch')
        children[a].append((b, complex(row[2], row[3])))
    order, seen = [], {1}
    queue = [1]
    for a in queue:
        for b, z in children[a]:
            if b in seen:
                raise ValueError('Cycle or duplicate parent')
            seen.add(b)
            queue.append(b)
            order.append((a, b, z))
    if len(seen) != 33:
        raise ValueError('Disconnected or incorrectly directed feeder')
    return order


def convert(source, destination):
    source, destination = Path(source), Path(destination)
    buses, branches = read_case(source)
    destination.mkdir(parents=True, exist_ok=True)
    header = '! Generated from MATPOWER case33bw; see source/LICENSE and provenance.json\n'
    lines = []
    for i, row in enumerate(branches, 1):
        a, b = map(int, row[:2])
        r, x = row[2:4]
        lines.append(f'New Line.l{i} Bus1=bus{a}.1.2.3 Bus2=bus{b}.1.2.3 Phases=3 Length=1 Units=km R1={r} X1={x} R0={r} X0={x} C1=0 C0=0 Enabled={"yes" if row[10] else "no"}')
    loads = [f'New Load.load{int(b[0])} Bus1=bus{int(b[0])}.1.2.3 Phases=3 Conn=wye kV=12.66 kW={b[2]} kvar={b[3]} Model=1 Vminpu=0.5 Vmaxpu=1.5' for b in buses if b[2] or b[3]]
    (destination/'Lines.dss').write_text(header+'\n'.join(lines)+'\n')
    (destination/'Loads.dss').write_text(header+'\n'.join(loads)+'\n')
    (destination/'Master.dss').write_text(header+'''Clear
Set DefaultBaseFrequency=60
New Circuit.ieee33 Bus1=bus1 BasekV=12.66 pu=1 Phases=3 Frequency=60
! Near-ideal source, not a measured fault equivalent.
Edit Vsource.source R1=0.000001 X1=0.000001 R0=0.000001 X0=0.000001
Redirect Lines.dss
Redirect Loads.dss
Set VoltageBases=[12.66]
CalcVoltageBases
Set Mode=Snapshot ControlMode=Off LoadMult=1 Tolerance=0.00000001 MaxIterations=100
Solve
''')
    provenance = {'source_url': 'https://raw.githubusercontent.com/MATPOWER/matpower/master/data/case33bw.m', 'retrieved_date': '2026-11-03', 'sha256': hashlib.sha256(source.read_bytes()).hexdigest(), 'input_units': 'literal tables: kW, kvar, ohms', 'assumptions': ['Balanced three-phase equivalent, 60 Hz', 'R0=R1 and X0=X1 are placeholders, not fault data', 'Unit-length lines preserve total impedance; lengths are not physical', 'Five normally open ties represented as disabled lines', 'Constant PQ valid between 0.5 and 1.5 pu', 'Source sequence impedance 1e-6+j1e-6 ohms approximates ideal slack', 'No documented ampacities; do not use engine default ratings for overload claims']}
    (destination/'provenance.json').write_text(json.dumps(provenance, indent=2)+'\n')
    return destination/'Master.dss'


def reference_flow(buses, branches, multiplier=1.0, slack_pu=1.0):
    """Independent balanced sweep with an ideal specified slack voltage."""
    if not np.isfinite(slack_pu) or slack_pu <= 0:
        raise ValueError("Slack voltage must be positive and finite")
    if not np.isfinite(multiplier) or multiplier < 0:
        raise ValueError('Load multiplier must be finite and nonnegative')
    order = tree(branches)
    base_v = 12660 / np.sqrt(3)
    s = (buses[:, 2]+1j*buses[:, 3])*1000/3*multiplier
    v = np.full(33, complex(base_v*slack_pu))
    for _ in range(1000):
        currents = np.conj(s/v)
        branch_i = {}
        for a, b, z in reversed(order):
            branch_i[b] = currents[b-1]
            currents[a-1] += currents[b-1]
        new = v.copy()
        new[0] = base_v*slack_pu
        for a, b, z in order:
            new[b-1] = new[a-1]-z*branch_i[b]
        if np.max(abs(new-v)) < 1e-8:
            v = new
            break
        v = new
    else:
        raise RuntimeError('Reference sweep did not converge')
    losses = sum(3*z.real*abs(branch_i[b])**2 for a, b, z in order)/1000
    return abs(v)/base_v, losses
