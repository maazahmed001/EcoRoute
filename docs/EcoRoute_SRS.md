# Software Requirements Specification (SRS)
## EcoRoute — Electric Vehicle (EV) Battery & Range Predictor

| Document Field | Details |
| :--- | :--- |
| **Project Title** | EcoRoute — Electric Vehicle (EV) Battery & Range Predictor |
| **Version** | 1.0 |
| **Date** | 27/11/2026 |
| **Course** | GSL-321 — Numerical Analysis |
| **Class** | BSE-7(A) |
| **Institution** | Department of Software Engineering, Bahria University (Karachi Campus) |
| **Course Instructor** | Engr. Adnan Ur Rehman |
| **Lab Instructor** | Engr. Hashim Raza |
| **GitHub Repository** | [https://github.com/maazahmed001/EcoRoute](https://github.com/maazahmed001/EcoRoute) |
| **GitHub Project Board** | [https://github.com/maazahmed001/EcoRoute/projects](https://github.com/maazahmed001/EcoRoute/projects) |

### Project Team & Roles

| Name | Enrollment No. | GitHub Handle | Primary Role & Ownership |
| :--- | :--- | :--- | :--- |
| **Maaz Ahmed** | `02-131232-109` | [`@maazahmed001`](https://github.com/maazahmed001) | **Project Lead & Architecture:** ODE Battery SoC Engine (Labs 11–12), Golden Section Optimization (Lab 13), Streamlit Dashboard, Plotly/Matplotlib Visualizations, System Integration & Report Export |
| **Hamza Tanveer** | `02-131232-122` | [`@hamzasworld786`](https://github.com/hamzasworld786) | **Data & Calculus Engine Lead:** CSV Telemetry Pipeline, EV Physics Power Model, Interpolation (Labs 6–7), Numerical Differentiation (Lab 8), Numerical Integration (Labs 9–10), SQLite Database Layer |
| **Omer Siddiqui** | `02-131232-067` | [`@omer9618`](https://github.com/omer9618) | **Solvers, Linear Algebra & QA Lead:** Non-Linear Root-Finding (Labs 4–5), Multi-Cell LU Decomposition Solver (Lab 14), Error Analysis & Uncertainty Propagation (Lab 2), EVT/IVT/MVT Verifier (Lab 3), Pytest Automated Verification Suite |

### Revision History

| Version | Date | Author(s) | Description |
| :--- | :--- | :--- | :--- |
| 1.0 | 27/11/2026 | Maaz Ahmed (`@maazahmed001`), Hamza Tanveer (`@hamzasworld786`), Omer Siddiqui (`@omer9618`) | Initial complete IEEE-aligned SRS baseline derived from approved project proposal and GSL-321 Lab Manual (Labs 1–14). |

---

## 1. Introduction

### 1.1 Purpose
This Software Requirements Specification (SRS) defines the functional, mathematical, architectural, interface, and non-functional requirements for **EcoRoute — Electric Vehicle (EV) Battery & Range Predictor**. It serves as the authoritative technical contract for the development team (`@maazahmed001`, `@hamzasworld786`, `@omer9618`) and academic evaluators (Engr. Adnan Ur Rehman and Engr. Hashim Raza) to design, implement, test, and verify the software against all **14 labs of GSL-321 (Numerical Analysis)**.

### 1.2 Document Conventions
* **FR-XX:** Functional Requirement identifier (e.g., `FR-05.2`).
* **NFR-XX:** Non-Functional Requirement identifier (e.g., `NFR-02`).
* **SoC:** Battery State of Charge, expressed as a percentage ($0\% \le \text{SoC} \le 100\%$) or fraction ($0 \le \text{SoC} \le 1$).
* **Units:** SI units are used internally for all physics calculations ($\text{m/s}$, $\text{m/s}^2$, $\text{W}$, $\text{s}$, $\text{kg}$, $\text{J}$), while user-facing inputs and dashboards support standard automotive units ($\text{km/h}$, $\text{km}$, $\text{kW}$, $\text{kWh}$).

### 1.3 Intended Audience
* **Development Team** (`@maazahmed001`, `@hamzasworld786`, `@omer9618`): Implementation blueprint, API contracts between modules, and GitHub Project task breakdown.
* **Course & Lab Instructors** (Engr. Adnan Ur Rehman, Engr. Hashim Raza): Academic review of mathematical rigor, syllabus traceability (Labs 1–14), and team work distribution.
* **End Users / Evaluators:** Students, automotive analysts, and EV enthusiasts exploring how numerical methods predict real-world EV range and battery dynamics.

### 1.4 Product Scope
**EcoRoute** is a modular Python web application that ingests irregular speed-versus-time driving telemetry (CSV) or preset drive cycles, reconstructs uniform driving profiles, estimates acceleration and electrical power demand, integrates distance and energy consumption, simulates battery State-of-Charge (SoC) decay via ODEs, predicts exact battery depletion time via root-finding, computes optimal eco-cruising speeds via derivative-free optimization, and solves multi-cell battery pack balancing networks via LU decomposition.

* **In Scope:** Custom from-scratch Python numerical library (`ecoroute_core`), EV preset library (Tesla Model 3 RWD, BYD Atto 3, Nissan Leaf), irregular CSV drive-cycle ingestion, interactive Streamlit web dashboard with side-by-side method benchmarking, SQLite persistence, automated `pytest` accuracy suite, and CSV/summary report export.
* **Out of Scope:** Real-time hardware OBD-II/CAN-bus telemetry streaming, live GPS map turn-by-turn navigation, and 3D finite-element thermal/electrochemical battery cell simulation.

### 1.5 References
1. *Lab Manual: Numerical Analysis (Course Code: GSL-321)*, Department of Software Engineering, Bahria University (Karachi Campus), Labs 1–14.
2. *IEEE Std 830-1998 / ISO/IEC/IEEE 29148* — Recommended Practice for Software Requirements Specifications.
3. Approved Project Proposal: *EcoRoute — Electric Vehicle (EV) Battery & Range Predictor* (`EcoRoute_Project_Proposal.docx`).

---

## 2. Overall Description

### 2.1 Product Perspective
EcoRoute is a self-contained, locally hosted web application built around a clean layered architecture separating numerical computation, EV physics modeling, data persistence, and interactive visualization.

```text
+-------------------------------------------------------------------------+
|               PRESENTATION LAYER (Streamlit + Plotly/Matplotlib)        |
|  [Trip & Interpolation] [Power & Integration] [SoC ODE & Root-Finding]  |
|  [Eco-Speed Optimizer]  [Multi-Cell LU Pack]  [Error Lab & History]     |
+------------------------------------+------------------------------------+
                                     |
+------------------------------------v------------------------------------+
|                  APPLICATION & PHYSICS SERVICE LAYER                    |
|   CSV Parser | EV Longitudinal Power Model | Pipeline Orchestrator      |
+------------------------------------+------------------------------------+
                                     |
+------------------------------------v------------------------------------+
|               NUMERICAL ENGINE PACKAGE (ecoroute_core/)                 |
|  errors.py (L2) | calculus.py (L3) | roots.py (L4-5) | interp.py (L6-7) |
|  diff.py (L8)   | integrate.py (L9-10) | ode.py (L11-12)                |
|  optimize.py (L13) | linalg_lu.py (L14)                                 |
+------------------------------------+------------------------------------+
                                     |
+------------------------------------v------------------------------------+
|                     PERSISTENCE LAYER (SQLite)                          |
|  ev_profiles | driving_trips | trip_telemetry_points                    |
|  simulation_runs | battery_pack_configs                                 |
+-------------------------------------------------------------------------+
```

### 2.2 Product Functions Summary
1. **EV Profile & CSV Drive-Cycle Manager:** Configure vehicle specs or upload uneven $(t, v)$ CSV telemetry logs.
2. **Telemetry Interpolation Engine (Labs 6–7):** Resample uneven speed logs onto a uniform 1-second grid using Newton's Divided Difference and Lagrange Interpolation, plus Forward/Backward Interpolation for uniform intervals.
3. **Acceleration & Power Modeler (Lab 8):** Differentiate speed numerically ($a = dv/dt$) using Newton's Forward & Backward Differentiation to compute aerodynamic, rolling-resistance, inertial, regenerative braking, and AC power loads.
4. **Distance & Energy Integrator (Labs 9–10):** Compute total distance ($\text{km}$) and energy consumed ($\text{kWh}$) using Trapezoidal, Simpson's 1/3, Simpson's 3/8, and Unequal-Segment Trapezoidal rules.
5. **Battery SoC ODE Simulator (Labs 11–12):** Solve $\frac{d(\text{SoC})}{dt} = -\frac{P_{\text{motor}}(t) + P_{\text{AC}}}{E_{\text{cap}}}$ across Euler, Improved Euler (Predictor-Corrector), RK2, RK3, and RK4.
6. **Depletion & Reserve Root-Finder (Labs 3–5):** Verify sign changes via IVT and solve $\text{SoC}(t) = 0$ (and low-battery reserve $\text{SoC}(t) = 15\%$) via Bisection, False Position, Newton-Raphson, and Fixed-Point Iteration.
7. **Optimal Eco-Cruising Speed Finder (Labs 3 & 13):** Minimize energy consumption per kilometer ($\text{Wh/km}$) using Golden Section Search (cross-verified with EVT).
8. **Multi-Cell Battery Pack Balancing Solver (Lab 14):** Solve linear resistor balancing circuits $A\mathbf{x} = \mathbf{b}$ via Doolittle's and Crout's LU Decomposition, reporting cell voltages, currents, $\det(A)$, and $A^{-1}$.
9. **Error Propagation & Calculus Verifier (Labs 2–3):** Compute absolute, relative, truncation, and round-off errors; propagate sensor tolerances ($\pm\delta$); verify EVT peak power and MVT average-vs-instantaneous acceleration.

### 2.3 User Classes and Characteristics
* **Primary User (EV Analyst / Student / Instructor):** Technically comfortable with web dashboards and engineering graphs; uses EcoRoute to inspect numerical behavior, upload CSV logs, adjust EV parameters, and compare solver accuracy.
* **Developer / Maintainer (`@maazahmed001`, `@hamzasworld786`, `@omer9618`):** Extends numerical modules, runs `pytest` suites, and maintains GitHub issues/PRs.

### 2.4 Operating Environment
* **OS:** Windows 10/11, macOS, or Linux.
* **Runtime:** Python 3.11+ (tested on Python 3.12).
* **Core Libraries:** `streamlit`, `numpy`, `pandas`, `sympy`, `plotly`, `matplotlib`, `sqlite3` (stdlib), `pytest`.
* **Browser:** Any modern desktop browser (Chrome, Edge, Firefox) viewing `localhost:8501`.

### 2.5 Design and Implementation Constraints
1. **No Black-Box Solver Substitutions:** All numerical methods from Labs 2–14 **must** be implemented from scratch in `ecoroute_core/` (SciPy solvers such as `scipy.integrate` or `scipy.optimize` shall not replace core lab implementations; `SymPy` is used strictly for symbolic differentiation and analytical ground-truth verification).
2. **Numerical Stability & Manual Bug Fixes:**
   * **Runge's Phenomenon Guard (Lab 7):** For CSV logs with $N > 8$ points, Divided Difference and Lagrange interpolation shall default to **local windowed cubic interpolation** (4 nearest points per query), with an optional toggle to compare against global high-degree polynomial interpolation.
   * **Forward/Backward Differentiation Fix (Lab 8):** Implement exact formula terms $\frac{\Delta^i y_0}{i}$ and $\frac{\nabla^i y_n}{i}$ (correcting the lab manual's typo `(y[index][i] ** i) / i`).
   * **Simpson's Interval Compatibility (Labs 9–10):** Validate even $n$ for Simpson's 1/3 and multiples of 3 for Simpson's 3/8, with automatic composite fallback (combining Simpson's 3/8 + 1/3 + Trapezoidal tail) when arbitrary $n$ is supplied.
   * **ODE Floating-Point Step Loop (Labs 11–12):** Iterate using integer step count $N = \text{round}((t_{\text{end}} - t_0)/h)$ rather than `while t0 < t:` to eliminate floating-point overshoot.
   * **LU Singularity / Zero-Pivot Handling (Lab 14):** Detect zero/near-zero pivots ($|U_{ii}| < 10^{-12}$ or $|L_{ii}| < 10^{-12}$) and handle singular matrices gracefully with clear diagnostic errors (plus optional partial pivoting support).

### 2.6 Assumptions and Dependencies
* Uploaded CSV files contain strictly increasing numeric timestamps (`time_sec`) and non-negative speeds (`speed_kmh`).
* Constant air density $\rho = 1.225\text{ kg/m}^3$ and gravitational acceleration $g = 9.81\text{ m/s}^2$ are assumed unless customized by the user.
* Constant cruising-speed energy-per-km $E(v)$ is unimodal on $[10, 180]\text{ km/h}$, satisfying the Golden Section Search precondition.

---

## 3. System Features & Functional Requirements

### 3.1 Feature 1: EV Profile & CSV Drive-Cycle Management (`FR-01`)
* **Owner:** Hamza Tanveer (`@hamzasworld786`)
* **Description:** Allow users to choose/customize EV vehicle specifications and load irregular driving logs.
* **Requirements:**
  * `FR-01.1`: The system shall provide at least 3 built-in EV presets (*Tesla Model 3 RWD*, *BYD Atto 3*, *Nissan Leaf*) and allow creating, editing, and saving custom profiles to SQLite.
  * `FR-01.2`: The system shall accept CSV uploads with columns `time_sec, speed_kmh` (validating monotonic timestamps, numeric types, minimum 4 points, and missing values).
  * `FR-01.3`: The system shall bundle at least 3 built-in sample irregular drive-cycle CSVs (*Urban Stop-and-Go*, *Highway Cruise*, *Mixed Karachi Commute*).

### 3.2 Feature 2: Telemetry Interpolation Engine — Labs 6 & 7 (`FR-02`)
* **Owner:** Hamza Tanveer (`@hamzasworld786`)
* **Description:** Reconstruct uneven driving logs onto a uniform 1-second grid and estimate speed at arbitrary timestamps.
* **Requirements:**
  * `FR-02.1`: Implement **Newton's Divided Difference** and **Lagrange Interpolation** for unequally spaced driving timestamps, supporting both windowed cubic (default) and global polynomial modes.
  * `FR-02.2`: Implement **Newton's Forward** and **Newton's Backward Interpolation** for querying uniform grids near the start/end of a trip and short-term extrapolation.
  * `FR-02.3`: Display the computed Difference / Divided Difference Table and plot raw uneven points overlaid with the resampled 1-second speed curve.

### 3.3 Feature 3: Numerical Differentiation & EV Physics Power Model — Lab 8 (`FR-03`)
* **Owner:** Hamza Tanveer (`@hamzasworld786`)
* **Description:** Compute instantaneous acceleration $a(t) = dv/dt$ and convert speed/acceleration into electrical power draw.
* **Requirements:**
  * `FR-03.1`: Compute $a(t) = dv/dt$ using **Newton's Forward Differentiation** (start/interior points) and **Newton's Backward Differentiation** (end/trailing points) on the uniform grid.
  * `FR-03.2`: Compute instantaneous wheel and battery electrical power $P_{\text{total}}(t)$ using:
    $$P_{\text{wheel}}(t) = \left(\frac{1}{2}\rho C_d A v^2 + C_{rr} m g + m a(t)\right) v$$
    accounting for drivetrain efficiency $\eta_{\text{drive}}$ during traction ($P_{\text{wheel}} \ge 0$), regenerative braking recovery $\eta_{\text{regen}}$ during deceleration ($P_{\text{wheel}} < 0$), plus auxiliary/AC load $P_{\text{AC}}$.
  * `FR-03.3`: Visualize acceleration ($m/s^2$) and instantaneous power ($\text{kW}$) highlighting hard-acceleration drain spikes and regenerative braking zones.

### 3.4 Feature 4: Distance & Energy Numerical Integration — Labs 9 & 10 (`FR-04`)
* **Owner:** Hamza Tanveer (`@hamzasworld786`)
* **Description:** Integrate speed to calculate total distance ($\text{km}$) and power to calculate cumulative energy ($\text{kWh}$).
* **Requirements:**
  * `FR-04.1`: Implement **Trapezoidal Rule**, **Simpson's 1/3 Rule**, and **Simpson's 3/8 Rule** on uniform resampled data.
  * `FR-04.2`: Implement **Unequal-Segment Trapezoidal Integration** directly on the raw irregular CSV timestamps.
  * `FR-04.3`: Output a comparison table showing total distance ($\text{km}$), total energy ($\text{kWh}$), average efficiency ($\text{Wh/km}$), and relative differences across all four integration rules.

### 3.5 Feature 5: Battery State-of-Charge (SoC) ODE Simulator — Labs 11 & 12 (`FR-05`)
* **Owner:** Maaz Ahmed (`@maazahmed001`)
* **Description:** Simulate battery SoC depletion over time using five ODE integration schemes.
* **Requirements:**
  * `FR-05.1`: Model battery depletion via:
    $$\frac{d(\text{SoC})}{dt} = -\frac{P_{\text{motor}}(t) + P_{\text{AC}}}{E_{\text{capacity}} \cdot 3600} \times 100\%$$
    with user-configurable initial $\text{SoC}_0 \in [5\%, 100\%]$ and step size $h$.
  * `FR-05.2`: Implement **Euler's Method**, **Improved Euler (Predictor-Corrector)**, **RK2**, **RK3**, and **RK4**.
  * `FR-05.3`: Plot overlaid SoC trajectories for selected methods and display global truncation error relative to fine-step RK4 / analytical benchmark across different step sizes $h$.

### 3.6 Feature 6: Battery Depletion & Reserve Root-Finder — Labs 3, 4 & 5 (`FR-06`)
* **Owner:** Omer Siddiqui (`@omer9618`)
* **Description:** Predict exact time and distance when battery reaches $0\%$ (or a user-defined reserve threshold like $15\%$).
* **Requirements:**
  * `FR-06.1`: Verify that a depletion root exists in $[t_a, t_b]$ via the **Intermediate Value Theorem (IVT)** ($\text{SoC}(t_a) \cdot \text{SoC}(t_b) < 0$).
  * `FR-06.2`: Implement **Bisection**, **False Position (Regula Falsi)**, **Newton-Raphson** (using numerical/symbolic derivative), and **Fixed-Point Iteration** to solve $\text{SoC}(t) - \text{SoC}_{\text{target}} = 0$ within tolerance $\epsilon$ (default $10^{-6}$).
  * `FR-06.3`: Display full per-iteration convergence tables, iteration count comparison, $|\Delta t|$ log-convergence plot, and graceful warnings for stagnation or divergence.

### 3.7 Feature 7: Optimal Eco-Cruising Speed Optimizer — Labs 3 & 13 (`FR-07`)
* **Owner:** Maaz Ahmed (`@maazahmed001`)
* **Description:** Find the optimal constant cruising speed $v^*$ minimizing energy consumption per kilometer ($\text{Wh/km}$) and maximizing range.
* **Requirements:**
  * `FR-07.1`: Define steady-state energy-per-km objective function:
    $$E(v) = \frac{P_{\text{aero}}(v) + P_{\text{roll}}(v) + P_{\text{AC}}}{\eta_{\text{drive}} \cdot v}$$
  * `FR-07.2`: Implement **Golden Section Search** (`golden_section_min` / `golden_section_max`) over user-selected speed bounds $[v_{\min}, v_{\max}]$ (default $[15, 160]\text{ km/h}$) with iteration history showing shrinking brackets $[a_k, b_k]$.
  * `FR-07.3`: Cross-verify $v^*$ using the **Extreme Value Theorem (EVT)** via `SymPy` symbolic differentiation, and plot the $\text{Wh/km}$ vs. Speed and Estimated Range vs. Speed curves highlighting $v^*$.

### 3.8 Feature 8: Multi-Cell Battery Pack Balancing Solver — Lab 14 (`FR-08`)
* **Owner:** Omer Siddiqui (`@omer9618`)
* **Description:** Solve nodal voltage and balancing current equations for an $n$-cell battery pack resistor network.
* **Requirements:**
  * `FR-08.1`: Allow configuring an $n$-cell battery pack ($2 \le n \le 8$) with individual cell open-circuit voltages $V_i$, internal resistances $R_i$, and inter-cell balancing resistances $R_b$, automatically assembling the conductance system $A\mathbf{x} = \mathbf{b}$ (plus manual matrix entry mode).
  * `FR-08.2`: Implement **Doolittle's Method** ($L_{ii}=1$) and **Crout's Method** ($U_{ii}=1$) for LU Decomposition, forward/backward substitution to solve $A\mathbf{x} = \mathbf{b}$, determinant computation ($\det(A) = \prod U_{ii}$ or $\prod L_{ii}$), and matrix inversion $A^{-1}$.
  * `FR-08.3`: Display $L$, $U$, $\det(A)$, $A^{-1}$, solved node voltages, balancing currents, and residual verification $\|A\mathbf{x} - \mathbf{b}\|_\infty$.

### 3.9 Feature 9: Error Analysis, Uncertainty Propagation & Calculus Verifier — Labs 2 & 3 (`FR-09`)
* **Owner:** Omer Siddiqui (`@omer9618`)
* **Description:** Quantify measurement uncertainties, numerical errors, and calculus guarantees across the simulation.
* **Requirements:**
  * `FR-09.1`: Compute **absolute error** and **relative error (%)** comparing numerical outputs against exact `SymPy` / reference values.
  * `FR-09.2`: Propagate user-specified sensor uncertainties ($\pm\Delta v$ speed sensor, $\pm\Delta V$ voltage sensor, $\pm\Delta E$ capacity tolerance) into propagated power and range error bars ($\text{Range} \pm \Delta\text{Range}$).
  * `FR-09.3`: Demonstrate **round-off vs. truncation error** (e.g., ODE step-size study and Taylor series / fixed-point precision comparison).
  * `FR-09.4`: Verify **EVT** (peak power/speed extrema on trip window) and **MVT** (timestamp $c$ where instantaneous acceleration equals average trip acceleration) with annotated plots.

### 3.10 Feature 10: Interactive Dashboard, Persistence & Export (`FR-10`)
* **Owner:** Maaz Ahmed (`@maazahmed001`) & Hamza Tanveer (`@hamzasworld786`)
* **Description:** Provide a unified user experience with run history and downloadable reports.
* **Requirements:**
  * `FR-10.1`: Organize the Streamlit UI into clear navigation views: *Overview & Trip Setup*, *Interpolation & Differentiation*, *Integration & Power*, *SoC ODE & Depletion Root-Finder*, *Eco-Speed Optimizer*, *Multi-Cell LU Pack*, and *Error Analysis & Run History*.
  * `FR-10.2`: Persist profiles, trips, simulation runs, and battery-pack solutions to SQLite (`ecoroute.db`).
  * `FR-10.3`: Allow one-click download of processed telemetry CSVs and formatted simulation summary reports.

---

## 4. External Interface Requirements

### 4.1 User Interface
* Sidebar controls for selecting EV preset / custom vehicle parameters, uploading/selecting a CSV drive cycle, setting initial SoC, AC load ($\text{kW}$), and solver tolerances.
* KPI summary banner displaying: **Total Distance (km)**, **Energy Used (kWh)**, **Final SoC (%)**, **Predicted Remaining Range (km)**, and **Optimal Eco-Speed (km/h)**.
* Interactive Plotly charts with zoom, pan, hover tooltips, and legend toggles.

### 4.2 CSV Telemetry Input Format
```csv
time_sec,speed_kmh
0.0,0.0
2.5,14.2
6.0,32.8
11.2,48.5
...
```

### 4.3 Software Interfaces
* **Python Module Contract (`ecoroute_core`):** Pure, stateless functions returning typed result dictionaries/dataclasses (including intermediate tables/histories for UI rendering and `pytest` assertions).
* **SQLite Interface (`database/db.py`):** Parameterized SQL queries via Python's built-in `sqlite3` module with automatic schema initialization on first startup.

---

## 5. Non-Functional Requirements

| ID | Category | Requirement |
| :--- | :--- | :--- |
| `NFR-01` | **Performance** | Complete end-to-end simulation (interpolation + differentiation + integration + 5 ODE solvers + 4 root-finders) on a 600-second drive cycle in **< 2.0 seconds** on a standard laptop. |
| `NFR-02` | **Numerical Accuracy** | Every numerical algorithm must pass `pytest` unit tests against exact analytical `SymPy` solutions within $10^{-5}$ (for root-finding/optimization/LU) and within theoretical truncation bounds (for integration/ODEs). |
| `NFR-03` | **Reliability & Validation** | Invalid CSVs, non-monotonic timestamps, zero derivatives in Newton-Raphson, non-bracketing intervals in Bisection, and singular matrices in LU Decomposition shall never crash the UI; descriptive error alerts must be displayed. |
| `NFR-04` | **Usability** | Every page shall include concise explanations of the active numerical formula, inputs, and visual interpretation so instructors can verify concepts during live viva. |
| `NFR-05` | **Maintainability** | Strict separation between `ecoroute_core/` (numerical algorithms), `physics/` (EV modeling), `database/` (SQLite), `ui/` (Streamlit views), and `tests/` (`pytest`). Code shall follow PEP 8 with docstrings. |

---

## 6. Database Architecture (SQLite — `ecoroute.db`)

```text
ev_profiles (1) ──────< (N) driving_trips (1) ──────< (N) trip_telemetry_points
     │                           │
     │                           └──────< (N) simulation_runs
     │
     └──────< (N) battery_pack_configs
```

1. **`ev_profiles`**: `profile_id (PK)`, `name`, `battery_capacity_kwh`, `mass_kg`, `drag_coeff`, `frontal_area_m2`, `rolling_resistance`, `regen_efficiency`, `ac_power_kw`, `created_at`
2. **`driving_trips`**: `trip_id (PK)`, `profile_id (FK)`, `trip_name`, `source_filename`, `raw_point_count`, `duration_sec`, `uploaded_at`
3. **`trip_telemetry_points`**: `point_id (PK)`, `trip_id (FK)`, `time_sec`, `speed_kmh`, `acceleration_ms2`, `power_kw`, `is_interpolated`
4. **`simulation_runs`**: `run_id (PK)`, `trip_id (FK)`, `interpolation_method`, `integration_method`, `ode_method`, `root_method`, `step_size_h`, `total_distance_km`, `total_energy_kwh`, `initial_soc_pct`, `final_soc_pct`, `depletion_time_sec`, `optimal_speed_kmh`, `max_range_km`, `propagated_error_pct`, `created_at`
5. **`battery_pack_configs`**: `pack_id (PK)`, `profile_id (FK)`, `num_cells`, `lu_method`, `matrix_a_json`, `vector_b_json`, `solution_x_json`, `determinant`, `created_at`

---

## 7. Syllabus Traceability Matrix & GitHub Project Plan

### 7.1 Course Lab Traceability Matrix

| Lab # | GSL-321 Topic | EcoRoute Application | Requirement | Team Owner |
| :---: | :--- | :--- | :---: | :--- |
| **1** | Python Foundations & Matrices | Core Python engine & data structures | All | All Members |
| **2** | Errors & Uncertainty Propagation | Sensor error bars, truncation vs. round-off benchmarking | `FR-09` | Omer Siddiqui (`@omer9618`) |
| **3** | EVT, IVT & MVT | Peak power (EVT), depletion check (IVT), avg vs. inst. accel (MVT) | `FR-06, FR-07, FR-09` | Omer Siddiqui (`@omer9618`) |
| **4** | Bisection & False Position | Solving $\text{SoC}(t)=0$ and reserve thresholds | `FR-06` | Omer Siddiqui (`@omer9618`) |
| **5** | Newton-Raphson & Fixed-Point | Fast root convergence benchmarking for $\text{SoC}(t)=0$ | `FR-06` | Omer Siddiqui (`@omer9618`) |
| **6** | Newton Forward & Backward Interp. | Uniform grid queries & short-term boundary extrapolation | `FR-02` | Hamza Tanveer (`@hamzasworld786`) |
| **7** | Divided Difference & Lagrange | Resampling uneven CSV speed logs to uniform 1s grid | `FR-02` | Hamza Tanveer (`@hamzasworld786`) |
| **8** | Forward & Backward Differentiation | Computing acceleration $a(t)=dv/dt$ for power spikes/regen | `FR-03` | Hamza Tanveer (`@hamzasworld786`) |
| **9** | Trapezoidal & Simpson's 1/3 | Integrating distance ($\text{km}$) and energy ($\text{kWh}$) | `FR-04` | Hamza Tanveer (`@hamzasworld786`) |
| **10** | Simpson's 3/8 & Unequal Segments | High-order integration & direct raw uneven CSV integration | `FR-04` | Hamza Tanveer (`@hamzasworld786`) |
| **11** | Euler & Improved Euler ODEs | Battery SoC depletion ODE baseline & predictor-corrector | `FR-05` | Maaz Ahmed (`@maazahmed001`) |
| **12** | Runge-Kutta (RK2, RK3, RK4) | High-accuracy SoC ODE simulation & solver benchmarking | `FR-05` | Maaz Ahmed (`@maazahmed001`) |
| **13** | Golden Section Search | Optimal cruising speed $v^*$ minimizing $\text{Wh/km}$ | `FR-07` | Maaz Ahmed (`@maazahmed001`) |
| **14** | LU Decomposition (Doolittle/Crout) | Multi-cell battery pack voltage/current balancing ($Ax=b$) | `FR-08` | Omer Siddiqui (`@omer9618`) |

### 7.2 GitHub Project Milestones & Sprint Plan
Tracked on [https://github.com/maazahmed001/EcoRoute/projects](https://github.com/maazahmed001/EcoRoute/projects):
* **Milestone 1 — Foundation & Data Pipeline:** Repo scaffolding, SQLite schema, sample EV CSV drive cycles, and EV physics power model (`@maazahmed001`, `@hamzasworld786`).
* **Milestone 2 — Core Numerical Analysis Engine:** Independent implementation of all Labs 2–14 modules in `ecoroute_core/` across all three team members (`@maazahmed001`, `@hamzasworld786`, `@omer9618`).
* **Milestone 3 — Interactive Streamlit UI & Visualizations:** Multi-page dashboard, Plotly charts, live method comparisons, and report export (`@maazahmed001`, `@hamzasworld786`).
* **Milestone 4 — Verification, QA & Viva Polish:** Full `pytest` verification suite against `SymPy` ground truth, edge-case hardening, README & final demo prep (`@omer9618`, `@maazahmed001`, `@hamzasworld786`).
