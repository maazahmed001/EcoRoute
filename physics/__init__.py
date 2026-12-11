"""EV physical modeling package."""

from physics.ev_model import (
    AIR_DENSITY_KG_M3,
    BYD_ATTO_3,
    EV_PRESETS,
    GRAVITY_M_S2,
    NISSAN_LEAF_40,
    TESLA_MODEL_3_RWD,
    EVProfile,
    PowerBreakdown,
    RuntimeModifiers,
    compute_instantaneous_power,
    compute_power_profile,
    steady_state_power_kw,
    steady_state_range_km,
    steady_state_wh_per_km,
)

__all__ = [
    "AIR_DENSITY_KG_M3",
    "GRAVITY_M_S2",
    "EVProfile",
    "RuntimeModifiers",
    "PowerBreakdown",
    "TESLA_MODEL_3_RWD",
    "BYD_ATTO_3",
    "NISSAN_LEAF_40",
    "EV_PRESETS",
    "compute_instantaneous_power",
    "compute_power_profile",
    "steady_state_power_kw",
    "steady_state_wh_per_km",
    "steady_state_range_km",
]
