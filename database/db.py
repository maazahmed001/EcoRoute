"""SQLite persistence layer, auto-migration schema, and CRUD helpers for EcoRoute.

Implements SRS Section 7, FR-01, FR-14, and NFR-11:
- 5 normalized tables with strict CHECK constraints and ON DELETE CASCADE FKs.
- PRAGMA foreign_keys = ON enforced on every connection.
- Idempotent seeding of 3 built-in EV presets (Tesla Model 3 RWD, BYD Atto 3, Nissan Leaf).
- Strictly parameterized SQL (?) across all queries.
"""

from __future__ import annotations

import json
import math
import sqlite3
from contextlib import contextmanager
from pathlib import Path
from typing import Any, Dict, Generator, Iterable, List, Optional, Sequence, Union

DEFAULT_DB_PATH = Path("ecoroute.db")

BUILTIN_EV_PRESETS: List[Dict[str, Any]] = [
    {
        "name": "Tesla Model 3 RWD",
        "battery_capacity_kwh": 60.0,
        "mass_kg": 1760.0,
        "drag_coeff": 0.23,
        "frontal_area_m2": 2.22,
        "rolling_resistance": 0.0085,
        "drive_efficiency": 0.90,
        "regen_efficiency": 0.65,
        "ac_power_kw": 1.2,
        "is_preset": 1,
    },
    {
        "name": "BYD Atto 3",
        "battery_capacity_kwh": 60.5,
        "mass_kg": 1750.0,
        "drag_coeff": 0.29,
        "frontal_area_m2": 2.45,
        "rolling_resistance": 0.0095,
        "drive_efficiency": 0.88,
        "regen_efficiency": 0.60,
        "ac_power_kw": 1.5,
        "is_preset": 1,
    },
    {
        "name": "Nissan Leaf (40 kWh)",
        "battery_capacity_kwh": 40.0,
        "mass_kg": 1580.0,
        "drag_coeff": 0.28,
        "frontal_area_m2": 2.29,
        "rolling_resistance": 0.0100,
        "drive_efficiency": 0.87,
        "regen_efficiency": 0.58,
        "ac_power_kw": 1.3,
        "is_preset": 1,
    },
    {
        "name": "Tesla Model Y Long Range",
        "battery_capacity_kwh": 75.0,
        "mass_kg": 1979.0,
        "drag_coeff": 0.23,
        "frontal_area_m2": 2.55,
        "rolling_resistance": 0.0085,
        "drive_efficiency": 0.91,
        "regen_efficiency": 0.68,
        "ac_power_kw": 1.4,
        "is_preset": 1,
    },
    {
        "name": "BYD Seal Extended Range",
        "battery_capacity_kwh": 82.5,
        "mass_kg": 2055.0,
        "drag_coeff": 0.219,
        "frontal_area_m2": 2.27,
        "rolling_resistance": 0.0085,
        "drive_efficiency": 0.90,
        "regen_efficiency": 0.65,
        "ac_power_kw": 1.3,
        "is_preset": 1,
    },
    {
        "name": "BYD Dolphin",
        "battery_capacity_kwh": 44.9,
        "mass_kg": 1405.0,
        "drag_coeff": 0.29,
        "frontal_area_m2": 2.24,
        "rolling_resistance": 0.0095,
        "drive_efficiency": 0.88,
        "regen_efficiency": 0.60,
        "ac_power_kw": 1.2,
        "is_preset": 1,
    },
    {
        "name": "MG4 EV Extended Range",
        "battery_capacity_kwh": 64.0,
        "mass_kg": 1685.0,
        "drag_coeff": 0.27,
        "frontal_area_m2": 2.34,
        "rolling_resistance": 0.0092,
        "drive_efficiency": 0.89,
        "regen_efficiency": 0.62,
        "ac_power_kw": 1.3,
        "is_preset": 1,
    },
    {
        "name": "Deepal L07 (Changan)",
        "battery_capacity_kwh": 66.8,
        "mass_kg": 1735.0,
        "drag_coeff": 0.215,
        "frontal_area_m2": 2.26,
        "rolling_resistance": 0.0088,
        "drive_efficiency": 0.90,
        "regen_efficiency": 0.64,
        "ac_power_kw": 1.3,
        "is_preset": 1,
    },
    {
        "name": "Hyundai Ioniq 5 Long Range",
        "battery_capacity_kwh": 77.4,
        "mass_kg": 1985.0,
        "drag_coeff": 0.288,
        "frontal_area_m2": 2.60,
        "rolling_resistance": 0.0090,
        "drive_efficiency": 0.90,
        "regen_efficiency": 0.66,
        "ac_power_kw": 1.4,
        "is_preset": 1,
    },
    {
        "name": "Kia EV6 GT-Line",
        "battery_capacity_kwh": 77.4,
        "mass_kg": 2015.0,
        "drag_coeff": 0.28,
        "frontal_area_m2": 2.52,
        "rolling_resistance": 0.0090,
        "drive_efficiency": 0.90,
        "regen_efficiency": 0.66,
        "ac_power_kw": 1.4,
        "is_preset": 1,
    },
    {
        "name": "ORA 03 (GWM)",
        "battery_capacity_kwh": 47.8,
        "mass_kg": 1510.0,
        "drag_coeff": 0.295,
        "frontal_area_m2": 2.28,
        "rolling_resistance": 0.0098,
        "drive_efficiency": 0.88,
        "regen_efficiency": 0.58,
        "ac_power_kw": 1.2,
        "is_preset": 1,
    },
    {
        "name": "Porsche Taycan Performance Plus",
        "battery_capacity_kwh": 93.4,
        "mass_kg": 2295.0,
        "drag_coeff": 0.22,
        "frontal_area_m2": 2.33,
        "rolling_resistance": 0.0095,
        "drive_efficiency": 0.91,
        "regen_efficiency": 0.70,
        "ac_power_kw": 1.6,
        "is_preset": 1,
    },
    {
        "name": "Audi Q8 e-tron 55",
        "battery_capacity_kwh": 106.0,
        "mass_kg": 2585.0,
        "drag_coeff": 0.27,
        "frontal_area_m2": 2.65,
        "rolling_resistance": 0.0095,
        "drive_efficiency": 0.89,
        "regen_efficiency": 0.67,
        "ac_power_kw": 1.8,
        "is_preset": 1,
    },
    {
        "name": "Honri Ve 3.0 (City Mini EV)",
        "battery_capacity_kwh": 29.9,
        "mass_kg": 980.0,
        "drag_coeff": 0.34,
        "frontal_area_m2": 1.95,
        "rolling_resistance": 0.0110,
        "drive_efficiency": 0.85,
        "regen_efficiency": 0.52,
        "ac_power_kw": 0.9,
        "is_preset": 1,
    },
    {
        "name": "Nissan Sakura (Kei EV)",
        "battery_capacity_kwh": 20.0,
        "mass_kg": 1070.0,
        "drag_coeff": 0.33,
        "frontal_area_m2": 2.05,
        "rolling_resistance": 0.0105,
        "drive_efficiency": 0.88,
        "regen_efficiency": 0.60,
        "ac_power_kw": 1.0,
        "is_preset": 1,
    },
    {
        "name": "Deepal S07 (Changan SUV)",
        "battery_capacity_kwh": 66.8,
        "mass_kg": 1950.0,
        "drag_coeff": 0.258,
        "frontal_area_m2": 2.54,
        "rolling_resistance": 0.0092,
        "drive_efficiency": 0.89,
        "regen_efficiency": 0.64,
        "ac_power_kw": 1.4,
        "is_preset": 1,
    },
    {
        "name": "BYD Sealion 7",
        "battery_capacity_kwh": 82.5,
        "mass_kg": 2225.0,
        "drag_coeff": 0.28,
        "frontal_area_m2": 2.62,
        "rolling_resistance": 0.0090,
        "drive_efficiency": 0.90,
        "regen_efficiency": 0.65,
        "ac_power_kw": 1.5,
        "is_preset": 1,
    },
    {
        "name": "MG ZS EV",
        "battery_capacity_kwh": 50.3,
        "mass_kg": 1620.0,
        "drag_coeff": 0.31,
        "frontal_area_m2": 2.48,
        "rolling_resistance": 0.0098,
        "drive_efficiency": 0.88,
        "regen_efficiency": 0.60,
        "ac_power_kw": 1.3,
        "is_preset": 1,
    },
    {
        "name": "Seres 3 (DFSK)",
        "battery_capacity_kwh": 49.3,
        "mass_kg": 1690.0,
        "drag_coeff": 0.33,
        "frontal_area_m2": 2.50,
        "rolling_resistance": 0.0100,
        "drive_efficiency": 0.87,
        "regen_efficiency": 0.58,
        "ac_power_kw": 1.3,
        "is_preset": 1,
    },
    {
        "name": "GuGo GiGi (Mini EV)",
        "battery_capacity_kwh": 16.8,
        "mass_kg": 750.0,
        "drag_coeff": 0.36,
        "frontal_area_m2": 1.82,
        "rolling_resistance": 0.0115,
        "drive_efficiency": 0.84,
        "regen_efficiency": 0.50,
        "ac_power_kw": 0.8,
        "is_preset": 1,
    },
    {
        "name": "Dongfeng Nammi Box",
        "battery_capacity_kwh": 42.3,
        "mass_kg": 1355.0,
        "drag_coeff": 0.29,
        "frontal_area_m2": 2.20,
        "rolling_resistance": 0.0096,
        "drive_efficiency": 0.88,
        "regen_efficiency": 0.60,
        "ac_power_kw": 1.1,
        "is_preset": 1,
    },
    {
        "name": "BMW i4 eDrive40",
        "battery_capacity_kwh": 80.7,
        "mass_kg": 2050.0,
        "drag_coeff": 0.24,
        "frontal_area_m2": 2.31,
        "rolling_resistance": 0.0088,
        "drive_efficiency": 0.91,
        "regen_efficiency": 0.68,
        "ac_power_kw": 1.4,
        "is_preset": 1,
    },
]

SCHEMA_SQL = """
CREATE TABLE IF NOT EXISTS ev_profiles (
    profile_id           INTEGER PRIMARY KEY AUTOINCREMENT,
    name                 TEXT    NOT NULL UNIQUE,
    battery_capacity_kwh REAL    NOT NULL CHECK(battery_capacity_kwh > 0),
    mass_kg              REAL    NOT NULL CHECK(mass_kg > 200),
    drag_coeff           REAL    NOT NULL CHECK(drag_coeff > 0),
    frontal_area_m2      REAL    NOT NULL CHECK(frontal_area_m2 > 0),
    rolling_resistance   REAL    NOT NULL CHECK(rolling_resistance > 0),
    drive_efficiency     REAL    NOT NULL DEFAULT 0.90 CHECK(drive_efficiency > 0 AND drive_efficiency <= 1),
    regen_efficiency     REAL    NOT NULL DEFAULT 0.60 CHECK(regen_efficiency >= 0 AND regen_efficiency < 1),
    ac_power_kw          REAL    NOT NULL DEFAULT 1.2  CHECK(ac_power_kw >= 0),
    is_preset            INTEGER NOT NULL DEFAULT 0    CHECK(is_preset IN (0, 1)),
    created_at           TEXT    NOT NULL DEFAULT CURRENT_TIMESTAMP
);

CREATE TABLE IF NOT EXISTS driving_trips (
    trip_id         INTEGER PRIMARY KEY AUTOINCREMENT,
    profile_id      INTEGER NOT NULL REFERENCES ev_profiles(profile_id) ON DELETE CASCADE,
    trip_name       TEXT    NOT NULL,
    source_filename TEXT    NOT NULL,
    raw_point_count INTEGER NOT NULL CHECK(raw_point_count >= 4),
    duration_sec    REAL    NOT NULL CHECK(duration_sec > 0),
    uploaded_at     TEXT    NOT NULL DEFAULT CURRENT_TIMESTAMP
);

CREATE TABLE IF NOT EXISTS trip_telemetry_points (
    point_id         INTEGER PRIMARY KEY AUTOINCREMENT,
    trip_id          INTEGER NOT NULL REFERENCES driving_trips(trip_id) ON DELETE CASCADE,
    time_sec         REAL    NOT NULL,
    speed_kmh        REAL    NOT NULL CHECK(speed_kmh >= 0),
    acceleration_ms2 REAL    NULL,
    power_kw         REAL    NULL,
    is_interpolated  INTEGER NOT NULL DEFAULT 0 CHECK(is_interpolated IN (0, 1))
);

CREATE TABLE IF NOT EXISTS simulation_runs (
    run_id               INTEGER PRIMARY KEY AUTOINCREMENT,
    trip_id              INTEGER NOT NULL REFERENCES driving_trips(trip_id) ON DELETE CASCADE,
    interpolation_method TEXT    NOT NULL,
    integration_method   TEXT    NOT NULL,
    ode_method           TEXT    NOT NULL,
    root_method          TEXT    NOT NULL,
    step_size_h          REAL    NOT NULL CHECK(step_size_h > 0),
    total_distance_km    REAL    NOT NULL,
    total_energy_kwh     REAL    NOT NULL,
    initial_soc_pct      REAL    NOT NULL,
    final_soc_pct        REAL    NOT NULL,
    depletion_time_sec   REAL    NULL,
    optimal_speed_kmh    REAL    NOT NULL,
    max_range_km         REAL    NOT NULL,
    propagated_error_pct REAL    NOT NULL,
    created_at           TEXT    NOT NULL DEFAULT CURRENT_TIMESTAMP
);

CREATE TABLE IF NOT EXISTS battery_pack_configs (
    pack_id         INTEGER PRIMARY KEY AUTOINCREMENT,
    profile_id      INTEGER NOT NULL REFERENCES ev_profiles(profile_id) ON DELETE CASCADE,
    num_cells       INTEGER NOT NULL CHECK(num_cells BETWEEN 2 AND 8),
    lu_method       TEXT    NOT NULL CHECK(lu_method IN ('doolittle', 'crout')),
    matrix_a_json   TEXT    NOT NULL,
    vector_b_json   TEXT    NOT NULL,
    solution_x_json TEXT    NOT NULL,
    determinant     REAL    NOT NULL,
    residual_norm   REAL    NOT NULL,
    created_at      TEXT    NOT NULL DEFAULT CURRENT_TIMESTAMP
);

CREATE INDEX IF NOT EXISTS idx_trips_profile_id ON driving_trips(profile_id);
CREATE INDEX IF NOT EXISTS idx_telemetry_trip_time ON trip_telemetry_points(trip_id, time_sec);
CREATE INDEX IF NOT EXISTS idx_runs_trip_id ON simulation_runs(trip_id);
CREATE INDEX IF NOT EXISTS idx_pack_profile_id ON battery_pack_configs(profile_id);
"""


def validate_ev_profile_fields(
    name: str,
    battery_capacity_kwh: float,
    mass_kg: float,
    drag_coeff: float,
    frontal_area_m2: float,
    rolling_resistance: float,
    drive_efficiency: float = 0.90,
    regen_efficiency: float = 0.60,
    ac_power_kw: float = 1.2,
) -> Dict[str, Any]:
    """Validate EV profile parameters against physical bounds (FR-01.2).

    Raises:
        ValueError: If any physical bound or naming constraint is violated.
    """
    clean_name = str(name).strip()
    if not clean_name:
        raise ValueError("EV profile name must be a non-empty string.")

    cap = float(battery_capacity_kwh)
    mass = float(mass_kg)
    cd = float(drag_coeff)
    area = float(frontal_area_m2)
    crr = float(rolling_resistance)
    eta_drive = float(drive_efficiency)
    eta_regen = float(regen_efficiency)
    ac_kw = float(ac_power_kw)

    for fname, fval in [
        ("battery_capacity_kwh", cap),
        ("mass_kg", mass),
        ("drag_coeff", cd),
        ("frontal_area_m2", area),
        ("rolling_resistance", crr),
        ("drive_efficiency", eta_drive),
        ("regen_efficiency", eta_regen),
        ("ac_power_kw", ac_kw),
    ]:
        if not math.isfinite(fval):
            raise ValueError(f"{fname} must be finite, got {fval}.")

    if cap <= 0:
        raise ValueError(f"battery_capacity_kwh must be > 0, got {cap}.")
    if mass <= 200:
        raise ValueError(f"mass_kg must be > 200 kg, got {mass}.")
    if cd <= 0:
        raise ValueError(f"drag_coeff must be > 0, got {cd}.")
    if area <= 0:
        raise ValueError(f"frontal_area_m2 must be > 0, got {area}.")
    if crr <= 0:
        raise ValueError(f"rolling_resistance must be > 0, got {crr}.")
    if not (0.0 < eta_drive <= 1.0):
        raise ValueError(f"drive_efficiency must be in (0, 1], got {eta_drive}.")
    if not (0.0 <= eta_regen < 1.0):
        raise ValueError(f"regen_efficiency must be in [0, 1), got {eta_regen}.")
    if ac_kw < 0:
        raise ValueError(f"ac_power_kw must be >= 0, got {ac_kw}.")

    return {
        "name": clean_name,
        "battery_capacity_kwh": cap,
        "mass_kg": mass,
        "drag_coeff": cd,
        "frontal_area_m2": area,
        "rolling_resistance": crr,
        "drive_efficiency": eta_drive,
        "regen_efficiency": eta_regen,
        "ac_power_kw": ac_kw,
    }


def _row_to_dict(row: Optional[sqlite3.Row]) -> Optional[Dict[str, Any]]:
    return dict(row) if row is not None else None


class EcoRouteDB:
    """SQLite database manager for EcoRoute (5-table normalized schema)."""

    def __init__(self, db_path: Union[str, Path] = DEFAULT_DB_PATH, auto_init: bool = True) -> None:
        self.db_path = Path(db_path)
        if auto_init:
            self.init_db()

    @contextmanager
    def connect(self) -> Generator[sqlite3.Connection, None, None]:
        """Yield a SQLite connection with foreign keys enabled and automatic commit/rollback."""
        if str(self.db_path) != ":memory:":
            self.db_path.parent.mkdir(parents=True, exist_ok=True)
        conn = sqlite3.connect(str(self.db_path))
        conn.row_factory = sqlite3.Row
        conn.execute("PRAGMA foreign_keys = ON;")
        try:
            yield conn
            conn.commit()
        except Exception:
            conn.rollback()
            raise
        finally:
            conn.close()

    def init_db(self, seed_presets: bool = True) -> None:
        """Create all 5 tables and indexes if absent, and idempotently seed EV presets."""
        with self.connect() as conn:
            conn.executescript(SCHEMA_SQL)
        if seed_presets:
            self.seed_builtin_presets()

    def list_tables(self) -> List[str]:
        """Return user-defined table names present in the database."""
        with self.connect() as conn:
            rows = conn.execute(
                "SELECT name FROM sqlite_master WHERE type = 'table' AND name NOT LIKE 'sqlite_%' ORDER BY name;"
            ).fetchall()
        return [r["name"] for r in rows]

    # ------------------------------------------------------------------
    # Table 1: ev_profiles (FR-01.1 - FR-01.3)
    # ------------------------------------------------------------------

    def seed_builtin_presets(self) -> int:
        """Insert the 3 built-in EV presets idempotently. Returns count of newly inserted rows."""
        inserted = 0
        with self.connect() as conn:
            for preset in BUILTIN_EV_PRESETS:
                cur = conn.execute(
                    """
                    INSERT OR IGNORE INTO ev_profiles (
                        name, battery_capacity_kwh, mass_kg, drag_coeff,
                        frontal_area_m2, rolling_resistance, drive_efficiency,
                        regen_efficiency, ac_power_kw, is_preset
                    ) VALUES (?, ?, ?, ?, ?, ?, ?, ?, ?, 1);
                    """,
                    (
                        preset["name"],
                        preset["battery_capacity_kwh"],
                        preset["mass_kg"],
                        preset["drag_coeff"],
                        preset["frontal_area_m2"],
                        preset["rolling_resistance"],
                        preset["drive_efficiency"],
                        preset["regen_efficiency"],
                        preset["ac_power_kw"],
                    ),
                )
                inserted += cur.rowcount
        return inserted

    def list_ev_profiles(self, presets_only: Optional[bool] = None) -> List[Dict[str, Any]]:
        """List EV profiles ordered with built-in presets first."""
        with self.connect() as conn:
            if presets_only is True:
                rows = conn.execute(
                    "SELECT * FROM ev_profiles WHERE is_preset = 1 ORDER BY profile_id ASC;"
                ).fetchall()
            elif presets_only is False:
                rows = conn.execute(
                    "SELECT * FROM ev_profiles WHERE is_preset = 0 ORDER BY profile_id ASC;"
                ).fetchall()
            else:
                rows = conn.execute(
                    "SELECT * FROM ev_profiles ORDER BY is_preset DESC, profile_id ASC;"
                ).fetchall()
        return [dict(r) for r in rows]

    def get_ev_profile(self, profile_id: int) -> Optional[Dict[str, Any]]:
        """Fetch a single EV profile by primary key."""
        with self.connect() as conn:
            row = conn.execute(
                "SELECT * FROM ev_profiles WHERE profile_id = ?;",
                (int(profile_id),),
            ).fetchone()
        return _row_to_dict(row)

    def get_ev_profile_by_name(self, name: str) -> Optional[Dict[str, Any]]:
        """Fetch a single EV profile by unique name."""
        with self.connect() as conn:
            row = conn.execute(
                "SELECT * FROM ev_profiles WHERE name = ?;",
                (str(name).strip(),),
            ).fetchone()
        return _row_to_dict(row)

    def create_ev_profile(
        self,
        name: str,
        battery_capacity_kwh: float,
        mass_kg: float,
        drag_coeff: float,
        frontal_area_m2: float,
        rolling_resistance: float,
        drive_efficiency: float = 0.90,
        regen_efficiency: float = 0.60,
        ac_power_kw: float = 1.2,
    ) -> int:
        """Create a custom (non-preset) EV profile after validating physical bounds."""
        data = validate_ev_profile_fields(
            name=name,
            battery_capacity_kwh=battery_capacity_kwh,
            mass_kg=mass_kg,
            drag_coeff=drag_coeff,
            frontal_area_m2=frontal_area_m2,
            rolling_resistance=rolling_resistance,
            drive_efficiency=drive_efficiency,
            regen_efficiency=regen_efficiency,
            ac_power_kw=ac_power_kw,
        )
        with self.connect() as conn:
            cur = conn.execute(
                """
                INSERT INTO ev_profiles (
                    name, battery_capacity_kwh, mass_kg, drag_coeff,
                    frontal_area_m2, rolling_resistance, drive_efficiency,
                    regen_efficiency, ac_power_kw, is_preset
                ) VALUES (?, ?, ?, ?, ?, ?, ?, ?, ?, 0);
                """,
                (
                    data["name"],
                    data["battery_capacity_kwh"],
                    data["mass_kg"],
                    data["drag_coeff"],
                    data["frontal_area_m2"],
                    data["rolling_resistance"],
                    data["drive_efficiency"],
                    data["regen_efficiency"],
                    data["ac_power_kw"],
                ),
            )
            return int(cur.lastrowid)

    def update_ev_profile(self, profile_id: int, **updates: Any) -> Dict[str, Any]:
        """Update fields of a custom (non-preset) EV profile.

        Built-in presets are protected against mutation (FR-01.3); clone first to edit.
        """
        existing = self.get_ev_profile(profile_id)
        if existing is None:
            raise ValueError(f"EV profile {profile_id} does not exist.")
        if existing["is_preset"] == 1:
            raise PermissionError(
                f"Built-in preset '{existing['name']}' cannot be modified directly. Clone it first."
            )

        allowed = {
            "name",
            "battery_capacity_kwh",
            "mass_kg",
            "drag_coeff",
            "frontal_area_m2",
            "rolling_resistance",
            "drive_efficiency",
            "regen_efficiency",
            "ac_power_kw",
        }
        unknown = set(updates.keys()) - allowed
        if unknown:
            raise ValueError(f"Unknown EV profile field(s): {sorted(unknown)}")

        merged = {k: updates.get(k, existing[k]) for k in allowed}
        validated = validate_ev_profile_fields(**merged)

        with self.connect() as conn:
            conn.execute(
                """
                UPDATE ev_profiles
                SET name = ?, battery_capacity_kwh = ?, mass_kg = ?, drag_coeff = ?,
                    frontal_area_m2 = ?, rolling_resistance = ?, drive_efficiency = ?,
                    regen_efficiency = ?, ac_power_kw = ?
                WHERE profile_id = ? AND is_preset = 0;
                """,
                (
                    validated["name"],
                    validated["battery_capacity_kwh"],
                    validated["mass_kg"],
                    validated["drag_coeff"],
                    validated["frontal_area_m2"],
                    validated["rolling_resistance"],
                    validated["drive_efficiency"],
                    validated["regen_efficiency"],
                    validated["ac_power_kw"],
                    int(profile_id),
                ),
            )
        updated = self.get_ev_profile(profile_id)
        assert updated is not None
        return updated

    def clone_ev_profile(
        self,
        source_profile_id: int,
        new_name: str,
        overrides: Optional[Dict[str, Any]] = None,
    ) -> int:
        """Clone any EV profile (preset or custom) into a new editable custom profile."""
        source = self.get_ev_profile(source_profile_id)
        if source is None:
            raise ValueError(f"Source EV profile {source_profile_id} does not exist.")

        fields = {
            "name": new_name,
            "battery_capacity_kwh": source["battery_capacity_kwh"],
            "mass_kg": source["mass_kg"],
            "drag_coeff": source["drag_coeff"],
            "frontal_area_m2": source["frontal_area_m2"],
            "rolling_resistance": source["rolling_resistance"],
            "drive_efficiency": source["drive_efficiency"],
            "regen_efficiency": source["regen_efficiency"],
            "ac_power_kw": source["ac_power_kw"],
        }
        if overrides:
            for key, value in overrides.items():
                if key in fields and key != "name":
                    fields[key] = value

        return self.create_ev_profile(**fields)

    def delete_ev_profile(self, profile_id: int) -> bool:
        """Delete a custom (non-preset) EV profile. Cascades to trips/runs/pack configs."""
        existing = self.get_ev_profile(profile_id)
        if existing is None:
            return False
        if existing["is_preset"] == 1:
            raise PermissionError(
                f"Built-in preset '{existing['name']}' cannot be deleted."
            )
        with self.connect() as conn:
            cur = conn.execute(
                "DELETE FROM ev_profiles WHERE profile_id = ? AND is_preset = 0;",
                (int(profile_id),),
            )
            return cur.rowcount > 0

    # ------------------------------------------------------------------
    # Table 2: driving_trips
    # ------------------------------------------------------------------

    def create_driving_trip(
        self,
        profile_id: int,
        trip_name: str,
        source_filename: str,
        raw_point_count: int,
        duration_sec: float,
    ) -> int:
        """Insert a driving trip record linked to an EV profile."""
        clean_trip = str(trip_name).strip()
        clean_source = str(source_filename).strip()
        pts = int(raw_point_count)
        dur = float(duration_sec)
        if not clean_trip:
            raise ValueError("trip_name must be non-empty.")
        if not clean_source:
            raise ValueError("source_filename must be non-empty.")
        if pts < 4:
            raise ValueError(f"raw_point_count must be >= 4, got {pts}.")
        if not math.isfinite(dur) or dur <= 0.0:
            raise ValueError(f"duration_sec must be finite and > 0, got {dur}.")
        with self.connect() as conn:
            cur = conn.execute(
                """
                INSERT INTO driving_trips (
                    profile_id, trip_name, source_filename, raw_point_count, duration_sec
                ) VALUES (?, ?, ?, ?, ?);
                """,
                (
                    int(profile_id),
                    clean_trip,
                    clean_source,
                    pts,
                    dur,
                ),
            )
            return int(cur.lastrowid)

    def get_driving_trip(self, trip_id: int) -> Optional[Dict[str, Any]]:
        """Fetch a driving trip by ID."""
        with self.connect() as conn:
            row = conn.execute(
                "SELECT * FROM driving_trips WHERE trip_id = ?;",
                (int(trip_id),),
            ).fetchone()
        return _row_to_dict(row)

    def list_driving_trips(self, profile_id: Optional[int] = None) -> List[Dict[str, Any]]:
        """List driving trips, optionally filtered by profile_id."""
        with self.connect() as conn:
            if profile_id is not None:
                rows = conn.execute(
                    "SELECT * FROM driving_trips WHERE profile_id = ? ORDER BY trip_id DESC;",
                    (int(profile_id),),
                ).fetchall()
            else:
                rows = conn.execute(
                    "SELECT * FROM driving_trips ORDER BY trip_id DESC;"
                ).fetchall()
        return [dict(r) for r in rows]

    def delete_driving_trip(self, trip_id: int) -> bool:
        """Delete a driving trip (cascades to telemetry points and simulation runs)."""
        with self.connect() as conn:
            cur = conn.execute(
                "DELETE FROM driving_trips WHERE trip_id = ?;",
                (int(trip_id),),
            )
            return cur.rowcount > 0

    # ------------------------------------------------------------------
    # Table 3: trip_telemetry_points
    # ------------------------------------------------------------------

    def insert_telemetry_points(
        self,
        trip_id: int,
        points: Iterable[Dict[str, Any]],
    ) -> int:
        """Bulk-insert raw or interpolated telemetry points for a trip."""
        rows_to_insert = [
            (
                int(trip_id),
                float(p["time_sec"]),
                float(p["speed_kmh"]),
                None if p.get("acceleration_ms2") is None else float(p["acceleration_ms2"]),
                None if p.get("power_kw") is None else float(p["power_kw"]),
                int(p.get("is_interpolated", 0)),
            )
            for p in points
        ]
        if not rows_to_insert:
            return 0
        with self.connect() as conn:
            conn.executemany(
                """
                INSERT INTO trip_telemetry_points (
                    trip_id, time_sec, speed_kmh, acceleration_ms2, power_kw, is_interpolated
                ) VALUES (?, ?, ?, ?, ?, ?);
                """,
                rows_to_insert,
            )
        return len(rows_to_insert)

    def get_telemetry_points(
        self,
        trip_id: int,
        is_interpolated: Optional[int] = None,
    ) -> List[Dict[str, Any]]:
        """Fetch telemetry points ordered by time_sec."""
        with self.connect() as conn:
            if is_interpolated is not None:
                rows = conn.execute(
                    """
                    SELECT * FROM trip_telemetry_points
                    WHERE trip_id = ? AND is_interpolated = ?
                    ORDER BY time_sec ASC;
                    """,
                    (int(trip_id), int(is_interpolated)),
                ).fetchall()
            else:
                rows = conn.execute(
                    """
                    SELECT * FROM trip_telemetry_points
                    WHERE trip_id = ?
                    ORDER BY time_sec ASC;
                    """,
                    (int(trip_id),),
                ).fetchall()
        return [dict(r) for r in rows]

    # ------------------------------------------------------------------
    # Table 4: simulation_runs
    # ------------------------------------------------------------------

    def create_simulation_run(
        self,
        trip_id: int,
        interpolation_method: str,
        integration_method: str,
        ode_method: str,
        root_method: str,
        step_size_h: float,
        total_distance_km: float,
        total_energy_kwh: float,
        initial_soc_pct: float,
        final_soc_pct: float,
        depletion_time_sec: Optional[float],
        optimal_speed_kmh: float,
        max_range_km: float,
        propagated_error_pct: float,
    ) -> int:
        """Persist a completed simulation run for reproducibility and history comparison."""
        h_val = float(step_size_h)
        if not math.isfinite(h_val) or h_val <= 0.0:
            raise ValueError(f"step_size_h must be finite and > 0, got {step_size_h}.")
        with self.connect() as conn:
            cur = conn.execute(
                """
                INSERT INTO simulation_runs (
                    trip_id, interpolation_method, integration_method, ode_method,
                    root_method, step_size_h, total_distance_km, total_energy_kwh,
                    initial_soc_pct, final_soc_pct, depletion_time_sec,
                    optimal_speed_kmh, max_range_km, propagated_error_pct
                ) VALUES (?, ?, ?, ?, ?, ?, ?, ?, ?, ?, ?, ?, ?, ?);
                """,
                (
                    int(trip_id),
                    str(interpolation_method),
                    str(integration_method),
                    str(ode_method),
                    str(root_method),
                    float(step_size_h),
                    float(total_distance_km),
                    float(total_energy_kwh),
                    float(initial_soc_pct),
                    float(final_soc_pct),
                    None if depletion_time_sec is None else float(depletion_time_sec),
                    float(optimal_speed_kmh),
                    float(max_range_km),
                    float(propagated_error_pct),
                ),
            )
            return int(cur.lastrowid)

    def get_simulation_run(self, run_id: int) -> Optional[Dict[str, Any]]:
        """Fetch a simulation run by ID."""
        with self.connect() as conn:
            row = conn.execute(
                "SELECT * FROM simulation_runs WHERE run_id = ?;",
                (int(run_id),),
            ).fetchone()
        return _row_to_dict(row)

    def list_simulation_runs(
        self,
        trip_id: Optional[int] = None,
        profile_id: Optional[int] = None,
    ) -> List[Dict[str, Any]]:
        """List simulation runs with joined trip and EV profile names."""
        base_query = """
            SELECT r.*, t.trip_name, t.source_filename, t.profile_id, p.name AS profile_name
            FROM simulation_runs r
            JOIN driving_trips t ON r.trip_id = t.trip_id
            JOIN ev_profiles p ON t.profile_id = p.profile_id
        """
        clauses: List[str] = []
        params: List[Any] = []
        if trip_id is not None:
            clauses.append("r.trip_id = ?")
            params.append(int(trip_id))
        if profile_id is not None:
            clauses.append("t.profile_id = ?")
            params.append(int(profile_id))

        where_sql = f" WHERE {' AND '.join(clauses)}" if clauses else ""
        sql = f"{base_query}{where_sql} ORDER BY r.run_id DESC;"
        with self.connect() as conn:
            rows = conn.execute(sql, tuple(params)).fetchall()
        return [dict(r) for r in rows]

    def delete_simulation_run(self, run_id: int) -> bool:
        """Delete a single simulation run record."""
        with self.connect() as conn:
            cur = conn.execute(
                "DELETE FROM simulation_runs WHERE run_id = ?;",
                (int(run_id),),
            )
            return cur.rowcount > 0

    # ------------------------------------------------------------------
    # Table 5: battery_pack_configs
    # ------------------------------------------------------------------

    def create_battery_pack_config(
        self,
        profile_id: int,
        num_cells: int,
        lu_method: str,
        matrix_a: Sequence[Sequence[float]],
        vector_b: Sequence[float],
        solution_x: Sequence[float],
        determinant: float,
        residual_norm: float,
    ) -> int:
        """Save a solved multi-cell battery pack LU configuration."""
        method_clean = str(lu_method).strip().lower()
        if method_clean not in {"doolittle", "crout"}:
            raise ValueError(f"lu_method must be 'doolittle' or 'crout', got '{lu_method}'.")
        n = int(num_cells)
        if not (2 <= n <= 8):
            raise ValueError(f"num_cells must be between 2 and 8, got {n}.")

        with self.connect() as conn:
            cur = conn.execute(
                """
                INSERT INTO battery_pack_configs (
                    profile_id, num_cells, lu_method, matrix_a_json,
                    vector_b_json, solution_x_json, determinant, residual_norm
                ) VALUES (?, ?, ?, ?, ?, ?, ?, ?);
                """,
                (
                    int(profile_id),
                    n,
                    method_clean,
                    json.dumps([[float(v) for v in row] for row in matrix_a]),
                    json.dumps([float(v) for v in vector_b]),
                    json.dumps([float(v) for v in solution_x]),
                    float(determinant),
                    float(residual_norm),
                ),
            )
            return int(cur.lastrowid)

    def list_battery_pack_configs(self, profile_id: Optional[int] = None) -> List[Dict[str, Any]]:
        """List saved battery pack LU configurations with decoded JSON arrays."""
        with self.connect() as conn:
            if profile_id is not None:
                rows = conn.execute(
                    "SELECT * FROM battery_pack_configs WHERE profile_id = ? ORDER BY pack_id DESC;",
                    (int(profile_id),),
                ).fetchall()
            else:
                rows = conn.execute(
                    "SELECT * FROM battery_pack_configs ORDER BY pack_id DESC;"
                ).fetchall()
        results: List[Dict[str, Any]] = []
        for row in rows:
            d = dict(row)
            d["matrix_a"] = json.loads(d["matrix_a_json"])
            d["vector_b"] = json.loads(d["vector_b_json"])
            d["solution_x"] = json.loads(d["solution_x_json"])
            results.append(d)
        return results

    def delete_battery_pack_config(self, pack_id: int) -> bool:
        """Delete a battery pack configuration record."""
        with self.connect() as conn:
            cur = conn.execute(
                "DELETE FROM battery_pack_configs WHERE pack_id = ?;",
                (int(pack_id),),
            )
            return cur.rowcount > 0


def init_db(db_path: Union[str, Path] = DEFAULT_DB_PATH, seed_presets: bool = True) -> EcoRouteDB:
    """Convenience initializer creating and seeding the EcoRoute SQLite database."""
    db = EcoRouteDB(db_path=db_path, auto_init=False)
    db.init_db(seed_presets=seed_presets)
    return db
