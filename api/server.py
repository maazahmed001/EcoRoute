"""EcoRoute FastAPI backend wrapping the from-scratch numerical engine and SQLite store.

Exposes typed JSON endpoints for:
- EV vehicle profiles CRUD (22 built-in global & Pakistan presets + custom profiles)
- Irregular CSV drive-cycle catalog & strict file upload validation
- Full numerical simulation pipeline (resampling, differentiation, power physics,
  4-method integration, 5-solver SoC ODEs, 4-method depletion root-finders,
  Golden Section & SymPy EVT eco-speed optimization, sensor error propagation,
  discrete & symbolic EVT/IVT/MVT verification)
- Multi-cell Kirchhoff battery pack LU solver (Doolittle, Crout, partial pivoting)
- Saved simulation run & battery pack history + CSV/Markdown report exports
- Built React SPA static bundle serving from `web/dist`
"""

from __future__ import annotations

import math
import mimetypes
import os
import uuid
from dataclasses import asdict, is_dataclass
from pathlib import Path
from typing import Any, Dict, List, Literal, Optional, Sequence

from fastapi import FastAPI, File, HTTPException, Query, UploadFile
from fastapi.middleware.cors import CORSMiddleware
from fastapi.responses import FileResponse, PlainTextResponse
from fastapi.staticfiles import StaticFiles
from pydantic import BaseModel, Field

from database.db import DEFAULT_DB_PATH, EcoRouteDB
from ecoroute_core.calculus import (
    extreme_value_theorem,
    intermediate_value_theorem,
    mean_value_theorem,
)
from ecoroute_core.interpolation import (
    compare_windowed_vs_global,
    divided_difference_table,
    forward_difference_table,
)
from ecoroute_core.linalg_lu import SingularityError, lu_solve_system
from ecoroute_core.ode import step_size_truncation_study
from ecoroute_core.optimization import (
    build_speed_efficiency_curve,
    sweep_ac_sensitivity,
    sweep_headwind_sensitivity,
    sweep_payload_sensitivity,
)
from ecoroute_core.roots import bisection, fixed_point, newton_raphson
from physics.battery_pack import (
    PACK_SCENARIOS,
    make_pack_spec,
    solve_battery_pack,
)
from physics.ev_model import EVProfile, RuntimeModifiers
from services.csv_loader import (
    DEFAULT_DATA_DIR,
    SAMPLE_DATASET_CATALOG,
    TripDataset,
    load_drive_cycle_csv,
)
from services.pipeline import (
    SimulationConfig,
    export_markdown_report,
    export_telemetry_csv,
    run_full_simulation,
    save_simulation_to_db,
)

PROJECT_ROOT = Path(__file__).resolve().parent.parent
WEB_DIST_DIR = PROJECT_ROOT / "web" / "dist"
mimetypes.add_type("image/webp", ".webp")


# ---------------------------------------------------------------------------
# JSON Sanitization & Dataset Registry
# ---------------------------------------------------------------------------


def _clean_value(val: Any) -> Any:
    """Recursively convert dataclasses and non-finite floats into strict JSON-safe primitives."""
    if isinstance(val, float):
        return val if math.isfinite(val) else None
    if isinstance(val, (int, str, bool)) or val is None:
        return val
    if is_dataclass(val) and not isinstance(val, type):
        return _clean_value(asdict(val))
    if isinstance(val, dict):
        return {str(k): _clean_value(v) for k, v in val.items()}
    if isinstance(val, (list, tuple)):
        return [_clean_value(v) for v in val]
    return str(val)


def _infer_vehicle_segment(name: str, capacity_kwh: float) -> str:
    lower = name.lower()
    pakistan_tags = (
        "sealion",
        "deepal",
        "atto 3",
        "mg zs",
        "sakura",
        "gugo",
        "gigi",
        "honri",
        "rinco",
        "seres",
        "ora 03",
        "byd seal",
        "byd dolphin",
    )
    if any(tag in lower for tag in ("sakura", "gigi", "honri", "rinco")):
        return "Compact City EV"
    if any(tag in lower for tag in pakistan_tags):
        return "Regional EV"
    if capacity_kwh >= 85.0:
        return "Performance / Long-Range"
    if any(tag in lower for tag in ("model y", "ioniq", "ev6", "suv", "e-tron", "ix")):
        return "Electric SUV"
    return "Global Sedan / Hatch"


_UPLOADED_DATASETS: Dict[str, TripDataset] = {}


def _load_dataset_by_id(dataset_id: str) -> TripDataset:
    if dataset_id in _UPLOADED_DATASETS:
        return _UPLOADED_DATASETS[dataset_id]
    if dataset_id in SAMPLE_DATASET_CATALOG:
        meta = SAMPLE_DATASET_CATALOG[dataset_id]
        path = DEFAULT_DATA_DIR / meta["filename"]
        return load_drive_cycle_csv(path, trip_name=meta["label"], source_filename=meta["filename"])
    raise HTTPException(status_code=404, detail=f"Unknown drive cycle dataset '{dataset_id}'.")


def _load_profile_by_id_or_name(db: EcoRouteDB, profile_id: Optional[int], profile_name: Optional[str]) -> EVProfile:
    row: Optional[Dict[str, Any]] = None
    if profile_id is not None:
        row = db.get_ev_profile(profile_id)
    elif profile_name:
        row = db.get_ev_profile_by_name(profile_name)
    else:
        profiles = db.list_ev_profiles()
        row = profiles[0] if profiles else None

    if row is None:
        raise HTTPException(status_code=404, detail="Selected EV profile was not found.")
    return EVProfile.from_dict(row)


# ---------------------------------------------------------------------------
# Request Schemas
# ---------------------------------------------------------------------------


class CreateProfileRequest(BaseModel):
    name: str = Field(..., min_length=2, max_length=120)
    battery_capacity_kwh: float = Field(..., gt=5.0, le=250.0)
    mass_kg: float = Field(..., gt=400.0, le=5000.0)
    drag_coeff: float = Field(..., gt=0.1, le=1.2)
    frontal_area_m2: float = Field(..., gt=0.8, le=8.0)
    rolling_resistance: float = Field(..., gt=0.002, le=0.05)
    drive_efficiency: float = Field(..., gt=0.3, le=0.99)
    regen_efficiency: float = Field(..., ge=0.0, le=0.95)
    ac_power_kw: float = Field(..., ge=0.0, le=10.0)


class SimulationRequest(BaseModel):
    profile_id: Optional[int] = None
    profile_name: Optional[str] = None
    dataset_id: str = "mixed_karachi_commute"
    initial_soc_pct: float = Field(85.0, ge=5.0, le=100.0)
    ac_power_kw: Optional[float] = Field(None, ge=0.0, le=8.0)
    payload_kg: float = Field(75.0, ge=0.0, le=800.0)
    headwind_kmh: float = Field(0.0, ge=-50.0, le=80.0)
    road_grade_pct: float = Field(0.0, ge=-15.0, le=15.0)
    dt_resample: float = Field(1.0, ge=0.25, le=10.0)
    interp_method: Literal["divided_diff", "lagrange"] = "divided_diff"
    interp_window: Optional[int] = Field(4, ge=2, le=12)
    diff_order: int = Field(3, ge=1, le=4)
    integration_method: Literal["trapezoidal", "simpson_1_3", "simpson_3_8", "trapezoidal_unequal"] = "simpson_1_3"
    ode_method: Literal["euler", "improved_euler", "rk2", "rk3", "rk4"] = "rk4"
    ode_step_h: float = Field(5.0, ge=0.5, le=60.0)
    soc_voltage_sag_coeff: float = Field(0.0, ge=0.0, le=0.25)
    root_tol: float = Field(1e-6, gt=1e-12, le=1e-2)
    opt_v_min_kmh: float = Field(15.0, ge=5.0, le=100.0)
    opt_v_max_kmh: float = Field(160.0, ge=60.0, le=250.0)
    dv_kmh: float = Field(1.0, ge=0.0, le=15.0)
    dV_volt: float = Field(2.5, ge=0.0, le=50.0)
    dE_kwh: float = Field(0.5, ge=0.0, le=10.0)
    pack_voltage_v: float = Field(350.0, ge=48.0, le=1000.0)
    include_runge: bool = True
    include_ode_truncation: bool = False
    include_sensitivity: bool = False


class BatteryPackRequest(BaseModel):
    cell_voltages_v: List[float] = Field(..., min_length=2, max_length=8)
    internal_resistances_ohm: List[float] = Field(..., min_length=2, max_length=8)
    balancing_resistances_ohm: List[float] = Field(..., min_length=1, max_length=7)
    method: Literal["doolittle", "crout"] = "doolittle"
    label: str = "Custom EV Pack"


class CustomLURequest(BaseModel):
    matrix_a: List[List[float]] = Field(..., min_length=2, max_length=8)
    vector_b: List[float] = Field(..., min_length=2, max_length=8)
    method: Literal["doolittle", "crout", "doolittle_pivoted", "crout_pivoted"] = "doolittle_pivoted"


class SymbolicCalculusRequest(BaseModel):
    expression: str = Field(..., min_length=1, max_length=200)
    variable: str = Field("x", min_length=1, max_length=4)
    a: float
    b: float
    target_value: Optional[float] = 0.0


class SavePackRequest(BaseModel):
    profile_id: Optional[int] = None
    pack_name: str = Field(..., min_length=2, max_length=120)
    cell_voltages_v: List[float] = Field(..., min_length=2, max_length=8)
    internal_resistances_ohm: List[float] = Field(..., min_length=2, max_length=8)
    balancing_resistances_ohm: List[float] = Field(..., min_length=1, max_length=7)
    lu_method: Literal["doolittle", "crout"] = "doolittle"


# ---------------------------------------------------------------------------
# FastAPI App Factory
# ---------------------------------------------------------------------------


def create_app(db_path: Optional[Path] = None) -> FastAPI:
    app = FastAPI(
        title="EcoRoute EV Telemetry & Range Intelligence API",
        version="2.0.0",
        description="Precision numerical simulation engine for electric vehicle battery range, power, and pack balancing.",
    )

    default_origins = [
        "http://localhost:5173",
        "http://127.0.0.1:5173",
        "http://localhost:8000",
        "http://127.0.0.1:8000",
    ]
    extra_origins = [
        o.strip()
        for o in os.environ.get("ALLOWED_ORIGINS", "").split(",")
        if o.strip()
    ]
    app.add_middleware(
        CORSMiddleware,
        allow_origins=default_origins + extra_origins,
        allow_origin_regex=r"^https://([a-z0-9-]+\.)*(amplifyapp\.com|vercel\.app)$",
        allow_credentials=True,
        allow_methods=["*"],
        allow_headers=["*"],
    )

    if db_path is not None:
        resolved_db_path = db_path
    elif os.environ.get("ECOROUTE_DB_PATH"):
        resolved_db_path = Path(os.environ["ECOROUTE_DB_PATH"])
    elif os.environ.get("VERCEL"):
        resolved_db_path = Path("/tmp/ecoroute.db")
    else:
        resolved_db_path = DEFAULT_DB_PATH
    db = EcoRouteDB(db_path=resolved_db_path, auto_init=True)

    def _run_simulation_from_req(req: SimulationRequest):
        profile = _load_profile_by_id_or_name(db, req.profile_id, req.profile_name)
        dataset = _load_dataset_by_id(req.dataset_id)
        modifiers = RuntimeModifiers(
            payload_kg=req.payload_kg,
            ac_power_kw=req.ac_power_kw,
            headwind_kmh=req.headwind_kmh,
            grade_pct=req.road_grade_pct,
        )
        config = SimulationConfig(
            initial_soc_pct=req.initial_soc_pct,
            dt_resample=req.dt_resample,
            interp_method=req.interp_method,
            interp_window=req.interp_window,
            diff_order=req.diff_order,
            integration_method=req.integration_method,
            ode_method=req.ode_method,
            ode_step_h=req.ode_step_h,
            soc_voltage_sag_coeff=req.soc_voltage_sag_coeff,
            root_tol=req.root_tol,
            opt_v_min_kmh=req.opt_v_min_kmh,
            opt_v_max_kmh=req.opt_v_max_kmh,
            dv_kmh=req.dv_kmh,
            dV_volt=req.dV_volt,
            dE_kwh=req.dE_kwh,
            pack_voltage_v=req.pack_voltage_v,
        )
        try:
            report = run_full_simulation(profile=profile, dataset=dataset, modifiers=modifiers, config=config)
        except ValueError as exc:
            raise HTTPException(status_code=400, detail=str(exc)) from exc
        return profile, dataset, modifiers, config, report

    # ---- Health ----

    @app.get("/api/health")
    def health() -> Dict[str, Any]:
        profiles = db.list_ev_profiles()
        return {
            "status": "ok",
            "profiles_count": len(profiles),
            "sample_datasets": len(SAMPLE_DATASET_CATALOG),
            "frontend_built": (WEB_DIST_DIR / "index.html").exists(),
        }

    # ---- Profiles CRUD ----

    @app.get("/api/profiles")
    def list_profiles() -> Dict[str, Any]:
        rows = db.list_ev_profiles()
        enriched = [
            {
                **r,
                "is_preset": bool(r.get("is_preset")),
                "segment": _infer_vehicle_segment(r["name"], float(r["battery_capacity_kwh"])),
            }
            for r in rows
        ]
        return {"profiles": enriched}

    @app.post("/api/profiles", status_code=201)
    def create_profile(req: CreateProfileRequest) -> Dict[str, Any]:
        try:
            profile_id = db.create_ev_profile(
                name=req.name.strip(),
                battery_capacity_kwh=req.battery_capacity_kwh,
                mass_kg=req.mass_kg,
                drag_coeff=req.drag_coeff,
                frontal_area_m2=req.frontal_area_m2,
                rolling_resistance=req.rolling_resistance,
                drive_efficiency=req.drive_efficiency,
                regen_efficiency=req.regen_efficiency,
                ac_power_kw=req.ac_power_kw,
            )
        except Exception as exc:
            raise HTTPException(status_code=400, detail=str(exc)) from exc
        row = db.get_ev_profile(profile_id)
        return {
            "profile": {
                **row,
                "is_preset": bool(row.get("is_preset")),
                "segment": _infer_vehicle_segment(row["name"], float(row["battery_capacity_kwh"])),
            }
        }

    @app.delete("/api/profiles/{profile_id}")
    def delete_profile(profile_id: int) -> Dict[str, Any]:
        row = db.get_ev_profile(profile_id)
        if row is None:
            raise HTTPException(status_code=404, detail="Profile not found.")
        if row.get("is_preset"):
            raise HTTPException(status_code=400, detail="Built-in vehicle presets cannot be deleted.")
        db.delete_ev_profile(profile_id)
        return {"deleted": True, "profile_id": profile_id}

    # ---- Datasets Catalog & CSV Upload ----

    @app.get("/api/datasets")
    def list_datasets() -> Dict[str, Any]:
        items: List[Dict[str, Any]] = []
        for key, meta in SAMPLE_DATASET_CATALOG.items():
            ds = _load_dataset_by_id(key)
            items.append(
                {
                    "id": key,
                    "label": meta["label"],
                    "short_label": {
                        "mixed_karachi_commute": "Karachi Mixed",
                        "urban_stop_and_go": "Urban",
                        "highway_cruise": "Highway",
                    }.get(key, meta["label"]),
                    "description": meta["description"],
                    "filename": meta["filename"],
                    "is_custom": False,
                    "raw_point_count": ds.raw_point_count,
                    "duration_sec": ds.duration_sec,
                    "min_gap_sec": ds.min_gap_sec,
                    "max_gap_sec": ds.max_gap_sec,
                    "mean_gap_sec": ds.mean_gap_sec,
                    "is_uniform": ds.is_uniform,
                }
            )
        for uid, ds in _UPLOADED_DATASETS.items():
            items.append(
                {
                    "id": uid,
                    "label": ds.trip_name,
                    "short_label": ds.trip_name[:22],
                    "description": f"Uploaded telemetry file ({ds.source_filename})",
                    "filename": ds.source_filename,
                    "is_custom": True,
                    "raw_point_count": ds.raw_point_count,
                    "duration_sec": ds.duration_sec,
                    "min_gap_sec": ds.min_gap_sec,
                    "max_gap_sec": ds.max_gap_sec,
                    "mean_gap_sec": ds.mean_gap_sec,
                    "is_uniform": ds.is_uniform,
                }
            )
        return {"datasets": items}

    @app.post("/api/datasets/upload", status_code=201)
    async def upload_dataset(file: UploadFile = File(...)) -> Dict[str, Any]:
        raw = await file.read()
        fname = file.filename or "uploaded_drive_cycle.csv"
        trip_name = Path(fname).stem.replace("_", " ").strip().title() or "Uploaded Drive Cycle"
        try:
            ds = load_drive_cycle_csv(raw, trip_name=trip_name, source_filename=fname)
        except ValueError as exc:
            raise HTTPException(status_code=400, detail=str(exc)) from exc

        uid = f"upload_{uuid.uuid4().hex[:8]}"
        _UPLOADED_DATASETS[uid] = ds
        return {
            "dataset": {
                "id": uid,
                "label": ds.trip_name,
                "short_label": ds.trip_name[:22],
                "description": f"Uploaded telemetry file ({ds.source_filename})",
                "filename": ds.source_filename,
                "is_custom": True,
                "raw_point_count": ds.raw_point_count,
                "duration_sec": ds.duration_sec,
                "min_gap_sec": ds.min_gap_sec,
                "max_gap_sec": ds.max_gap_sec,
                "mean_gap_sec": ds.mean_gap_sec,
                "is_uniform": ds.is_uniform,
            }
        }

    # ---- Full Numerical Simulation ----

    @app.post("/api/simulate")
    def simulate(req: SimulationRequest) -> Dict[str, Any]:
        profile, dataset, modifiers, config, report = _run_simulation_from_req(req)

        # Energy attribution components (kWh over cycle via trapezoidal integration)
        t_u = report.t_uniform
        def _trap_kwh(p_series: Sequence[float]) -> float:
            tot = 0.0
            for i in range(len(t_u) - 1):
                dt_s = t_u[i + 1] - t_u[i]
                tot += 0.5 * (p_series[i] + p_series[i + 1]) * dt_s / 3600.0
            return tot

        aero_kwh = max(0.0, _trap_kwh(report.power.p_aero_kw))
        roll_kwh = max(0.0, _trap_kwh(report.power.p_roll_kw))
        ac_kwh = max(0.0, _trap_kwh(report.power.p_ac_kw))
        inertia_pos_kwh = max(0.0, _trap_kwh([max(0.0, p) for p in report.power.p_inertia_kw]))
        regen_kwh = max(0.0, _trap_kwh([-p for p in report.power.p_regen_kw]))
        denom = max(aero_kwh + roll_kwh + ac_kwh + inertia_pos_kwh, 1e-9)

        # Difference tables (compact preview of first 8 raw nodes & 8 uniform nodes)
        raw_preview_n = min(8, len(dataset.time_sec))
        dd_table = divided_difference_table(
            dataset.time_sec[:raw_preview_n], dataset.speed_kmh[:raw_preview_n]
        )
        uni_preview_n = min(8, len(report.t_uniform))
        fwd_table = forward_difference_table(report.v_uniform_kmh[:uni_preview_n])

        runge_data = None
        if req.include_runge:
            try:
                runge_data = compare_windowed_vs_global(
                    dataset.time_sec,
                    dataset.speed_kmh,
                    dt=max(1.0, config.dt_resample),
                    method=config.interp_method,
                    window=config.interp_window or 4,
                    max_global_nodes=14,
                )
            except Exception:
                runge_data = None

        ode_trunc = None
        if req.include_ode_truncation:
            ode_trunc = step_size_truncation_study(
                t_grid=report.power.t,
                p_batt_kw=report.power.p_batt_kw,
                battery_capacity_kwh=profile.battery_capacity_kwh,
                initial_soc_pct=config.initial_soc_pct,
                step_sizes=(1.0, 2.0, 5.0, 10.0, 20.0),
                soc_voltage_sag_coeff=max(0.05, config.soc_voltage_sag_coeff),
            )

        speed_curve = build_speed_efficiency_curve(
            profile=profile,
            v_min_kmh=config.opt_v_min_kmh,
            v_max_kmh=config.opt_v_max_kmh,
            num_points=80,
            modifiers=modifiers,
        )
        sensitivity = None
        if req.include_sensitivity:
            sensitivity = {
                "ac": sweep_ac_sensitivity(
                    profile,
                    v_min_kmh=config.opt_v_min_kmh,
                    v_max_kmh=config.opt_v_max_kmh,
                    base_modifiers=modifiers,
                ),
                "headwind": sweep_headwind_sensitivity(
                    profile,
                    v_min_kmh=config.opt_v_min_kmh,
                    v_max_kmh=config.opt_v_max_kmh,
                    base_modifiers=modifiers,
                ),
                "payload": sweep_payload_sensitivity(
                    profile,
                    v_min_kmh=config.opt_v_min_kmh,
                    v_max_kmh=config.opt_v_max_kmh,
                    base_modifiers=modifiers,
                ),
            }

        # Serialize root-finder detailed iteration logs cleanly
        def _pack_roots(r_bundle: Dict[str, Any]) -> Dict[str, Any]:
            detailed = {}
            for key, res in r_bundle.get("results", {}).items():
                detailed[key] = {
                    "method": res.method,
                    "root": res.root,
                    "f_root": res.f_root,
                    "iterations": res.iterations,
                    "converged": res.converged,
                    "message": res.message,
                    "warning": res.warning,
                    "history": res.history[:40],
                }
            converged_roots = [
                float(res.root)
                for res in r_bundle.get("results", {}).values()
                if res.converged and res.root is not None and math.isfinite(float(res.root))
            ]
            spread_sec = (
                (max(converged_roots) - min(converged_roots))
                if len(converged_roots) >= 2
                else r_bundle.get("max_root_spread_sec")
            )
            return {
                "target_soc": r_bundle.get("target_soc"),
                "bracket": r_bundle.get("bracket"),
                "consensus_time_sec": r_bundle.get("consensus_time_sec"),
                "consensus_range_km": r_bundle.get("consensus_range_km"),
                "max_root_spread_sec": spread_sec,
                "summary_rows": r_bundle.get("summary_rows", []),
                "methods": detailed,
            }

        # Serialize ODE trajectories cleanly (downsampled gently only if huge)
        ode_series = {}
        for key, res in report.ode_benchmark["results"].items():
            ode_series[key] = {
                "method": res.method,
                "step_h": res.step_h,
                "num_steps": res.num_steps,
                "t": res.t,
                "y": res.y,
                "order": res.metadata.get("order"),
            }
        ref_ode = report.ode_benchmark["reference"]
        stride = max(1, len(ref_ode.t) // 180)
        ode_reference = {
            "step_h": ref_ode.step_h,
            "t": ref_ode.t[::stride],
            "y": ref_ode.y[::stride],
        }

        payload = {
            "meta": {
                "profile": {
                    **profile.to_dict(),
                    "segment": _infer_vehicle_segment(profile.name, profile.battery_capacity_kwh),
                },
                "dataset": {
                    "id": req.dataset_id,
                    "trip_name": dataset.trip_name,
                    "source_filename": dataset.source_filename,
                    "raw_point_count": dataset.raw_point_count,
                    "uniform_point_count": len(report.t_uniform),
                    "duration_sec": dataset.duration_sec,
                    "min_gap_sec": dataset.min_gap_sec,
                    "max_gap_sec": dataset.max_gap_sec,
                    "mean_gap_sec": dataset.mean_gap_sec,
                },
                "effective_mass_kg": report.power.effective_mass_kg,
                "effective_ac_kw": report.power.effective_ac_kw,
                "initial_soc_pct": config.initial_soc_pct,
                "elapsed_ms": report.elapsed_total_sec * 1000.0,
                "stage_timings_ms": report.stage_timings_ms,
            },
            "overview": {
                "predicted_range_km": report.projected_remaining_range_km,
                "depletion_time_sec": report.projected_depletion_sec,
                "reserve_15_range_km": report.roots_reserve_15.get("consensus_range_km"),
                "reserve_15_time_sec": report.roots_reserve_15.get("consensus_time_sec"),
                "cycle_distance_km": report.primary_integration["distance_km"],
                "cycle_net_kwh": report.primary_integration["net_energy_kwh"],
                "cycle_regen_kwh": report.primary_integration["regen_energy_kwh"],
                "cycle_wh_per_km": report.primary_integration["wh_per_km"],
                "braking_recovery_pct": report.power.braking_recovery_pct,
                "final_soc_pct": report.primary_ode.y[-1],
                "optimal_speed_kmh": report.optimization["optimal_speed_kmh"],
                "min_wh_per_km": report.optimization["min_wh_per_km"],
                "max_steady_range_km": report.optimization["max_range_km"],
                "peak_power_kw": report.power.peak_traction_kw,
                "peak_regen_kw": report.power.peak_regen_kw,
                "energy_attribution": {
                    "aero_kwh": aero_kwh,
                    "roll_kwh": roll_kwh,
                    "inertia_kwh": inertia_pos_kwh,
                    "ac_kwh": ac_kwh,
                    "regen_kwh": regen_kwh,
                    "aero_pct": (aero_kwh / denom) * 100.0,
                    "roll_pct": (roll_kwh / denom) * 100.0,
                    "inertia_pct": (inertia_pos_kwh / denom) * 100.0,
                    "ac_pct": (ac_kwh / denom) * 100.0,
                },
            },
            "telemetry": {
                "raw_t": dataset.time_sec,
                "raw_v": dataset.speed_kmh,
                "t": report.t_uniform,
                "speed_kmh": report.v_uniform_kmh,
                "accel_ms2": report.differentiation.values,
                "accel_events": report.differentiation.metadata,
                "diff_order": config.diff_order,
                "interp_method": config.interp_method,
                "interp_window": config.interp_window,
                "divided_diff_preview": {
                    "t": dataset.time_sec[:raw_preview_n],
                    "v": dataset.speed_kmh[:raw_preview_n],
                    "table": dd_table,
                },
                "forward_diff_preview": {
                    "t": report.t_uniform[:uni_preview_n],
                    "v": report.v_uniform_kmh[:uni_preview_n],
                    "table": fwd_table,
                },
                "runge": runge_data,
            },
            "power": {
                "t": report.power.t,
                "speed_kmh": report.power.speed_kmh,
                "p_aero_kw": report.power.p_aero_kw,
                "p_roll_kw": report.power.p_roll_kw,
                "p_inertia_kw": report.power.p_inertia_kw,
                "p_regen_kw": report.power.p_regen_kw,
                "p_ac_kw": report.power.p_ac_kw,
                "p_batt_kw": report.power.p_batt_kw,
                "soc_pct": report.soc_on_uniform_grid,
                "integration_comparison": report.integration_comparison,
                "primary_integration": report.primary_integration,
            },
            "ode": {
                "step_h": report.ode_benchmark["step_h"],
                "reference_h": report.ode_benchmark["reference_h"],
                "summary_rows": report.ode_benchmark["summary_rows"],
                "trajectories": ode_series,
                "reference": ode_reference,
                "truncation_study": ode_trunc,
            },
            "roots": {
                "empty_0": _pack_roots(report.roots_empty),
                "reserve_15": _pack_roots(report.roots_reserve_15),
            },
            "optimization": {
                "optimal_speed_kmh": report.optimization["optimal_speed_kmh"],
                "min_wh_per_km": report.optimization["min_wh_per_km"],
                "max_range_km": report.optimization["max_range_km"],
                "iterations": report.optimization["min_wh_result"].iterations,
                "converged": report.optimization["min_wh_result"].converged,
                "abs_diff_vs_evt_kmh": report.optimization.get("abs_diff_vs_evt_kmh"),
                "speed_agreement_kmh": report.optimization.get("speed_agreement_kmh"),
                "history": report.optimization["min_wh_result"].history[:45],
                "evt_verification": report.optimization.get("evt_verification"),
                "curve": speed_curve,
                "sensitivity": sensitivity,
            },
            "errors_calculus": {
                "range_uncertainty": report.range_uncertainty,
                "evt_power": report.evt_power,
                "evt_speed": report.evt_speed,
                "mvt_accel": report.mvt_accel,
            },
        }
        return _clean_value(payload)

    # ---- Root-Finding Edge-Case Diagnostics ----

    @app.get("/api/roots/edge-cases")
    def root_edge_cases() -> Dict[str, Any]:
        same_sign = bisection(lambda x: x * x + 2.0, a=0.0, b=4.0, tol=1e-6)
        zero_deriv = newton_raphson(lambda x: x * x - 1.0, x0=0.0, df=lambda x: 2.0 * x, tol=1e-6)
        non_contractive = fixed_point(lambda x: 2.5 * x - 1.0, x0=1.2, tol=1e-6, max_iter=20)
        return _clean_value(
            {
                "cases": [
                    {
                        "id": "same_sign_bracket",
                        "title": "Same-Sign Bracket Rejection (Bisection)",
                        "expression": "f(x) = x^2 + 2 on [0, 4]",
                        "converged": same_sign.converged,
                        "iterations": same_sign.iterations,
                        "message": same_sign.message,
                        "warning": same_sign.warning,
                    },
                    {
                        "id": "zero_derivative",
                        "title": "Zero-Derivative Guard (Newton-Raphson)",
                        "expression": "f(x) = x^2 - 1 starting at x0 = 0",
                        "converged": zero_deriv.converged,
                        "iterations": zero_deriv.iterations,
                        "message": zero_deriv.message,
                        "warning": zero_deriv.warning,
                    },
                    {
                        "id": "non_contractive",
                        "title": "Non-Contractive Divergence Guard (Fixed-Point)",
                        "expression": "g(x) = 2.5x - 1 (|g'(x)| = 2.5 >= 1)",
                        "converged": non_contractive.converged,
                        "iterations": non_contractive.iterations,
                        "message": non_contractive.message,
                        "warning": non_contractive.warning,
                    },
                ]
            }
        )

    # ---- Symbolic Calculus Theorem Verifier (EVT, IVT, MVT) ----

    @app.post("/api/calculus/symbolic")
    def verify_symbolic_calculus(req: SymbolicCalculusRequest) -> Dict[str, Any]:
        if req.a >= req.b:
            raise HTTPException(status_code=400, detail="Interval lower bound a must be strictly less than b.")
        try:
            import sympy as sp
            from ecoroute_core.calculus import _parse_sympy_expr

            sym, parsed = _parse_sympy_expr(req.expression, var=req.variable)
            f_num = sp.lambdify(sym, parsed, modules=["math"])
            evt = extreme_value_theorem(req.expression, req.a, req.b, var=req.variable)
            ivt = intermediate_value_theorem(
                lambda x: float(f_num(x)), req.a, req.b, target=req.target_value or 0.0
            )
            mvt = mean_value_theorem(req.expression, req.a, req.b, var=req.variable)
        except Exception as exc:
            raise HTTPException(status_code=400, detail=f"Symbolic verification failed: {exc}") from exc
        return _clean_value({"evt": evt, "ivt": ivt, "mvt": mvt})

    # ---- Multi-Cell Battery Pack LU Solver ----

    @app.get("/api/lu/scenarios")
    def lu_scenarios() -> Dict[str, Any]:
        return {
            "scenarios": [
                {"id": k, **v}
                for k, v in PACK_SCENARIOS.items()
            ]
        }

    @app.post("/api/lu/pack")
    def solve_lu_pack(req: BatteryPackRequest) -> Dict[str, Any]:
        try:
            spec = make_pack_spec(
                cell_voltages_v=req.cell_voltages_v,
                internal_resistances_ohm=req.internal_resistances_ohm,
                balancing_resistances_ohm=req.balancing_resistances_ohm,
                label=req.label,
            )
            sol = solve_battery_pack(spec, method=req.method, compute_inverse=True)
            other_method = "crout" if req.method == "doolittle" else "doolittle"
            alt = solve_battery_pack(spec, method=other_method, compute_inverse=False)
        except (ValueError, SingularityError) as exc:
            raise HTTPException(status_code=400, detail=str(exc)) from exc

        cross_diff = max(abs(a - b) for a, b in zip(sol.node_voltages_v, alt.node_voltages_v))
        return _clean_value(
            {
                "label": spec.label,
                "num_cells": spec.num_cells,
                "method": req.method,
                "cell_voltages_v": list(spec.cell_voltages_v),
                "internal_resistances_ohm": list(spec.internal_resistances_ohm),
                "balancing_resistances_ohm": list(spec.balancing_resistances_ohm),
                "conductance_matrix_g": sol.conductance_matrix_g,
                "source_vector_i": sol.source_vector_i,
                "node_voltages_v": sol.node_voltages_v,
                "balancing_currents_a": sol.balancing_currents_a,
                "balancing_power_w": sol.balancing_power_w,
                "cell_currents_a": sol.cell_currents_a,
                "internal_power_loss_w": sol.internal_power_loss_w,
                "total_balancing_power_w": sol.total_balancing_power_w,
                "total_internal_loss_w": sol.total_internal_loss_w,
                "total_thermal_loss_w": sol.total_thermal_loss_w,
                "ocv_spread_v": sol.ocv_spread_v,
                "node_voltage_spread_v": sol.node_voltage_spread_v,
                "is_diagonally_dominant": sol.is_diagonally_dominant,
                "cross_method_max_diff_v": cross_diff,
                "kcl_sum_cell_currents_a": sol.metadata.get("kcl_sum_cell_currents_a", 0.0),
                "lu": {
                    "L": sol.lu_result.L,
                    "U": sol.lu_result.U,
                    "A_inv": sol.lu_result.inverse,
                    "determinant": sol.lu_result.determinant,
                    "residual_norm": sol.lu_result.residual_norm,
                    "lu_error_norm": sol.lu_result.metadata.get("reconstruction_error"),
                    "inverse_error_norm": sol.lu_result.metadata.get("inverse_residual_norm"),
                },
            }
        )

    @app.post("/api/lu/custom")
    def solve_lu_custom(req: CustomLURequest) -> Dict[str, Any]:
        n = len(req.matrix_a)
        if any(len(row) != n for row in req.matrix_a) or len(req.vector_b) != n:
            raise HTTPException(status_code=400, detail="Matrix A must be square (n x n) and match vector b length.")
        base_method = "crout" if req.method.startswith("crout") else "doolittle"
        use_pivot = req.method.endswith("_pivoted")
        try:
            res = lu_solve_system(
                req.matrix_a,
                req.vector_b,
                method=base_method,
                compute_inverse=True,
                partial_pivoting=use_pivot,
            )
        except (ValueError, SingularityError) as exc:
            raise HTTPException(status_code=400, detail=str(exc)) from exc
        return _clean_value(
            {
                "method": res.method,
                "x": res.x,
                "y": res.metadata.get("y"),
                "L": res.L,
                "U": res.U,
                "permutation": list(res.permutation) if res.permutation is not None else None,
                "A_inv": res.inverse,
                "determinant": res.determinant,
                "residual_norm": res.residual_norm,
                "lu_error_norm": res.metadata.get("reconstruction_error"),
                "inverse_error_norm": res.metadata.get("inverse_residual_norm"),
            }
        )

    # ---- Simulation History & Pack Persistence ----

    @app.get("/api/runs")
    def list_runs(limit: int = Query(50, ge=1, le=200)) -> Dict[str, Any]:
        return _clean_value({"runs": db.list_simulation_runs()[:limit]})

    @app.post("/api/runs/save", status_code=201)
    def save_run(req: SimulationRequest) -> Dict[str, Any]:
        _, _, _, _, report = _run_simulation_from_req(req)
        trip_id, run_id = save_simulation_to_db(db, report)
        saved = db.get_simulation_run(run_id)
        return _clean_value({"trip_id": trip_id, "run_id": run_id, "run": saved})

    @app.delete("/api/runs/{run_id}")
    def delete_run(run_id: int) -> Dict[str, Any]:
        deleted = db.delete_simulation_run(run_id)
        if not deleted:
            raise HTTPException(status_code=404, detail="Simulation run not found.")
        return {"deleted": True, "run_id": run_id}

    @app.get("/api/packs")
    def list_packs() -> Dict[str, Any]:
        return _clean_value({"packs": db.list_battery_pack_configs()})

    @app.post("/api/packs/save", status_code=201)
    def save_pack(req: SavePackRequest) -> Dict[str, Any]:
        try:
            spec = make_pack_spec(
                cell_voltages_v=req.cell_voltages_v,
                internal_resistances_ohm=req.internal_resistances_ohm,
                balancing_resistances_ohm=req.balancing_resistances_ohm,
                label=req.pack_name,
            )
            sol = solve_battery_pack(spec, method=req.lu_method, compute_inverse=False)
            pack_id = db.create_battery_pack_config(
                profile_id=req.profile_id,
                pack_name=req.pack_name.strip(),
                num_cells=spec.num_cells,
                cell_voltages_v=list(spec.cell_voltages_v),
                internal_resistances_ohm=list(spec.internal_resistances_ohm),
                balancing_resistances_ohm=list(spec.balancing_resistances_ohm),
                lu_method=req.lu_method,
                solved_node_voltages_v=sol.node_voltages_v,
                residual_norm=sol.lu_result.residual_norm,
            )
        except Exception as exc:
            raise HTTPException(status_code=400, detail=str(exc)) from exc
        return _clean_value({"pack_id": pack_id, "packs": db.list_battery_pack_configs()})

    @app.delete("/api/packs/{pack_id}")
    def delete_pack(pack_id: int) -> Dict[str, Any]:
        deleted = db.delete_battery_pack_config(pack_id)
        if not deleted:
            raise HTTPException(status_code=404, detail="Battery pack configuration not found.")
        return {"deleted": True, "pack_id": pack_id}

    # ---- CSV & Markdown Exports ----

    @app.post("/api/export/csv")
    def export_csv(req: SimulationRequest) -> PlainTextResponse:
        profile, dataset, _, _, report = _run_simulation_from_req(req)
        csv_text = export_telemetry_csv(report)
        safe_name = f"ecoroute_{profile.name.lower().replace(' ', '_')}_{req.dataset_id}.csv"
        return PlainTextResponse(
            content=csv_text,
            media_type="text/csv; charset=utf-8",
            headers={"Content-Disposition": f'attachment; filename="{safe_name}"'},
        )

    @app.post("/api/export/markdown")
    def export_markdown(req: SimulationRequest) -> PlainTextResponse:
        profile, _, _, _, report = _run_simulation_from_req(req)
        md_text = export_markdown_report(report)
        safe_name = f"ecoroute_report_{profile.name.lower().replace(' ', '_')}.md"
        return PlainTextResponse(
            content=md_text,
            media_type="text/markdown; charset=utf-8",
            headers={"Content-Disposition": f'attachment; filename="{safe_name}"'},
        )

    # ---- Static React SPA Serving (Production Single-Process Mode) ----

    if WEB_DIST_DIR.exists() and (WEB_DIST_DIR / "index.html").exists():
        assets_dir = WEB_DIST_DIR / "assets"
        if assets_dir.exists():
            app.mount("/assets", StaticFiles(directory=str(assets_dir)), name="assets")

        @app.get("/{full_path:path}")
        def serve_spa(full_path: str):
            candidate = WEB_DIST_DIR / full_path
            if full_path and candidate.exists() and candidate.is_file():
                return FileResponse(str(candidate))
            return FileResponse(str(WEB_DIST_DIR / "index.html"))

    return app


app = create_app()
