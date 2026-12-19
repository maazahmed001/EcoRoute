"""EV longitudinal dynamics and electrical powertrain physics model.

Implements SRS Sections 3.1-3.2 and FR-01 / FR-06:
- Built-in EV presets (Tesla Model 3 RWD, BYD Atto 3, Nissan Leaf 40 kWh).
- Non-mutating runtime modifiers (payload, AC load, headwind, road grade).
- Component forces: aerodynamic drag, rolling resistance, road grade, inertia.
- Wheel mechanical power -> electrical traction / regenerative braking + AC load.
- Steady-state Wh/km and cruising range models (shared with Lab 13 optimizer).
"""

from __future__ import annotations

import math
from dataclasses import dataclass, replace
from typing import Any, Dict, List, Optional, Sequence

AIR_DENSITY_KG_M3 = 1.225  # rho at sea level (kg/m^3)
GRAVITY_M_S2 = 9.81  # g (m/s^2)


@dataclass(frozen=True)
class RuntimeModifiers:
    """Temporary runtime environmental/load overrides (never mutate saved presets)."""

    payload_kg: float = 0.0
    ac_power_kw: Optional[float] = None  # None -> use profile default ac_power_kw
    headwind_kmh: float = 0.0  # positive = headwind opposing travel, negative = tailwind
    grade_pct: float = 0.0  # road slope in % (rise/run * 100); positive = uphill

    def __post_init__(self) -> None:
        if not math.isfinite(self.payload_kg) or self.payload_kg < 0.0:
            raise ValueError(f"payload_kg must be finite and >= 0, got {self.payload_kg}.")
        if self.ac_power_kw is not None and (not math.isfinite(self.ac_power_kw) or self.ac_power_kw < 0.0):
            raise ValueError(f"ac_power_kw override must be finite and >= 0, got {self.ac_power_kw}.")
        if not math.isfinite(self.headwind_kmh):
            raise ValueError(f"headwind_kmh must be finite, got {self.headwind_kmh}.")
        if not math.isfinite(self.grade_pct) or not (-30.0 <= self.grade_pct <= 30.0):
            raise ValueError(f"grade_pct must be finite and within [-30, 30]%, got {self.grade_pct}.")


@dataclass(frozen=True)
class EVProfile:
    """Physical and electrical parameters of an Electric Vehicle."""

    name: str
    battery_capacity_kwh: float
    mass_kg: float
    drag_coeff: float
    frontal_area_m2: float
    rolling_resistance: float
    drive_efficiency: float = 0.90
    regen_efficiency: float = 0.60
    ac_power_kw: float = 1.2
    is_preset: bool = False
    profile_id: Optional[int] = None

    def __post_init__(self) -> None:
        if not str(self.name).strip():
            raise ValueError("EVProfile name must be non-empty.")
        numeric_fields = {
            "battery_capacity_kwh": self.battery_capacity_kwh,
            "mass_kg": self.mass_kg,
            "drag_coeff": self.drag_coeff,
            "frontal_area_m2": self.frontal_area_m2,
            "rolling_resistance": self.rolling_resistance,
            "drive_efficiency": self.drive_efficiency,
            "regen_efficiency": self.regen_efficiency,
            "ac_power_kw": self.ac_power_kw,
        }
        for fname, fval in numeric_fields.items():
            if not math.isfinite(float(fval)):
                raise ValueError(f"{fname} must be finite, got {fval}.")
        if self.battery_capacity_kwh <= 0.0:
            raise ValueError(f"battery_capacity_kwh must be > 0, got {self.battery_capacity_kwh}.")
        if self.mass_kg <= 200.0:
            raise ValueError(f"mass_kg must be > 200 kg, got {self.mass_kg}.")
        if self.drag_coeff <= 0.0:
            raise ValueError(f"drag_coeff must be > 0, got {self.drag_coeff}.")
        if self.frontal_area_m2 <= 0.0:
            raise ValueError(f"frontal_area_m2 must be > 0, got {self.frontal_area_m2}.")
        if self.rolling_resistance <= 0.0:
            raise ValueError(f"rolling_resistance must be > 0, got {self.rolling_resistance}.")
        if not (0.0 < self.drive_efficiency <= 1.0):
            raise ValueError(f"drive_efficiency must be in (0, 1], got {self.drive_efficiency}.")
        if not (0.0 <= self.regen_efficiency < 1.0):
            raise ValueError(f"regen_efficiency must be in [0, 1), got {self.regen_efficiency}.")
        if self.ac_power_kw < 0.0:
            raise ValueError(f"ac_power_kw must be >= 0, got {self.ac_power_kw}.")

    def with_overrides(
        self,
        payload_kg: float = 0.0,
        ac_power_kw: Optional[float] = None,
    ) -> EVProfile:
        """Return a new EVProfile with temporary mass/AC overrides without mutating self."""
        if payload_kg < 0.0:
            raise ValueError(f"payload_kg must be >= 0, got {payload_kg}.")
        new_ac = self.ac_power_kw if ac_power_kw is None else float(ac_power_kw)
        return replace(
            self,
            mass_kg=self.mass_kg + float(payload_kg),
            ac_power_kw=new_ac,
        )

    @classmethod
    def from_dict(cls, data: Dict[str, Any]) -> EVProfile:
        """Instantiate an EVProfile from a database row dict."""
        return cls(
            name=str(data["name"]),
            battery_capacity_kwh=float(data["battery_capacity_kwh"]),
            mass_kg=float(data["mass_kg"]),
            drag_coeff=float(data["drag_coeff"]),
            frontal_area_m2=float(data["frontal_area_m2"]),
            rolling_resistance=float(data["rolling_resistance"]),
            drive_efficiency=float(data.get("drive_efficiency", 0.90)),
            regen_efficiency=float(data.get("regen_efficiency", 0.60)),
            ac_power_kw=float(data.get("ac_power_kw", 1.2)),
            is_preset=bool(data.get("is_preset", False)),
            profile_id=data.get("profile_id"),
        )

    def to_dict(self) -> Dict[str, Any]:
        """Serialize EVProfile to a plain dictionary."""
        return {
            "profile_id": self.profile_id,
            "name": self.name,
            "battery_capacity_kwh": self.battery_capacity_kwh,
            "mass_kg": self.mass_kg,
            "drag_coeff": self.drag_coeff,
            "frontal_area_m2": self.frontal_area_m2,
            "rolling_resistance": self.rolling_resistance,
            "drive_efficiency": self.drive_efficiency,
            "regen_efficiency": self.regen_efficiency,
            "ac_power_kw": self.ac_power_kw,
            "is_preset": int(self.is_preset),
        }


TESLA_MODEL_3_RWD = EVProfile(
    name="Tesla Model 3 RWD",
    battery_capacity_kwh=60.0,
    mass_kg=1760.0,
    drag_coeff=0.23,
    frontal_area_m2=2.22,
    rolling_resistance=0.0085,
    drive_efficiency=0.90,
    regen_efficiency=0.65,
    ac_power_kw=1.2,
    is_preset=True,
)

BYD_ATTO_3 = EVProfile(
    name="BYD Atto 3",
    battery_capacity_kwh=60.5,
    mass_kg=1750.0,
    drag_coeff=0.29,
    frontal_area_m2=2.45,
    rolling_resistance=0.0095,
    drive_efficiency=0.88,
    regen_efficiency=0.60,
    ac_power_kw=1.5,
    is_preset=True,
)

NISSAN_LEAF_40 = EVProfile(
    name="Nissan Leaf (40 kWh)",
    battery_capacity_kwh=40.0,
    mass_kg=1580.0,
    drag_coeff=0.28,
    frontal_area_m2=2.29,
    rolling_resistance=0.0100,
    drive_efficiency=0.87,
    regen_efficiency=0.58,
    ac_power_kw=1.3,
    is_preset=True,
)

TESLA_MODEL_Y_LR = EVProfile(
    name="Tesla Model Y Long Range",
    battery_capacity_kwh=75.0,
    mass_kg=1979.0,
    drag_coeff=0.23,
    frontal_area_m2=2.55,
    rolling_resistance=0.0085,
    drive_efficiency=0.91,
    regen_efficiency=0.68,
    ac_power_kw=1.4,
    is_preset=True,
)

BYD_SEAL_EXTENDED = EVProfile(
    name="BYD Seal Extended Range",
    battery_capacity_kwh=82.5,
    mass_kg=2055.0,
    drag_coeff=0.219,
    frontal_area_m2=2.27,
    rolling_resistance=0.0085,
    drive_efficiency=0.90,
    regen_efficiency=0.65,
    ac_power_kw=1.3,
    is_preset=True,
)

BYD_DOLPHIN = EVProfile(
    name="BYD Dolphin",
    battery_capacity_kwh=44.9,
    mass_kg=1405.0,
    drag_coeff=0.29,
    frontal_area_m2=2.24,
    rolling_resistance=0.0095,
    drive_efficiency=0.88,
    regen_efficiency=0.60,
    ac_power_kw=1.2,
    is_preset=True,
)

MG4_EV_EXTENDED = EVProfile(
    name="MG4 EV Extended Range",
    battery_capacity_kwh=64.0,
    mass_kg=1685.0,
    drag_coeff=0.27,
    frontal_area_m2=2.34,
    rolling_resistance=0.0092,
    drive_efficiency=0.89,
    regen_efficiency=0.62,
    ac_power_kw=1.3,
    is_preset=True,
)

DEEPAL_L07 = EVProfile(
    name="Deepal L07 (Changan)",
    battery_capacity_kwh=66.8,
    mass_kg=1735.0,
    drag_coeff=0.215,
    frontal_area_m2=2.26,
    rolling_resistance=0.0088,
    drive_efficiency=0.90,
    regen_efficiency=0.64,
    ac_power_kw=1.3,
    is_preset=True,
)

HYUNDAI_IONIQ_5_LR = EVProfile(
    name="Hyundai Ioniq 5 Long Range",
    battery_capacity_kwh=77.4,
    mass_kg=1985.0,
    drag_coeff=0.288,
    frontal_area_m2=2.60,
    rolling_resistance=0.0090,
    drive_efficiency=0.90,
    regen_efficiency=0.66,
    ac_power_kw=1.4,
    is_preset=True,
)

KIA_EV6_GT_LINE = EVProfile(
    name="Kia EV6 GT-Line",
    battery_capacity_kwh=77.4,
    mass_kg=2015.0,
    drag_coeff=0.28,
    frontal_area_m2=2.52,
    rolling_resistance=0.0090,
    drive_efficiency=0.90,
    regen_efficiency=0.66,
    ac_power_kw=1.4,
    is_preset=True,
)

ORA_03_GWM = EVProfile(
    name="ORA 03 (GWM)",
    battery_capacity_kwh=47.8,
    mass_kg=1510.0,
    drag_coeff=0.295,
    frontal_area_m2=2.28,
    rolling_resistance=0.0098,
    drive_efficiency=0.88,
    regen_efficiency=0.58,
    ac_power_kw=1.2,
    is_preset=True,
)

PORSCHE_TAYCAN_PLUS = EVProfile(
    name="Porsche Taycan Performance Plus",
    battery_capacity_kwh=93.4,
    mass_kg=2295.0,
    drag_coeff=0.22,
    frontal_area_m2=2.33,
    rolling_resistance=0.0095,
    drive_efficiency=0.91,
    regen_efficiency=0.70,
    ac_power_kw=1.6,
    is_preset=True,
)

AUDI_Q8_ETRON_55 = EVProfile(
    name="Audi Q8 e-tron 55",
    battery_capacity_kwh=106.0,
    mass_kg=2585.0,
    drag_coeff=0.27,
    frontal_area_m2=2.65,
    rolling_resistance=0.0095,
    drive_efficiency=0.89,
    regen_efficiency=0.67,
    ac_power_kw=1.8,
    is_preset=True,
)

HONRI_VE_30 = EVProfile(
    name="Honri Ve 3.0 (City Mini EV)",
    battery_capacity_kwh=29.9,
    mass_kg=980.0,
    drag_coeff=0.34,
    frontal_area_m2=1.95,
    rolling_resistance=0.0110,
    drive_efficiency=0.85,
    regen_efficiency=0.52,
    ac_power_kw=0.9,
    is_preset=True,
)

NISSAN_SAKURA = EVProfile(
    name="Nissan Sakura (Kei EV)",
    battery_capacity_kwh=20.0,
    mass_kg=1070.0,
    drag_coeff=0.33,
    frontal_area_m2=2.05,
    rolling_resistance=0.0105,
    drive_efficiency=0.88,
    regen_efficiency=0.60,
    ac_power_kw=1.0,
    is_preset=True,
)

DEEPAL_S07 = EVProfile(
    name="Deepal S07 (Changan SUV)",
    battery_capacity_kwh=66.8,
    mass_kg=1950.0,
    drag_coeff=0.258,
    frontal_area_m2=2.54,
    rolling_resistance=0.0092,
    drive_efficiency=0.89,
    regen_efficiency=0.64,
    ac_power_kw=1.4,
    is_preset=True,
)

BYD_SEALION_7 = EVProfile(
    name="BYD Sealion 7",
    battery_capacity_kwh=82.5,
    mass_kg=2225.0,
    drag_coeff=0.28,
    frontal_area_m2=2.62,
    rolling_resistance=0.0090,
    drive_efficiency=0.90,
    regen_efficiency=0.65,
    ac_power_kw=1.5,
    is_preset=True,
)

MG_ZS_EV = EVProfile(
    name="MG ZS EV",
    battery_capacity_kwh=50.3,
    mass_kg=1620.0,
    drag_coeff=0.31,
    frontal_area_m2=2.48,
    rolling_resistance=0.0098,
    drive_efficiency=0.88,
    regen_efficiency=0.60,
    ac_power_kw=1.3,
    is_preset=True,
)

SERES_3_DFSK = EVProfile(
    name="Seres 3 (DFSK)",
    battery_capacity_kwh=49.3,
    mass_kg=1690.0,
    drag_coeff=0.33,
    frontal_area_m2=2.50,
    rolling_resistance=0.0100,
    drive_efficiency=0.87,
    regen_efficiency=0.58,
    ac_power_kw=1.3,
    is_preset=True,
)

GUGO_GIGI = EVProfile(
    name="GuGo GiGi (Mini EV)",
    battery_capacity_kwh=16.8,
    mass_kg=750.0,
    drag_coeff=0.36,
    frontal_area_m2=1.82,
    rolling_resistance=0.0115,
    drive_efficiency=0.84,
    regen_efficiency=0.50,
    ac_power_kw=0.8,
    is_preset=True,
)

DONGFENG_NAMMI_BOX = EVProfile(
    name="Dongfeng Nammi Box",
    battery_capacity_kwh=42.3,
    mass_kg=1355.0,
    drag_coeff=0.29,
    frontal_area_m2=2.20,
    rolling_resistance=0.0096,
    drive_efficiency=0.88,
    regen_efficiency=0.60,
    ac_power_kw=1.1,
    is_preset=True,
)

BMW_I4_EDRIVE40 = EVProfile(
    name="BMW i4 eDrive40",
    battery_capacity_kwh=80.7,
    mass_kg=2050.0,
    drag_coeff=0.24,
    frontal_area_m2=2.31,
    rolling_resistance=0.0088,
    drive_efficiency=0.91,
    regen_efficiency=0.68,
    ac_power_kw=1.4,
    is_preset=True,
)

EV_PRESETS: Dict[str, EVProfile] = {
    TESLA_MODEL_3_RWD.name: TESLA_MODEL_3_RWD,
    BYD_ATTO_3.name: BYD_ATTO_3,
    NISSAN_LEAF_40.name: NISSAN_LEAF_40,
    NISSAN_SAKURA.name: NISSAN_SAKURA,
    BYD_SEAL_EXTENDED.name: BYD_SEAL_EXTENDED,
    BYD_DOLPHIN.name: BYD_DOLPHIN,
    BYD_SEALION_7.name: BYD_SEALION_7,
    DEEPAL_L07.name: DEEPAL_L07,
    DEEPAL_S07.name: DEEPAL_S07,
    MG4_EV_EXTENDED.name: MG4_EV_EXTENDED,
    MG_ZS_EV.name: MG_ZS_EV,
    ORA_03_GWM.name: ORA_03_GWM,
    SERES_3_DFSK.name: SERES_3_DFSK,
    HONRI_VE_30.name: HONRI_VE_30,
    GUGO_GIGI.name: GUGO_GIGI,
    DONGFENG_NAMMI_BOX.name: DONGFENG_NAMMI_BOX,
    TESLA_MODEL_Y_LR.name: TESLA_MODEL_Y_LR,
    HYUNDAI_IONIQ_5_LR.name: HYUNDAI_IONIQ_5_LR,
    KIA_EV6_GT_LINE.name: KIA_EV6_GT_LINE,
    BMW_I4_EDRIVE40.name: BMW_I4_EDRIVE40,
    AUDI_Q8_ETRON_55.name: AUDI_Q8_ETRON_55,
    PORSCHE_TAYCAN_PLUS.name: PORSCHE_TAYCAN_PLUS,
}


@dataclass
class PowerBreakdown:
    """Component-wise longitudinal forces and electrical power time-series (FR-06)."""

    t: List[float]
    speed_kmh: List[float]
    speed_ms: List[float]
    accel_ms2: List[float]
    f_aero_n: List[float]
    f_roll_n: List[float]
    f_grade_n: List[float]
    f_inertia_n: List[float]
    f_total_n: List[float]
    p_aero_kw: List[float]
    p_roll_kw: List[float]
    p_grade_kw: List[float]
    p_inertia_kw: List[float]
    p_wheel_kw: List[float]
    p_traction_kw: List[float]  # electrical motor draw (>= 0)
    p_regen_kw: List[float]  # electrical regen returned to battery (<= 0)
    p_motor_kw: List[float]  # p_traction_kw + p_regen_kw
    p_ac_kw: List[float]  # auxiliary / HVAC load (>= 0)
    p_batt_kw: List[float]  # net battery electrical power = p_motor_kw + p_ac_kw
    peak_traction_kw: float
    peak_motor_traction_kw: float
    peak_regen_kw: float  # positive magnitude of peak regenerative power (kW)
    braking_recovery_pct: float
    effective_mass_kg: float
    effective_ac_kw: float


def compute_instantaneous_power(
    profile: EVProfile,
    speed_kmh: float,
    accel_ms2: float = 0.0,
    modifiers: Optional[RuntimeModifiers] = None,
) -> Dict[str, float]:
    """Compute longitudinal forces (N) and powers (kW) at a single timestamp (SRS Section 3.2)."""
    mod = modifiers or RuntimeModifiers()
    eff_mass = profile.mass_kg + mod.payload_kg
    eff_ac_kw = profile.ac_power_kw if mod.ac_power_kw is None else mod.ac_power_kw

    speed_f = float(speed_kmh)
    a_ms2 = float(accel_ms2)
    if not math.isfinite(speed_f) or not math.isfinite(a_ms2):
        raise ValueError(
            f"speed_kmh and accel_ms2 must be finite (got speed={speed_kmh}, accel={accel_ms2})."
        )
    v_ms = max(0.0, speed_f) / 3.6
    v_wind_ms = mod.headwind_kmh / 3.6
    theta = math.atan(mod.grade_pct / 100.0)

    # Aerodynamic drag force: 0.5 * rho * Cd * A * (v + v_wind) * |v + v_wind|
    # Preserves drag sign if a strong tailwind exceeds vehicle speed, and matches
    # 0.5 * rho * Cd * A * (v + v_wind)^2 identically for all headwinds / v + v_wind >= 0.
    v_rel = v_ms + v_wind_ms
    f_aero = 0.5 * AIR_DENSITY_KG_M3 * profile.drag_coeff * profile.frontal_area_m2 * v_rel * abs(v_rel)
    f_roll = profile.rolling_resistance * eff_mass * GRAVITY_M_S2 * math.cos(theta) if v_ms > 0.0 else 0.0
    f_grade = eff_mass * GRAVITY_M_S2 * math.sin(theta)
    f_inertia = eff_mass * a_ms2
    f_total = f_aero + f_roll + f_grade + f_inertia

    # Mechanical wheel power components (W -> kW)
    p_aero_kw = (f_aero * v_ms) / 1000.0
    p_roll_kw = (f_roll * v_ms) / 1000.0
    p_grade_kw = (f_grade * v_ms) / 1000.0
    p_inertia_kw = (f_inertia * v_ms) / 1000.0
    p_wheel_kw = (f_total * v_ms) / 1000.0

    # Electrical battery power (traction vs regenerative braking + auxiliary AC)
    if p_wheel_kw >= 0.0:
        p_traction_kw = p_wheel_kw / profile.drive_efficiency
        p_regen_kw = 0.0
        p_motor_kw = p_traction_kw
    else:
        p_traction_kw = 0.0
        p_regen_kw = p_wheel_kw * profile.regen_efficiency  # negative (charging battery)
        p_motor_kw = p_regen_kw

    p_batt_kw = p_motor_kw + eff_ac_kw

    return {
        "speed_ms": v_ms,
        "f_aero_n": f_aero,
        "f_roll_n": f_roll,
        "f_grade_n": f_grade,
        "f_inertia_n": f_inertia,
        "f_total_n": f_total,
        "p_aero_kw": p_aero_kw,
        "p_roll_kw": p_roll_kw,
        "p_grade_kw": p_grade_kw,
        "p_inertia_kw": p_inertia_kw,
        "p_wheel_kw": p_wheel_kw,
        "p_traction_kw": p_traction_kw,
        "p_regen_kw": p_regen_kw,
        "p_motor_kw": p_motor_kw,
        "p_ac_kw": eff_ac_kw,
        "p_batt_kw": p_batt_kw,
    }


def compute_power_profile(
    profile: EVProfile,
    t: Sequence[float],
    speed_kmh: Sequence[float],
    accel_ms2: Sequence[float],
    modifiers: Optional[RuntimeModifiers] = None,
) -> PowerBreakdown:
    """Evaluate the EV longitudinal power model across an entire drive cycle (FR-06.1 - FR-06.2)."""
    n = len(t)
    if not (n == len(speed_kmh) == len(accel_ms2)):
        raise ValueError(
            f"t, speed_kmh, and accel_ms2 must have identical lengths "
            f"(got {n}, {len(speed_kmh)}, {len(accel_ms2)})."
        )
    if n < 1:
        raise ValueError("Power profile computation requires at least 1 timestamp.")

    mod = modifiers or RuntimeModifiers()
    eff_mass = profile.mass_kg + mod.payload_kg
    eff_ac_kw = profile.ac_power_kw if mod.ac_power_kw is None else mod.ac_power_kw

    t_list = [float(ti) for ti in t]
    v_kmh_list = [float(vi) for vi in speed_kmh]
    a_list = [float(ai) for ai in accel_ms2]

    speed_ms: List[float] = []
    f_aero_n: List[float] = []
    f_roll_n: List[float] = []
    f_grade_n: List[float] = []
    f_inertia_n: List[float] = []
    f_total_n: List[float] = []
    p_aero_kw: List[float] = []
    p_roll_kw: List[float] = []
    p_grade_kw: List[float] = []
    p_inertia_kw: List[float] = []
    p_wheel_kw: List[float] = []
    p_traction_kw: List[float] = []
    p_regen_kw: List[float] = []
    p_motor_kw: List[float] = []
    p_ac_kw: List[float] = []
    p_batt_kw: List[float] = []

    braking_wheel_energy_proxy = 0.0
    braking_regen_energy_proxy = 0.0

    for idx in range(n):
        pt = compute_instantaneous_power(profile, v_kmh_list[idx], a_list[idx], modifiers=mod)
        speed_ms.append(pt["speed_ms"])
        f_aero_n.append(pt["f_aero_n"])
        f_roll_n.append(pt["f_roll_n"])
        f_grade_n.append(pt["f_grade_n"])
        f_inertia_n.append(pt["f_inertia_n"])
        f_total_n.append(pt["f_total_n"])
        p_aero_kw.append(pt["p_aero_kw"])
        p_roll_kw.append(pt["p_roll_kw"])
        p_grade_kw.append(pt["p_grade_kw"])
        p_inertia_kw.append(pt["p_inertia_kw"])
        p_wheel_kw.append(pt["p_wheel_kw"])
        p_traction_kw.append(pt["p_traction_kw"])
        p_regen_kw.append(pt["p_regen_kw"])
        p_motor_kw.append(pt["p_motor_kw"])
        p_ac_kw.append(pt["p_ac_kw"])
        p_batt_kw.append(pt["p_batt_kw"])

        if pt["p_wheel_kw"] < 0.0:
            dt = (t_list[idx + 1] - t_list[idx]) if idx < n - 1 else (
                (t_list[idx] - t_list[idx - 1]) if n > 1 else 1.0
            )
            braking_wheel_energy_proxy += (-pt["p_wheel_kw"]) * dt
            braking_regen_energy_proxy += (-pt["p_regen_kw"]) * dt

    peak_traction_kw = max(0.0, max(p_batt_kw))
    peak_motor_traction_kw = max(0.0, max(p_traction_kw))
    peak_regen_kw = max(0.0, -min(p_regen_kw))
    braking_recovery_pct = (
        100.0 * braking_regen_energy_proxy / braking_wheel_energy_proxy
        if braking_wheel_energy_proxy > 0.0
        else 0.0
    )

    return PowerBreakdown(
        t=t_list,
        speed_kmh=v_kmh_list,
        speed_ms=speed_ms,
        accel_ms2=a_list,
        f_aero_n=f_aero_n,
        f_roll_n=f_roll_n,
        f_grade_n=f_grade_n,
        f_inertia_n=f_inertia_n,
        f_total_n=f_total_n,
        p_aero_kw=p_aero_kw,
        p_roll_kw=p_roll_kw,
        p_grade_kw=p_grade_kw,
        p_inertia_kw=p_inertia_kw,
        p_wheel_kw=p_wheel_kw,
        p_traction_kw=p_traction_kw,
        p_regen_kw=p_regen_kw,
        p_motor_kw=p_motor_kw,
        p_ac_kw=p_ac_kw,
        p_batt_kw=p_batt_kw,
        peak_traction_kw=peak_traction_kw,
        peak_motor_traction_kw=peak_motor_traction_kw,
        peak_regen_kw=peak_regen_kw,
        braking_recovery_pct=braking_recovery_pct,
        effective_mass_kg=eff_mass,
        effective_ac_kw=eff_ac_kw,
    )


def steady_state_power_kw(
    profile: EVProfile,
    speed_kmh: float,
    modifiers: Optional[RuntimeModifiers] = None,
) -> float:
    """Compute steady-state battery power draw (kW) at constant speed (a = 0)."""
    if speed_kmh < 0.0:
        raise ValueError(f"speed_kmh must be >= 0, got {speed_kmh}.")
    return compute_instantaneous_power(profile, speed_kmh, accel_ms2=0.0, modifiers=modifiers)["p_batt_kw"]


def steady_state_wh_per_km(
    profile: EVProfile,
    speed_kmh: float,
    modifiers: Optional[RuntimeModifiers] = None,
) -> float:
    """Compute steady-state energy intensity E(v) in Wh/km at constant speed v > 0 (SRS Section 3.3).

    Formula:
        E_Wh/km(v) = P_batt_steady(v) [W] / (3.6 * v [m/s]) = (P_batt_steady [kW] * 1000) / v [km/h].
    """
    if speed_kmh <= 0.0:
        raise ValueError(f"speed_kmh must be > 0 for Wh/km computation, got {speed_kmh}.")
    p_kw = steady_state_power_kw(profile, speed_kmh, modifiers=modifiers)
    return (p_kw * 1000.0) / float(speed_kmh)


def steady_state_range_km(
    profile: EVProfile,
    speed_kmh: float,
    modifiers: Optional[RuntimeModifiers] = None,
) -> float:
    """Compute theoretical steady-state EV range (km) on a full battery at constant speed."""
    wh_per_km = steady_state_wh_per_km(profile, speed_kmh, modifiers=modifiers)
    if wh_per_km <= 0.0:
        return math.inf
    return (profile.battery_capacity_kwh * 1000.0) / wh_per_km
