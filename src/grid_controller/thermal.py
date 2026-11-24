"""Study-only branch current limit.

case33bw publishes no ampacities. Every in-service line uses one rating:
1.5 times the largest per-phase current in the no-PV base case. Loading above
1 pu exceeds that assumption. It is not a utility rating or a fault current.
"""
from pathlib import Path
import numpy as np
import opendssdirect as dss

ROOT = Path(__file__).resolve().parents[2]

MARGIN = 1.5
_ratings = None


def _phase_amp(name, engine=dss):
    engine.Circuit.SetActiveElement(f'Line.{name}')
    if not engine.CktElement.Enabled():
        return 0.0
    count = engine.CktElement.NumConductors()
    current = np.array(engine.CktElement.Currents(), dtype=float)
    pairs = current[: 2 * count].reshape(-1, 2)
    return float(np.hypot(pairs[:, 0], pairs[:, 1]).max())


def study_ratings():
    """Return line name to provisional ampere rating. Cached after one base solve."""
    global _ratings
    if _ratings is None:
        engine = dss.NewContext()
        engine.Basic.AllowChangeDir(False)
        engine.Text.Command(f'Redirect "{ROOT / "data/feeders/ieee33/Master.dss"}"')
        engine.Solution.Solve()
        if not engine.Solution.Converged():
            raise RuntimeError('Base rating solve failed')
        currents = {}
        index = engine.Lines.First()
        while index:
            name = engine.Lines.Name()
            base = _phase_amp(name, engine)
            if base >= 1.0:
                currents[name] = base
            index = engine.Lines.Next()
        rating = MARGIN * max(currents.values())
        ratings = {name: rating for name in currents}
        if len(ratings) != 32:
            raise RuntimeError(f'Expected 32 rated lines, found {len(ratings)}')
        _ratings = ratings
    return _ratings


def branch_loading():
    """Per-phase current divided by the provisional rating, for rated lines only."""
    ratings = study_ratings()
    loading = []
    index = dss.Lines.First()
    while index:
        name = dss.Lines.Name()
        if name in ratings:
            loading.append(_phase_amp(name) / ratings[name])
        index = dss.Lines.Next()
    values = np.array(loading, dtype=float)
    if values.shape != (32,) or not np.isfinite(values).all() or np.any(values < 0):
        raise RuntimeError('Invalid branch loading')
    return values
