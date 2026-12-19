"""End-to-end FastAPI backend verification tests (profiles, datasets, simulation, LU, exports)."""

from __future__ import annotations

import re
from pathlib import Path

import pytest
from fastapi.testclient import TestClient

from api.server import create_app


@pytest.fixture()
def client(tmp_path: Path) -> TestClient:
    app = create_app(db_path=tmp_path / "api_test.db")
    return TestClient(app)


def test_api_health_profiles_and_datasets(client: TestClient):
    h = client.get("/api/health")
    assert h.status_code == 200
    assert h.json()["profiles_count"] == 22

    p = client.get("/api/profiles")
    assert p.status_code == 200
    assert len(p.json()["profiles"]) == 22

    ds = client.get("/api/datasets")
    assert ds.status_code == 200
    assert len(ds.json()["datasets"]) == 3


def test_api_custom_profile_crud_and_preset_protection(client: TestClient):
    created = client.post(
        "/api/profiles",
        json={
            "name": "Polestar 2 Test",
            "battery_capacity_kwh": 78.0,
            "mass_kg": 2040.0,
            "drag_coeff": 0.278,
            "frontal_area_m2": 2.34,
            "rolling_resistance": 0.009,
            "drive_efficiency": 0.90,
            "regen_efficiency": 0.65,
            "ac_power_kw": 1.3,
        },
    )
    assert created.status_code == 201
    pid = created.json()["profile"]["profile_id"]

    # Preset deletion is blocked
    first_preset_id = client.get("/api/profiles").json()["profiles"][0]["profile_id"]
    assert client.delete(f"/api/profiles/{first_preset_id}").status_code == 400

    # Custom profile deletion succeeds
    assert client.delete(f"/api/profiles/{pid}").status_code == 200


def test_api_csv_upload_validation_and_simulation(client: TestClient):
    bad = client.post(
        "/api/datasets/upload",
        files={"file": ("bad.csv", b"time_sec,speed_kmh\n0,10\n5,20\n4,30\n9,40\n", "text/csv")},
    )
    assert bad.status_code == 400
    assert "strictly increasing" in bad.json()["detail"]

    good = client.post(
        "/api/datasets/upload",
        files={
            "file": (
                "custom_test.csv",
                b"time_sec,speed_kmh\n0,0\n4,32\n11,58\n20,64\n29,40\n36,0\n",
                "text/csv",
            )
        },
    )
    assert good.status_code == 201
    uid = good.json()["dataset"]["id"]

    sim = client.post(
        "/api/simulate",
        json={
            "dataset_id": uid,
            "include_runge": True,
            "include_ode_truncation": True,
            "include_sensitivity": True,
        },
    )
    assert sim.status_code == 200
    body = sim.json()
    assert body["overview"]["predicted_range_km"] > 50.0
    assert len(body["ode"]["summary_rows"]) == 5
    assert len(body["roots"]["empty_0"]["summary_rows"]) == 4
    assert body["optimization"]["optimal_speed_kmh"] > 15.0

    # Zero lab mentions across serialized API payload
    assert not re.search(r"\b(?:labs?\s*\d+|gsl-?321)\b", sim.text, re.IGNORECASE)


def test_api_lu_pack_custom_matrix_and_symbolic_calculus(client: TestClient):
    pack = client.post(
        "/api/lu/pack",
        json={
            "cell_voltages_v": [4.18, 4.06, 3.94, 4.10],
            "internal_resistances_ohm": [0.032, 0.04, 0.055, 0.036],
            "balancing_resistances_ohm": [2.0, 2.0, 2.0],
            "method": "doolittle",
            "label": "Test Pack",
        },
    )
    assert pack.status_code == 200
    assert pack.json()["lu"]["residual_norm"] < 1e-10

    pivoted = client.post(
        "/api/lu/custom",
        json={
            "matrix_a": [[0, 2, 1], [1, -2, -3], [-1, 1, 2]],
            "vector_b": [-8, 0, 3],
            "method": "doolittle_pivoted",
        },
    )
    assert pivoted.status_code == 200
    assert pivoted.json()["residual_norm"] < 1e-10

    singular = client.post(
        "/api/lu/custom",
        json={
            "matrix_a": [[1, 2, 3], [2, 4, 6], [1, 1, 1]],
            "vector_b": [6, 12, 3],
            "method": "doolittle_pivoted",
        },
    )
    assert singular.status_code == 400

    sym = client.post(
        "/api/calculus/symbolic",
        json={"expression": "x**3 - 3*x", "variable": "x", "a": -2, "b": 2, "target_value": 0},
    )
    assert sym.status_code == 200
    assert sym.json()["ivt"]["root_guaranteed"] is True


def test_api_runs_packs_persistence_and_exports(client: TestClient):
    saved = client.post("/api/runs/save", json={"dataset_id": "mixed_karachi_commute"})
    assert saved.status_code == 201
    run_id = saved.json()["run_id"]

    runs = client.get("/api/runs").json()["runs"]
    assert any(r["run_id"] == run_id for r in runs)
    assert client.delete(f"/api/runs/{run_id}").status_code == 200

    csv_resp = client.post("/api/export/csv", json={"dataset_id": "mixed_karachi_commute"})
    assert csv_resp.status_code == 200
    assert "time_sec,speed_kmh,acceleration_ms2" in csv_resp.text

    md_resp = client.post("/api/export/markdown", json={"dataset_id": "mixed_karachi_commute"})
    assert md_resp.status_code == 200
    assert "# EcoRoute — EV Battery & Range Simulation Report" in md_resp.text
    assert not re.search(r"\b(?:labs?\s*\d+|gsl-?321)\b", md_resp.text, re.IGNORECASE)
