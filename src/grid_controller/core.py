"""Simulator-independent contracts. Positive P and Q mean injection into the feeder."""
from dataclasses import dataclass
from math import isfinite, sqrt
from typing import Mapping, Protocol


def finite(*values: float) -> None:
    if not all(isfinite(x) for x in values):
        raise ValueError("Values must be finite")


@dataclass(frozen=True)
class Setpoint:
    p_kw: float
    q_kvar: float


def project_action(p_fraction: float, q_fraction: float, available_kw: float,
                   rating_kva: float) -> Setpoint:
    """Clip normalized requests, then enforce P²+Q² <= S² with P priority.

    p_fraction in [0,1] selects available active power. q_fraction in [-1,1]
    selects a fraction of remaining reactive capability after choosing P.
    """
    finite(p_fraction, q_fraction, available_kw, rating_kva)
    if available_kw < 0 or rating_kva <= 0:
        raise ValueError("Availability must be nonnegative and rating positive")
    p = min(max(p_fraction, 0), 1) * min(available_kw, rating_kva)
    q_limit = sqrt(max(0, rating_kva ** 2 - p ** 2))
    return Setpoint(p, min(max(q_fraction, -1), 1) * q_limit)


@dataclass(frozen=True)
class Snapshot:
    voltages_pu: tuple[float, ...]
    branch_loading_pu: tuple[float, ...]  # current / documented ampacity
    losses_kw: float
    converged: bool


@dataclass(frozen=True)
class Reward:
    total: float
    voltage_penalty: float
    thermal_penalty: float
    curtailment_penalty: float
    solver_failed: bool


def shared_reward(snapshot: Snapshot, available_kw: tuple[float, ...],
                  dispatched_kw: tuple[float, ...]) -> Reward:
    """Global reward with provisional weights; expose components for calibration.

    Voltage excess is normalized by the 0.05 pu half-band. Thermal excess is
    relative to branch ampacity. Curtailment is a fraction of available power.
    Failed solves receive a separate fixed penalty and must be counted separately.
    """
    if len(available_kw) != len(dispatched_kw) or not available_kw:
        raise ValueError("Matching nonempty inverter power arrays required")
    finite(*available_kw, *dispatched_kw)
    if any(a < 0 or p < 0 or p > a + 1e-9 for a, p in zip(available_kw, dispatched_kw)):
        raise ValueError("Require 0 <= dispatched power <= available power")
    if not snapshot.converged:
        return Reward(-100.0, 0, 0, 0, True)
    if not snapshot.voltages_pu or not snapshot.branch_loading_pu:
        raise ValueError("Converged solve requires voltage and loading data")
    finite(*snapshot.voltages_pu, *snapshot.branch_loading_pu, snapshot.losses_kw)
    if any(v <= 0 for v in snapshot.voltages_pu) or any(i < 0 for i in snapshot.branch_loading_pu):
        raise ValueError("Voltage must be positive and loading nonnegative")
    voltage = sum((max(.95-v, 0, v-1.05)/.05)**2 for v in snapshot.voltages_pu) / len(snapshot.voltages_pu)
    thermal = sum(max(i-1, 0)**2 for i in snapshot.branch_loading_pu) / len(snapshot.branch_loading_pu)
    total_available = sum(available_kw)
    curtailed = (total_available-sum(dispatched_kw))/total_available if total_available else 0
    return Reward(-(10*voltage + 10*thermal + curtailed), voltage, thermal, curtailed, False)


def volt_var(voltage_pu: float) -> float:
    """Provisional local baseline: full Q at .95/1.05, deadband .99–1.01."""
    finite(voltage_pu)
    if voltage_pu < .99:
        return min(1.0, (.99-voltage_pu)/.04)
    if voltage_pu > 1.01:
        return max(-1.0, (1.01-voltage_pu)/.04)
    return 0.0


class FeederBackend(Protocol):
    """Implement with OpenDSS; no synthetic model stands in for AC power flow."""
    def reset(self, *, load_multiplier: float, solar_fraction: float) -> Snapshot: ...
    def solve(self, setpoints: Mapping[str, Setpoint]) -> Snapshot: ...
    def local_observation(self, inverter_id: str) -> tuple[float, ...]: ...
    def global_state(self) -> tuple[float, ...]: ...
