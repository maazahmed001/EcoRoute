# BAHRIA UNIVERSITY, (Karachi Campus)
**Department of Software Engineering**

## PROJECT PROPOSAL

| Field | Details |
| :--- | :--- |
| **Course Title:** | Numerical Analysis |
| **Course Code:** | GSL-321 *(update to SEN-xxx if required by your template)* |
| **Course Instructor:** | Engr. Adnan Ur Rehman |
| **Class:** | BSE-7(A) |
| **Lab Instructor:** | Engr. Hashim Raza |
| **Name:** | Maaz Ahmed |
| **Date:** | 25/11/2026 |

---

### PROJECT TITLE:
**EcoRoute — Electric Vehicle (EV) Battery & Range Predictor**

---

### GROUP MEMBERS LIST WITH ENROLLMENT NO:
1. **Maaz Ahmed** — `02-131232-109`
2. **Hamza Tanveer** — `02-131232-122`
3. **Omer Siddiqui** — `02-131232-067`

---

### PROJECT SCOPE:
**EcoRoute** is a web-based Electric Vehicle (EV) telemetry analysis, battery State-of-Charge (SoC) simulation, and eco-driving optimization system built using foundational Numerical Analysis algorithms implemented from scratch in Python.

* **In Scope:**
  * Accepting irregular real-world or synthetic speed-vs-time driving logs (CSV) alongside customizable EV presets (e.g., Tesla Model 3, BYD Atto 3, Nissan Leaf) with configurable battery capacity (kWh), vehicle mass, aerodynamic drag, rolling resistance, regenerative braking efficiency, and AC/auxiliary loads.
  * Implementing a modular, from-scratch Python Numerical Analysis engine covering **all 14 course labs**: Error Analysis & Propagation, Calculus Theorems (EVT/IVT/MVT), Interpolation (Forward, Backward, Divided Difference, Lagrange), Numerical Differentiation (Forward/Backward), Numerical Integration (Trapezoidal, Simpson's 1/3, Simpson's 3/8, Unequal Segments), ODE Solvers (Euler, Improved Euler, RK2, RK3, RK4), Root-Finding (Bisection, False Position, Newton-Raphson, Fixed-Point), Numerical Optimization (Golden Section Search), and Linear Systems via LU Decomposition (Doolittle's & Crout's Methods).
  * Interactive dashboard visualizations comparing numerical method accuracy, convergence speed, step-size stability, battery depletion predictions, optimal cruising speed curves, and multi-cell battery pack balancing results.
  * Persistent local database storage of EV profiles, driving logs, and simulation benchmarks, with CSV/report export.
* **Out of Scope:**
  * Live hardware OBD-II/CAN-bus streaming from physical vehicles, real-time GPS map navigation, and 3D thermal/electrochemical finite-element cell modeling.

---

### PROJECT ABSTRACT:
Range anxiety remains one of the primary barriers to Electric Vehicle (EV) adoption, largely because real-world battery consumption depends on nonlinear driving dynamics—such as rapid acceleration, aerodynamic drag (proportional to velocity cubed), auxiliary AC loads, and uneven sampling of vehicle telemetry logs—that cannot be solved through simple algebraic formulas. **EcoRoute** addresses this challenge by applying core numerical analysis techniques to transform raw, unevenly sampled driving data into accurate energy forecasts and actionable eco-driving recommendations.

The system first reconstructs irregular speed-time logs onto a uniform 1-second grid using **Newton's Divided Difference** and **Lagrange Interpolation** (as well as **Forward/Backward Interpolation** for uniform segments) and estimates instantaneous vehicle acceleration ($dv/dt$) via **Newton's Forward and Backward Differentiation**. Using vehicle physics, power demand is integrated over time via **Trapezoidal, Simpson's 1/3, Simpson's 3/8, and Unequal-Segment rules** to determine total distance traveled and energy consumed (kWh). Battery State of Charge ($\text{SoC}$) decay is governed by an Ordinary Differential Equation solved and benchmarked across **Euler, Improved Euler, RK2, RK3, and RK4** methods. **Root-finding methods** (Bisection, False Position, Newton-Raphson, and Fixed-Point) solve $\text{SoC}(t) = 0$ to pinpoint exact depletion time, while **Golden Section Search** identifies the optimal cruising speed that minimizes energy per kilometer. Finally, **LU Decomposition (Doolittle's and Crout's methods)** solves multi-cell battery pack balancing networks, accompanied by **error propagation and calculus theorem (EVT/IVT/MVT)** verification.

---

### TECHNOLOGIES: `<FRONTEND & BACKEND>`
* **Frontend:**
  * **Streamlit (Python Web Framework):** Interactive multi-page dashboard, parameter sliders, CSV file uploader, and real-time simulation controls.
  * **Plotly & Matplotlib:** Interactive charts for speed/acceleration curves, SoC drain trajectories, convergence plots, integration area visualizations, and speed-vs-range optimization curves.
* **Backend & Numerical Engine:**
  * **Python 3.11+:** Custom modular numerical library (`ecoroute_core`) containing clean, from-scratch implementations of all numerical methods.
  * **NumPy & Pandas:** Structured matrix/array operations and CSV driving-log ingestion/export.
  * **SymPy:** Symbolic differentiation and exact analytical verification for benchmarking numerical errors.
* **Database & Testing:**
  * **SQLite (`sqlite3`):** Lightweight relational database for storing EV profiles, driving logs, simulation runs, and battery pack configurations.
  * **Pytest, Git & GitHub:** Unit testing for numerical accuracy and collaborative version control.

---

### PROJECT FUNCTIONALITIES:
1. **Drive-Cycle CSV Upload & Resampling (Labs 6 & 7):**
   * Upload irregular $(t, v)$ driving CSV logs or select built-in urban/highway drive cycles.
   * Reconstruct missing timestamps onto a uniform 1-second grid using **Newton's Divided Difference** and **Lagrange Interpolation** (with windowed piecewise cubic support to avoid Runge's phenomenon), plus **Newton's Forward & Backward Interpolation** on uniform intervals.
2. **Instantaneous Acceleration & Power Profiling (Lab 8):**
   * Compute acceleration $a(t) = dv/dt$ using **Newton's Forward and Backward Differentiation** to distinguish hard acceleration (high battery draw) from deceleration (regenerative braking recovery).
3. **Total Distance & Energy Integration (Labs 9 & 10):**
   * Compute total trip distance ($\int v(t)\,dt$) and cumulative energy consumed ($\int P(t)\,dt$ in kWh) using **Trapezoidal Rule, Simpson's 1/3 Rule, Simpson's 3/8 Rule**, and **Unequal-Segment Trapezoidal Integration** directly on raw uneven logs, displaying a side-by-side accuracy comparison.
4. **Battery State of Charge (SoC) ODE Simulator (Labs 11 & 12):**
   * Model battery depletion over time via:
     $$\frac{d(\text{SoC})}{dt} = -\frac{P_{\text{motor}}(t) + P_{\text{AC}}}{E_{\text{capacity}}}$$
   * Solve and compare **Euler's Method, Improved Euler (Predictor-Corrector), RK2, RK3, and RK4** with configurable step size $h$ to demonstrate truncation error and solver stability.
5. **Exact Depletion Time & Range Predictor (Labs 3, 4 & 5):**
   * Verify sign change and existence of depletion using the **Intermediate Value Theorem (IVT)**.
   * Solve $\text{SoC}(t) = 0$ (and low-battery alert $\text{SoC}(t) = 15\%$) using **Bisection, False Position, Newton-Raphson, and Fixed-Point Iteration**, comparing iteration counts and convergence plots.
6. **Optimal Eco-Cruising Speed Optimizer (Labs 3 & 13):**
   * Apply **Golden Section Search** (cross-verified with the **Extreme Value Theorem**) to find the optimal constant cruising speed $v^*$ (e.g., 55–65 km/h) that minimizes $\text{Wh/km}$ and maximizes total range under user-selected AC load, passenger weight, and headwind conditions.
7. **Multi-Cell Battery Pack Balancing Solver (Lab 14):**
   * Model an $n$-cell EV battery pack balancing circuit as a linear system $A\mathbf{x} = \mathbf{b}$ and compute individual cell node voltages, balancing currents, matrix determinant, and matrix inverse using **LU Decomposition (Doolittle's and Crout's methods)** with singularity detection.
8. **Error Analysis, Uncertainty Propagation & Reports (Labs 2 & 3):**
   * Compute absolute, relative, truncation, and round-off errors across solvers; propagate speed/voltage sensor uncertainties ($\pm\delta$) into range confidence bounds; highlight **EVT** (peak power/speed) and **MVT** (average vs. instantaneous acceleration); export simulation summaries to CSV/PDF.

---

### MODULE DISTRIBUTION:

| Group Member | Enrollment No. | Assigned Modules & Responsibilities |
| :--- | :--- | :--- |
| **Maaz Ahmed** | `02-131232-109` | **System Architecture, ODE & Optimization Engine, Frontend Integration:** Project architecture, Streamlit dashboard & Plotly visualizations; **Labs 11 & 12** (Euler, Improved Euler, RK2, RK3, RK4 Battery SoC Simulator); **Lab 13** (Golden Section Search optimal cruising speed finder); end-to-end integration and report export. |
| **Hamza Tanveer** | `02-131232-122` | **Data Pipeline, Interpolation, Differentiation, Integration & Database:** CSV telemetry parser, EV physics power model, and SQLite database layer; **Labs 6 & 7** (Forward, Backward, Divided Difference & Lagrange Interpolation); **Lab 8** (Forward/Backward Differentiation for $dv/dt$); **Labs 9 & 10** (Trapezoidal, Simpson's 1/3, Simpson's 3/8 & Unequal-Segment Integration). |
| **Omer Siddiqui** | `02-131232-067` | **Root-Finding, Multi-Cell LU Solver, Error Analysis & Testing:** **Labs 4 & 5** (Bisection, False Position, Newton-Raphson & Fixed-Point solvers for $\text{SoC}(t)=0$); **Lab 14** (Doolittle's & Crout's LU Decomposition for multi-cell battery pack balancing, determinant & inverse); **Labs 2 & 3** (Error propagation, truncation/round-off benchmarking, EVT/IVT/MVT verifier) & `pytest` test suite. |

---

### DATABASE ARCHITECTURE:
**EcoRoute** uses a lightweight, normalized **SQLite** relational database (`ecoroute.db`) consisting of **5 tables** to persist EV specifications, uploaded driving trips, resampled telemetry, simulation benchmarks, and battery-pack linear system configurations:

1. **`ev_profiles`** *(Stores vehicle specs & presets)*
   * `profile_id` (INTEGER, PK)
   * `name` (TEXT) — e.g., *"Tesla Model 3 RWD"*, *"BYD Atto 3"*
   * `battery_capacity_kwh` (REAL), `mass_kg` (REAL), `drag_coeff` (REAL), `frontal_area_m2` (REAL), `rolling_resistance` (REAL), `regen_efficiency` (REAL), `ac_power_kw` (REAL), `created_at` (TIMESTAMP)

2. **`driving_trips`** *(Metadata for each uploaded/preset drive cycle)*
   * `trip_id` (INTEGER, PK)
   * `profile_id` (INTEGER, FK $\rightarrow$ `ev_profiles.profile_id`)
   * `trip_name` (TEXT), `source_filename` (TEXT), `raw_point_count` (INTEGER), `duration_sec` (REAL), `uploaded_at` (TIMESTAMP)

3. **`trip_telemetry_points`** *(Raw & interpolated speed-time records)*
   * `point_id` (INTEGER, PK)
   * `trip_id` (INTEGER, FK $\rightarrow$ `driving_trips.trip_id`)
   * `time_sec` (REAL), `speed_kmh` (REAL), `acceleration_ms2` (REAL), `power_kw` (REAL), `is_interpolated` (BOOLEAN)

4. **`simulation_runs`** *(Logged numerical outputs & method benchmarks)*
   * `run_id` (INTEGER, PK)
   * `trip_id` (INTEGER, FK $\rightarrow$ `driving_trips.trip_id`)
   * `interpolation_method` (TEXT), `integration_method` (TEXT), `ode_method` (TEXT), `root_method` (TEXT), `step_size_h` (REAL)
   * `total_distance_km` (REAL), `total_energy_kwh` (REAL), `initial_soc_pct` (REAL), `final_soc_pct` (REAL), `depletion_time_sec` (REAL), `optimal_speed_kmh` (REAL), `max_range_km` (REAL), `propagated_error_pct` (REAL), `created_at` (TIMESTAMP)

5. **`battery_pack_configs`** *(Multi-cell balancing linear systems solved via LU)*
   * `pack_id` (INTEGER, PK)
   * `profile_id` (INTEGER, FK $\rightarrow$ `ev_profiles.profile_id`)
   * `num_cells` (INTEGER), `lu_method` (TEXT — *"Doolittle"* / *"Crout"*)
   * `matrix_a_json` (TEXT), `vector_b_json` (TEXT), `solution_x_json` (TEXT), `determinant` (REAL), `created_at` (TIMESTAMP)

**Entity Relationships:**
```text
ev_profiles (1) ──────< (N) driving_trips (1) ──────< (N) trip_telemetry_points
     │                           │
     │                           └──────< (N) simulation_runs
     │
     └──────< (N) battery_pack_configs
```

---

**Teacher Signature:** `______________________________________________`

**Remarks:** `______________________________________________`
