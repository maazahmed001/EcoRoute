# Software Requirements Specification (SRS)
## EcoRoute — Electric Vehicle (EV) Battery & Range Predictor

| Document Field | Details |
| :--- | :--- |
| **Project Title** | EcoRoute — Electric Vehicle (EV) Battery & Range Predictor |
| **Document Standard** | ISO/IEC/IEEE 29148 / IEEE Std 830 |
| **Version** | 2.0 (Exhaustive Engineering Baseline) |
| **Date** | 11/12/2026 |
| **Course** | GSL-321 — Numerical Analysis |
| **Class & Section** | BSE-7(A) |
| **Institution** | Department of Software Engineering, Bahria University (Karachi Campus) |
| **Course Instructor** | Engr. Adnan Ur Rehman |
| **Lab Instructor** | Engr. Hashim Raza |
| **GitHub Repository** | [https://github.com/maazahmed001/EcoRoute](https://github.com/maazahmed001/EcoRoute) |
| **GitHub Project Board** | [https://github.com/users/maazahmed001/projects/1](https://github.com/users/maazahmed001/projects/1) |

---

### Document Control & Revision History

| Version | Date | Author(s) | Summary of Changes |
| :---: | :---: | :--- | :--- |
| 1.0 | 27/11/2026 | `@maazahmed001`, `@hamzasworld786`, `@omer9618` | Initial SRS baseline derived from approved proposal and GSL-321 Labs 1–14. |
| 2.0 | 11/12/2026 | `@maazahmed001`, `@hamzasworld786`, `@omer9618` | Exhaustive expansion: complete mathematical & physics formulations, EV preset specs, 14 detailed FR groups (52 sub-requirements), 8 formal use cases, Python module API contracts, full SQLite data dictionary, 12 NFRs, `pytest` QA verification plan, and 36-ticket balanced team roadmap (12 tickets per member). |

### Project Team, GitHub Handles & Ownership

| Team Member | Enrollment No. | GitHub Handle | Primary Role | Ticket Allocation |
| :--- | :---: | :--- | :--- | :---: |
| **Maaz Ahmed** | `02-131232-109` | [`@maazahmed001`](https://github.com/maazahmed001) | **Project Lead, Architecture, ODE/Optimization & UI Lead** — Core scaffolding, Battery SoC ODEs (Labs 11–12), Golden Section Eco-Speed Optimizer (Lab 13), Streamlit App Shell & Plotly Visualizations, Report Export, End-to-End Integration | **12 Tickets** |
| **Hamza Tanveer** | `02-131232-122` | [`@hamzasworld786`](https://github.com/hamzasworld786) | **Data, Physics, Calculus & Database Lead** — 5-Table SQLite Layer, EV Presets, Irregular CSV Parser, Interpolation (Labs 6–7), Numerical Differentiation (Lab 8), EV Power Physics, Numerical Integration (Labs 9–10), Telemetry UI Views & Calculus QA | **12 Tickets** |
| **Muhammad Omer Siddiqui** | `02-131232-067` | [`@omer9618`](https://github.com/omer9618) | **Root-Finding, Linear Algebra, Error Analysis & QA Lead** — Root-Finding (Labs 4–5), Multi-Cell Battery Pack LU Decomposition (Lab 14), Error Propagation & EVT/IVT/MVT Verifier (Labs 2–3), Solvers/LU UI Views, Pytest Harness & Edge-Case Hardening | **12 Tickets** |

---

## 1. Introduction

### 1.1 Purpose
This Software Requirements Specification (SRS) establishes the complete, unambiguous engineering specification for **EcoRoute — Electric Vehicle (EV) Battery & Range Predictor**. It serves as the authoritative reference for system architecture, mathematical modeling, numerical algorithms, software interfaces, database persistence, quality assurance, and task distribution across all three team members (`@maazahmed001`, `@hamzasworld786`, `@omer9618`) and academic evaluators (Engr. Adnan Ur Rehman and Engr. Hashim Raza). Every requirement traces directly to **Labs 1–14 of GSL-321 (Numerical Analysis)**.

### 1.2 Product Scope
Real-world Electric Vehicle (EV) energy consumption depends on coupled nonlinear phenomena—aerodynamic drag scaling with $v^3$, rolling friction, inertial spikes during hard acceleration, partial energy capture during regenerative braking, constant auxiliary/AC power draw, and unevenly sampled speed-time driving logs—making simple linear range estimates inaccurate. **EcoRoute** transforms irregular EV driving telemetry into reliable battery State-of-Charge (SoC) simulations, exact depletion forecasts, optimal cruising speed guidance, and multi-cell battery pack balancing diagnostics using **from-scratch Python implementations** of all course numerical methods.

* **In Scope:**
  * Custom, zero-black-box Python numerical analysis engine (`ecoroute_core/`) implementing all methods from Labs 2–14.
  * EV vehicle physics engine modeling longitudinal power demand, drivetrain losses, regenerative braking, and auxiliary/AC loads.
  * Built-in EV presets (*Tesla Model 3 RWD*, *BYD Atto 3*, *Nissan Leaf*) and custom profile CRUD persistence.
  * Irregular CSV telemetry ingestion, strict input validation, and 3 bundled sample drive cycles (*Urban Stop-and-Go*, *Highway Cruise*, *Mixed Karachi Commute*).
  * Multi-page interactive Streamlit dashboard with Plotly/Matplotlib charts, side-by-side solver benchmarking, convergence diagnostics, and downloadable CSV/Markdown reports.
  * Embedded SQLite database (`ecoroute.db`) storing profiles, trips, telemetry, simulation runs, and multi-cell pack solutions.
  * Comprehensive `pytest` suite benchmarking every numerical solver against analytical `SymPy` ground truth.
* **Out of Scope:**
  * Live hardware OBD-II / CAN-bus streaming from physical vehicles.
  * Live turn-by-turn GPS map routing or elevation API integration.
  * 3D thermal runaway or electrochemical finite-element cell modeling.
  * Multi-user cloud authentication or remote deployment.

### 1.3 Definitions, Acronyms, and Mathematical Symbols

| Symbol / Term | Meaning / Units |
| :--- | :--- |
| **EV / SoC** | Electric Vehicle / Battery State of Charge ($0\% \le \text{SoC} \le 100\%$). |
| **$v(t)$, $a(t)$** | Vehicle instantaneous speed ($\text{m/s}$ internally; $\text{km/h}$ in UI) and acceleration $a(t) = dv/dt$ ($\text{m/s}^2$). |
| **$m$, $g$, $\rho$** | Vehicle curb + payload mass ($\text{kg}$), gravity ($9.81\text{ m/s}^2$), air density ($1.225\text{ kg/m}^3$). |
| **$C_d$, $A$, $C_{rr}$** | Aerodynamic drag coefficient (dimensionless), frontal area ($\text{m}^2$), rolling resistance coefficient. |
| **$\eta_{\text{drive}}$, $\eta_{\text{regen}}$** | Motor/inverter traction efficiency ($0 < \eta_{\text{drive}} \le 1$) and regenerative braking recovery efficiency ($0 \le \eta_{\text{regen}} < 1$). |
| **$P_{\text{motor}}$, $P_{\text{AC}}$** | Electrical power drawn from/returned to battery by powertrain ($\text{W}$ / $\text{kW}$) and auxiliary/AC power ($\text{kW}$). |
| **$E_{\text{cap}}$** | Usable battery pack energy capacity ($\text{kWh}$). |
| **$\Delta$, $\nabla$** | Forward difference operator ($\Delta y_i = y_{i+1} - y_i$) and backward difference operator ($\nabla y_i = y_i - y_{i-1}$). |
| **$h$, $\phi$** | Uniform time step size ($\text{s}$) and Golden Ratio $\phi = (1 + \sqrt{5})/2 \approx 1.6180339887$. |
| **EVT / IVT / MVT** | Extreme Value Theorem / Intermediate Value Theorem / Mean Value Theorem. |
| **LU ($L$, $U$)** | Lower-triangular and Upper-triangular matrix factors satisfying $A = LU$. |
| **FR / NFR / UC** | Functional Requirement / Non-Functional Requirement / Use Case. |

### 1.4 References
1. *Lab Manual: Numerical Analysis (GSL-321)*, Department of Software Engineering, Bahria University (Karachi Campus), Labs 1–14.
2. *ISO/IEC/IEEE 29148:2018* — Systems and Software Engineering — Life Cycle Processes — Requirements Engineering.
3. Approved Project Proposal: `docs/EcoRoute_Project_Proposal.docx` (26/11/2026).

---

## 2. Overall Description

### 2.1 System Architecture & Data-Flow Pipeline
EcoRoute follows a strict 4-layer modular architecture so every numerical method can be unit-tested independently of the UI and database:

```text
+=============================================================================+
|             LAYER 1: PRESENTATION (Streamlit + Plotly/Matplotlib)           |
|  [1. Overview & Trip]  [2. Interp & Accel]  [3. Power & Integration]        |
|  [4. SoC ODE & Roots]  [5. Eco-Speed Opt.]  [6. Multi-Cell LU Pack]         |
|  [7. Error Lab, Calculus Theorems & Run History / Export]                   |
+======================================+======================================+
                                       |
+======================================v======================================+
|                LAYER 2: APPLICATION & EV PHYSICS SERVICES                   |
|   physics/ev_model.py (Longitudinal Power & Steady-State Wh/km)             |
|   services/csv_loader.py (Validation & Presets)                             |
|   services/pipeline.py (End-to-End Orchestrator & Report Generator)         |
+======================================+======================================+
                                       |
+======================================v======================================+
|              LAYER 3: NUMERICAL ENGINE PACKAGE (ecoroute_core/)             |
|   errors.py (Lab 2)        | calculus.py (Lab 3)     | roots.py (Labs 4-5)  |
|   interpolation.py (L6-7)  | differentiation.py (L8) | integration.py (L9-10)|
|   ode.py (Labs 11-12)      | optimization.py (Lab 13)| linalg_lu.py (Lab 14)|
+======================================+======================================+
                                       |
+======================================v======================================+
|                   LAYER 4: PERSISTENCE (SQLite — ecoroute.db)               |
|  ev_profiles | driving_trips | trip_telemetry_points                        |
|  simulation_runs | battery_pack_configs                                     |
+=============================================================================+
```

**End-to-End Computational Pipeline:**
```text
Uneven CSV (t_i, v_i)
   │
   ├──► [Lab 10] Unequal-Segment Trapezoidal ──► Raw Distance Baseline
   │
   ▼
[Labs 6-7] Divided Diff / Lagrange (Windowed Cubic) ──► Uniform 1s Grid v(t)
   │
   ▼
[Lab 8] Forward / Backward Differentiation ──► Instantaneous Acceleration a(t) = dv/dt
   │
   ▼
[EV Physics] Aero + Rolling + Inertial + Regen + AC ──► Electrical Power P(t)
   │
   ├──► [Labs 9-10] Trapezoidal / Simpson 1/3 / Simpson 3/8 ──► Distance (km) & Energy (kWh)
   │
   ├──► [Labs 11-12] Euler / Improved Euler / RK2 / RK3 / RK4 ──► Battery SoC(t) Curve
   │         │
   │         ▼
   │    [Labs 3-5] IVT + Bisection / False Pos / Newton / Fixed-Point ──► Depletion Time (SoC=0)
   │
   ├──► [Labs 3 & 13] Golden Section Search + EVT ──► Optimal Eco-Cruising Speed v* & Max Range
   │
   ├──► [Lab 14] Doolittle & Crout LU Decomposition ──► Multi-Cell Pack Voltages & Currents
   │
   └──► [Labs 2-3] Sensor Error Propagation + EVT/MVT + Truncation/Round-Off Benchmarks
```

### 2.2 User Classes and Characteristics
1. **EV Analyst / Engineering Student (Primary End User):** Uploads driving CSVs, tunes EV parameters, compares numerical methods visually, and exports reports.
2. **Academic Evaluator (Course & Lab Instructors):** Inspects individual lab implementations, checks mathematical convergence tables, verifies handling of edge cases (Runge's phenomenon, singular matrices, stagnation), and grades syllabus coverage during viva.
3. **Project Developers (`@maazahmed001`, `@hamzasworld786`, `@omer9618`):** Maintain clean PEP 8 modules, execute `pytest`, and collaborate via Git branches and Pull Requests linked to GitHub Project issues.

### 2.3 Operating Environment
* **Operating Systems:** Windows 10/11 (primary), macOS, Linux.
* **Python Version:** Python 3.11+ (verified on Python 3.12).
* **Dependencies:** `streamlit>=1.32`, `numpy>=1.26`, `pandas>=2.2`, `sympy>=1.12`, `plotly>=5.20`, `matplotlib>=3.8`, `pytest>=8.0`, built-in `sqlite3`.
* **Web Browser:** Chrome, Edge, or Firefox accessing `http://localhost:8501`.

### 2.4 Design & Numerical Implementation Constraints
1. **From-Scratch Numerical Core:** Every method from Labs 2–14 **shall** be implemented from scratch in `ecoroute_core/`. Third-party black-box solvers (`scipy.integrate`, `scipy.optimize`, `scipy.interpolate`, `numpy.linalg.solve`) **must not** replace core lab algorithms (`SymPy` is permitted solely for symbolic differentiation and analytical reference verification).
2. **Correction of Lab Manual Pitfalls (Mandatory Hardening):**
   * **Runge's Phenomenon Guard (Lab 7):** Default to **local 4-point windowed cubic** Divided Difference / Lagrange interpolation when $N > 8$ points, with an explicit UI toggle to compare against global $N$-point polynomial oscillation.
   * **Lab 8 Derivative Formula Fix:** Use exact finite-difference terms $\frac{\Delta^i y_0}{i}$ and $\frac{\nabla^i y_n}{i}$ (correcting the manual's sample-code typo `(y[index][i] ** i) / i`).
   * **Labs 9–10 Simpson's Composite Fallback:** Validate $n \equiv 0 \pmod 2$ for Simpson's 1/3 and $n \equiv 0 \pmod 3$ for Simpson's 3/8; automatically apply composite tail handling (e.g., Simpson 3/8 + Simpson 1/3 or 1-segment Trapezoidal tail) whenever arbitrary $n$ is provided, and report the exact sub-rule composition used.
   * **Labs 11–12 Floating-Point Loop Safety:** Iterate ODE steps using exact integer count $N = \text{round}((t_{\text{end}} - t_0)/h)$ rather than `while t0 < t:` to eliminate floating-point step overshoot.
   * **Lab 14 Singularity & Zero-Pivot Protection:** Check $|U_{ii}| < 10^{-12}$ (Doolittle) and $|L_{ii}| < 10^{-12}$ (Crout) before division, returning clear diagnostic errors for singular/zero-pivot matrices (with optional partial pivoting $PA=LU$ toggle).

---

## 3. Mathematical & Physical Modeling Specification

### 3.1 Built-In EV Vehicle Presets

| Preset Vehicle | $E_{\text{cap}}$ (kWh) | Mass $m$ (kg) | $C_d$ | Frontal Area $A$ ($\text{m}^2$) | $C_{rr}$ | $\eta_{\text{drive}}$ | $\eta_{\text{regen}}$ | Default $P_{\text{AC}}$ (kW) |
| :--- | :---: | :---: | :---: | :---: | :---: | :---: | :---: | :---: |
| **Tesla Model 3 RWD** | `60.0` | `1760` | `0.23` | `2.22` | `0.0085` | `0.90` | `0.65` | `1.2` |
| **BYD Atto 3** | `60.5` | `1750` | `0.29` | `2.45` | `0.0095` | `0.88` | `0.60` | `1.5` |
| **Nissan Leaf (40 kWh)** | `40.0` | `1580` | `0.28` | `2.29` | `0.0100` | `0.87` | `0.58` | `1.3` |

### 3.2 Longitudinal EV Power Model
Given speed $v$ ($\text{m/s}$), acceleration $a = dv/dt$ ($\text{m/s}^2$), headwind $v_{\text{wind}}$ ($\text{m/s}$, default $0$), and road grade $\theta$ (default $0$):

$$F_{\text{aero}} = \frac{1}{2}\rho C_d A (v + v_{\text{wind}})^2, \quad F_{\text{roll}} = C_{rr} m g \cos\theta, \quad F_{\text{grade}} = m g \sin\theta, \quad F_{\text{inertia}} = m a$$

$$P_{\text{wheel}}(t) = (F_{\text{aero}} + F_{\text{roll}} + F_{\text{grade}} + F_{\text{inertia}}) \cdot v(t)$$

Battery electrical power demand $P_{\text{batt}}(t)$ (in $\text{W}$):

$$P_{\text{batt}}(t) = \begin{cases} \dfrac{P_{\text{wheel}}(t)}{\eta_{\text{drive}}} + P_{\text{AC}} & \text{if } P_{\text{wheel}}(t) \ge 0 \text{ (traction)} \\[10pt] P_{\text{wheel}}(t) \cdot \eta_{\text{regen}} + P_{\text{AC}} & \text{if } P_{\text{wheel}}(t) < 0 \text{ (regenerative braking)} \end{cases}$$

### 3.3 Core Numerical Method Formulations (Labs 2–14)
* **Error Propagation (Lab 2):**
  $$\Delta R_{\text{add/sub}} = \sqrt{(\Delta A)^2 + (\Delta B)^2}, \qquad \Delta R_{\text{mul/div}} = |R|\sqrt{\left(\frac{\Delta A}{A}\right)^2 + \left(\frac{\Delta B}{B}\right)^2}$$
* **Calculus Theorems (Lab 3):** EVT via endpoints + real roots of $f'(x)=0$ in $(a,b)$; IVT via $f(a)f(b) < 0$; MVT solving $f'(c) = \frac{f(b)-f(a)}{b-a}$ for $c \in (a,b)$.
* **Root-Finding (Labs 4–5):**
  * Bisection: $c = (a+b)/2$
  * False Position: $c = a - \frac{f(a)(b-a)}{f(b)-f(a)}$
  * Newton-Raphson: $x_{k+1} = x_k - \frac{f(x_k)}{f'(x_k)}$
  * Fixed-Point: $x_{k+1} = g(x_k)$ with convergence check $|g'(x_0)| < 1$
* **Interpolation (Labs 6–7):**
  * Newton Forward ($u = (x - x_0)/h$): $P(x) = y_0 + \sum_{k=1}^{n-1} \frac{u(u-1)\cdots(u-k+1)}{k!}\Delta^k y_0$
  * Newton Backward ($u = (x - x_{n-1})/h$): $P(x) = y_{n-1} + \sum_{k=1}^{n-1} \frac{u(u+1)\cdots(u+k-1)}{k!}\nabla^k y_{n-1}$
  * Newton Divided Difference: $P(x) = f[x_0] + \sum_{k=1}^{n-1} f[x_0,\dots,x_k]\prod_{j=0}^{k-1}(x - x_j)$
  * Lagrange: $P(x) = \sum_{i=0}^{n-1} y_i \prod_{j \ne i} \frac{x - x_j}{x_i - x_j}$
* **Differentiation (Lab 8):**
  $$\left.\frac{dy}{dx}\right|_{x_0} = \frac{1}{h}\left(\Delta y_0 - \frac{\Delta^2 y_0}{2} + \frac{\Delta^3 y_0}{3} - \cdots\right), \qquad \left.\frac{dy}{dx}\right|_{x_n} = \frac{1}{h}\left(\nabla y_n + \frac{\nabla^2 y_n}{2} + \frac{\nabla^3 y_n}{3} + \cdots\right)$$
* **Integration (Labs 9–10):**
  * Trapezoidal: $\frac{h}{2}[y_0 + 2\sum_{i=1}^{n-1} y_i + y_n]$
  * Simpson's 1/3 (even $n$): $\frac{h}{3}[y_0 + 4\sum_{\text{odd}} y_i + 2\sum_{\text{even}} y_i + y_n]$
  * Simpson's 3/8 ($3 \mid n$): $\frac{3h}{8}[y_0 + 3\sum_{3 \nmid i} y_i + 2\sum_{3 \mid i} y_i + y_n]$
  * Unequal Segments: $\sum_{i=0}^{n-1} \frac{x_{i+1}-x_i}{2}(y_i + y_{i+1})$
* **Battery SoC ODE (Labs 11–12):**
  $$\frac{d(\text{SoC})}{dt} = f(t, \text{SoC}) = -\frac{P_{\text{batt}}(t)}{E_{\text{cap}} \cdot 3{,}600{,}000} \times 100\%$$
  Solved with **Euler** ($y_{k+1}=y_k+hf_k$), **Improved Euler / Heun** ($y_{k+1}=y_k+\frac{h}{2}(f_k + f(t_{k+1}, y_k+hf_k))$), **RK2**, **RK3**, and **RK4** ($y_{k+1} = y_k + \frac{1}{6}(k_1 + 2k_2 + 2k_3 + k_4)$).
* **Optimal Eco-Cruising Speed (Lab 13):** Minimize steady-state energy intensity ($\text{Wh/km}$) over $v \in [v_{\min}, v_{\max}]$ via **Golden Section Search**:
  $$E_{\text{Wh/km}}(v) = \frac{P_{\text{batt,steady}}(v)}{3.6 \cdot v} \quad (\text{with } v \text{ in m/s}), \qquad \text{Range}(v) = \frac{E_{\text{cap}} \cdot 1000}{E_{\text{Wh/km}}(v)}$$
* **Multi-Cell Pack Balancing Network (Lab 14):** For an $n$-cell pack with open-circuit voltages $V_i$, internal resistances $R_i$, and inter-cell balancing resistors $R_b$ connecting adjacent nodes $i$ and $i+1$, Kirchhoff's Current Law yields a symmetric tridiagonal conductance system $G\mathbf{V}_{\text{node}} = \mathbf{I}_{\text{src}}$ where:
  $$G_{ii} = \frac{1}{R_i} + \frac{1}{R_{b,i-1}} + \frac{1}{R_{b,i}}, \qquad G_{i,i\pm 1} = -\frac{1}{R_{b}}, \qquad I_{\text{src},i} = \frac{V_i}{R_i}$$
  Factorized as $G = LU$ using **Doolittle's Method** ($L_{ii}=1$) and **Crout's Method** ($U_{ii}=1$), solved via forward/backward substitution, yielding node voltages $\mathbf{V}_{\text{node}}$, balancing currents $I_{b,i} = (V_{\text{node},i} - V_{\text{node},i+1})/R_b$, $\det(G)$, and $G^{-1}$.

---

## 4. Exhaustive Functional Requirements (`FR-01` – `FR-14`)

### `FR-01`: EV Vehicle Profile Management (`@hamzasworld786`)
* `FR-01.1`: Seed 3 built-in EV presets (*Tesla Model 3 RWD*, *BYD Atto 3*, *Nissan Leaf*) into SQLite on first run.
* `FR-01.2`: Allow creating, editing, cloning, and deleting custom EV profiles with range validation ($E_{\text{cap}} > 0$, $m > 200$, $0 < \eta_{\text{drive}} \le 1$, $0 \le \eta_{\text{regen}} < 1$).
* `FR-01.3`: Allow overriding live runtime modifiers (passenger weight, AC power $\text{kW}$, headwind $\text{km/h}$, road slope $\%$) without mutating saved presets.

### `FR-02`: Drive-Cycle CSV Ingestion & Sample Datasets (`@hamzasworld786`)
* `FR-02.1`: Accept CSV file uploads containing headers `time_sec, speed_kmh` (also tolerate whitespace/case differences).
* `FR-02.2`: Validate non-empty numeric values, minimum 4 rows, strictly increasing timestamps ($t_{i+1} > t_i$), and non-negative speeds ($0 \le v \le 300\text{ km/h}$), rejecting malformed files with row-level diagnostic messages.
* `FR-02.3`: Bundle 3 realistic irregular sample CSVs in `data/`: `urban_stop_and_go.csv` (uneven 2–7s gaps), `highway_cruise.csv` (uneven 5–15s gaps), and `mixed_karachi_commute.csv` (stop-start traffic + Shahrah-e-Faisal cruise).

### `FR-03`: Uneven Telemetry Interpolation — Lab 7 (`@hamzasworld786`)
* `FR-03.1`: Implement **Newton's Divided Difference** returning both the full divided difference table and evaluated $v(t)$ values.
* `FR-03.2`: Implement **Lagrange Interpolation** returning evaluated $v(t)$ values and basis weights.
* `FR-03.3`: Default to **4-point local windowed cubic interpolation** for logs with $> 8$ points to prevent Runge's phenomenon, with a UI toggle for **global polynomial** mode to visually demonstrate high-degree oscillation.
* `FR-03.4`: Resample any irregular CSV log onto a uniform grid with configurable step $\Delta t \in \{0.5, 1.0, 2.0\}\text{ s}$ (default $1.0\text{ s}$).

### `FR-04`: Uniform Grid Interpolation & Extrapolation — Lab 6 (`@hamzasworld786`)
* `FR-04.1`: Implement **Newton's Forward Interpolation** (optimal near start of uniform table) with full forward difference table $\Delta^k y$.
* `FR-04.2`: Implement **Newton's Backward Interpolation** (optimal near end of uniform table and short-term boundary extrapolation) with full backward difference table $\nabla^k y$.
* `FR-04.3`: Allow querying speed at any arbitrary timestamp $t^*$ on the uniform grid and comparing Forward vs. Backward estimates.

### `FR-05`: Numerical Differentiation for Acceleration — Lab 8 (`@hamzasworld786`)
* `FR-05.1`: Implement corrected **Newton's Forward Differentiation** ($\frac{1}{h}\sum (-1)^{i-1}\frac{\Delta^i y_0}{i}$, order selectable $k \in \{1, 2, 3, 4\}$) for leading/interior timestamps.
* `FR-05.2`: Implement corrected **Newton's Backward Differentiation** ($\frac{1}{h}\sum \frac{\nabla^i y_n}{i}$) for trailing timestamps.
* `FR-05.3`: Compute full acceleration time-series $a(t) = dv/dt$ ($\text{m/s}^2$) and flag hard-acceleration events ($a > 2.5\text{ m/s}^2$) and regenerative braking events ($a < -0.5\text{ m/s}^2$).

### `FR-06`: EV Longitudinal Power Physics Engine (`@hamzasworld786`)
* `FR-06.1`: Compute component-wise power breakdown at every timestamp: $P_{\text{aero}}(t)$, $P_{\text{roll}}(t)$, $P_{\text{grade}}(t)$, $P_{\text{inertia}}(t)$, $P_{\text{regen}}(t)$, $P_{\text{AC}}$, and net $P_{\text{batt}}(t)$.
* `FR-06.2`: Report peak traction power ($\text{kW}$), peak regenerative braking power ($\text{kW}$), and total percentage of braking energy recovered.

### `FR-07`: Numerical Integration for Distance & Energy — Labs 9 & 10 (`@hamzasworld786`)
* `FR-07.1`: Implement **Trapezoidal Rule** and **Simpson's 1/3 Rule** (Lab 9) on uniform resampled grids.
* `FR-07.2`: Implement **Simpson's 3/8 Rule** (with automatic composite fallback when $n \bmod 3 \ne 0$) and **Unequal-Segment Trapezoidal Rule** directly on raw irregular CSV data (Lab 10).
* `FR-07.3`: Compute total trip distance ($\text{km}$), gross traction energy ($\text{kWh}$), regenerated energy ($\text{kWh}$), net energy consumed ($\text{kWh}$), and average consumption ($\text{Wh/km}$), presenting a 4-method comparison table.

### `FR-08`: Battery State-of-Charge (SoC) ODE Simulator — Labs 11 & 12 (`@maazahmed001`)
* `FR-08.1`: Implement **Euler's Method** and **Improved Euler (Predictor-Corrector / Heun)** (Lab 11) using integer step counts.
* `FR-08.2`: Implement **RK2**, **RK3**, and **RK4** (Lab 12) for the battery SoC ODE (plus support for repeated multi-cycle trip projection until depletion).
* `FR-08.3`: Allow varying step size $h \in \{1, 2, 5, 10, 20\}\text{ s}$ and plot all 5 trajectories simultaneously alongside a global truncation error table (vs. fine-step RK4 reference).

### `FR-09`: Battery Depletion & Reserve Root-Finding — Labs 4 & 5 (`@omer9618`)
* `FR-09.1`: Implement **Bisection Method** and **False Position (Regula Falsi)** (Lab 4) with automatic IVT bracket validation ($f(a)f(b) < 0$).
* `FR-09.2`: Implement **Newton-Raphson Method** (with zero-derivative protection $|f'(x)| < 10^{-15}$) and **Fixed-Point Iteration** (with convergence condition check $|g'(x)| < 1$ and divergence guard) (Lab 5).
* `FR-09.3`: Solve both $\text{SoC}(t) = 0\%$ (exact empty battery time & total range) and $\text{SoC}(t) = 15\%$ (low-battery charging warning threshold) within user-configurable tolerance $\epsilon \in [10^{-8}, 10^{-2}]$.
* `FR-09.4`: Record and display full per-iteration tables $(k, x_k, f(x_k), |\Delta x|)$, convergence speed bar chart, and log-scale error decay curve.

### `FR-10`: Optimal Eco-Cruising Speed Optimizer — Lab 13 (`@maazahmed001`)
* `FR-10.1`: Implement **Golden Section Search** (`golden_section_min` for minimum $\text{Wh/km}$ and `golden_section_max` for maximum range in $\text{km}$) over $[v_{\min}, v_{\max}]$ (default $[15, 160]\text{ km/h}$).
* `FR-10.2`: Record full iteration history $(k, a_k, b_k, x_1, x_2, f(x_1), f(x_2), |b_k - a_k|)$ to visualize Golden Ratio interval shrinkage.
* `FR-10.3`: Provide sensitivity analysis showing how optimal speed $v^*$ shifts as AC power ($0$–$4\text{ kW}$), passenger payload, or headwind changes, cross-verified symbolically using **EVT (`SymPy`)**.

### `FR-11`: Multi-Cell Battery Pack Balancing Solver — Lab 14 (`@omer9618`)
* `FR-11.1`: Auto-assemble an $n$-cell battery pack resistor balancing conductance system $G\mathbf{V} = \mathbf{I}$ for $2 \le n \le 8$ configurable cells (plus custom $n \times n$ matrix input mode).
* `FR-11.2`: Implement **Doolittle's Method** ($L_{ii}=1$) and **Crout's Method** ($U_{ii}=1$) for LU Decomposition with zero-pivot singularity detection.
* `FR-11.3`: Implement forward substitution ($L\mathbf{y}=\mathbf{b}$), backward substitution ($U\mathbf{x}=\mathbf{y}$), determinant calculation ($\det(A)$), and matrix inversion ($A^{-1}$ via $LU$ columns).
* `FR-11.4`: Display $L$, $U$, $\det(A)$, $A^{-1}$, solved cell node voltages, inter-cell balancing currents, and verification residual $\|A\mathbf{x} - \mathbf{b}\|_\infty$.

### `FR-12`: Error Analysis, Uncertainty Propagation & Calculus Verifier — Labs 2 & 3 (`@omer9618`)
* `FR-12.1`: Implement absolute error, relative error ($\%$), round-off error comparison (floating-point vs. scaled integer arithmetic), and truncation error study (Taylor series / ODE step size).
* `FR-12.2`: Propagate user-defined sensor uncertainties ($\pm\Delta v$ speed sensor, $\pm\Delta V$ voltage sensor, $\pm\Delta E$ capacity tolerance) into final energy and remaining range confidence intervals ($\text{Range} \pm \Delta\text{Range}$).
* `FR-12.3`: Implement **EVT** (global min/max speed & power on trip interval), **IVT** (root existence guarantee for $\text{SoC}(t)=0$), and **MVT** (finding timestamp $c$ where instantaneous acceleration equals average trip acceleration) with annotated plots.

### `FR-13`: Interactive Multi-Page Streamlit Dashboard (`@maazahmed001`, `@hamzasworld786`, `@omer9618`)
* `FR-13.1`: Provide persistent sidebar controls (EV preset, CSV uploader/sample selector, initial SoC, AC load, step size $h$, tolerance $\epsilon$) and top KPI summary cards.
* `FR-13.2`: Provide 7 structured views: *(1) Overview & Trip Setup*, *(2) Interpolation & Acceleration (Labs 6–8)*, *(3) Power & Integration (Labs 9–10)*, *(4) Battery SoC ODE & Depletion Root-Finder (Labs 4–5, 11–12)*, *(5) Eco-Speed Optimizer (Lab 13)*, *(6) Multi-Cell LU Pack (Lab 14)*, and *(7) Error Analysis, Calculus Theorems & Run History (Labs 2–3)*.

### `FR-14`: Persistence, Run History & Report Export (`@maazahmed001` & `@hamzasworld786`)
* `FR-14.1`: Save simulation runs, custom profiles, trips, and LU pack configurations to `ecoroute.db`.
* `FR-14.2`: Display past runs in a filterable comparison table.
* `FR-14.3`: Export processed 1-second telemetry (`CSV`) and full simulation benchmark summary (`Markdown / CSV`).

---

## 5. Use Cases (`UC-01` – `UC-08`)

| ID | Use Case | Actor | Main Flow Summary | Exception / Edge Flow |
| :---: | :--- | :--- | :--- | :--- |
| `UC-01` | Upload & Resample Irregular Trip | User | Select EV preset → Upload irregular CSV → Choose Divided Diff / Lagrange (windowed or global) → View difference table & overlaid uniform 1s speed plot. | Non-monotonic timestamps or $<4$ rows → Show exact row error; do not crash. |
| `UC-02` | Analyze Acceleration & Power Spikes | User | Run Lab 8 Forward/Backward Differentiation → Compute $a(t)$ & component power → Inspect hard-accel drain spikes vs. regen zones. | Constant speed trip → $a(t) = 0$, zero inertial/regen power handled cleanly. |
| `UC-03` | Compare Integration Accuracy | User | Compute Distance & Energy via Trapezoidal, Simpson 1/3, Simpson 3/8, and Unequal Segments → Inspect 4-way accuracy comparison table. | Odd $n$ or $3 \nmid n$ → Auto-apply composite tail rule & show notification badge. |
| `UC-04` | Simulate SoC Drain Across ODE Solvers | User | Set $\text{SoC}_0$ and step $h$ → Run Euler, Improved Euler, RK2, RK3, RK4 → Compare overlaid curves & truncation error vs. fine RK4. | Large $h$ causing drift → Highlight Euler error growth visually. |
| `UC-05` | Predict Exact Battery Depletion Time | User | Verify IVT sign change → Solve $\text{SoC}(t)=0$ and $15\%$ via Bisection, False Position, Newton, Fixed-Point → View convergence table & log plot. | Trip too short to drain battery → Auto-project repeating drive cycle or warn IVT not bracketed. |
| `UC-06` | Find Optimal Eco-Cruising Speed | User | Adjust AC load / headwind / weight → Run Golden Section Search → View shrinking brackets, optimal $v^*$, max range, and EVT verification. | Invalid bounds $v_{\min} \ge v_{\max}$ → Reject with validation alert. |
| `UC-07` | Solve Multi-Cell Balancing Pack | User | Pick $n \in [2,8]$ cells & resistances → Run Doolittle & Crout LU → View $L$, $U$, $\det(G)$, $G^{-1}$, node voltages, balancing currents, and residual. | Singular matrix ($\det = 0$) or zero pivot → Catch and display diagnostic alert. |
| `UC-08` | Inspect Error Bars & Export Report | User | Set sensor tolerances ($\pm\Delta v, \pm\Delta V$) → View propagated range confidence bounds + EVT/MVT plots → Save to SQLite & download report. | DB locked / missing → Reinitialize schema safely with user notice. |

---

## 6. Software Architecture & Python Module API Contracts

### 6.1 Repository Directory Layout
```text
EcoRoute/
├── app.py                          # Streamlit main entry point
├── requirements.txt
├── README.md
├── docs/
│   ├── EcoRoute_Project_Proposal.md / .docx
│   ├── EcoRoute_SRS.md / .docx
│   └── GitHub_Project_Board.md
├── data/
│   ├── urban_stop_and_go.csv
│   ├── highway_cruise.csv
│   └── mixed_karachi_commute.csv
├── ecoroute_core/                  # Pure from-scratch numerical algorithms (NO UI/DB imports)
│   ├── __init__.py
│   ├── types.py                    # Shared dataclasses (RootResult, ODEResult, LUResult, ...)
│   ├── errors.py                   # Lab 2: abs/rel, propagation, round-off, truncation
│   ├── calculus.py                 # Lab 3: EVT, IVT, MVT
│   ├── roots.py                    # Labs 4-5: Bisection, False Pos, Newton, Fixed-Point
│   ├── interpolation.py            # Labs 6-7: Forward, Backward, Divided Diff, Lagrange
│   ├── differentiation.py          # Lab 8: Forward & Backward differentiation
│   ├── integration.py              # Labs 9-10: Trap, Simpson 1/3, Simpson 3/8, Unequal
│   ├── ode.py                      # Labs 11-12: Euler, Improved Euler, RK2, RK3, RK4
│   ├── optimization.py             # Lab 13: Golden Section Search (min & max)
│   └── linalg_lu.py                # Lab 14: Doolittle, Crout, solve, det, inverse
├── physics/
│   ├── ev_model.py                 # EVProfile dataclass, presets, power & Wh/km models
│   └── battery_pack.py             # n-cell resistor balancing Kirchhoff matrix builder
├── database/
│   └── db.py                       # SQLite schema initialization & CRUD queries
├── services/
│   ├── csv_loader.py               # CSV parser & validator
│   └── pipeline.py                 # Full trip simulation orchestrator & report exporter
├── ui/
│   ├── sidebar.py
│   ├── page_overview.py
│   ├── page_interp_diff.py
│   ├── page_integration.py
│   ├── page_ode_roots.py
│   ├── page_optimizer.py
│   ├── page_lu_pack.py
│   └── page_errors_history.py
└── tests/
    ├── conftest.py                 # Shared fixtures & SymPy ground-truth helpers
    ├── test_errors_calculus.py     # Labs 2-3
    ├── test_roots.py               # Labs 4-5
    ├── test_interp_diff.py         # Labs 6-8
    ├── test_integration.py         # Labs 9-10
    ├── test_ode_opt.py             # Labs 11-13
    ├── test_lu_pack.py             # Lab 14
    └── test_physics_db_pipeline.py # Physics, SQLite, CSV & end-to-end integration
```

### 6.2 Core Numerical Function Contracts
* `interpolation.py`: `newton_forward(x, y, x_q)`, `newton_backward(x, y, x_q)`, `newton_divided_diff(x, y, x_q, window=4)`, `lagrange_interpolate(x, y, x_q, window=4)`, `resample_uniform(t, v, dt=1.0, method="divided_diff", window=4)`
* `differentiation.py`: `newton_forward_diff(x, y, index, order=3)`, `newton_backward_diff(x, y, index, order=3)`, `differentiate_series(t, v, order=3)`
* `integration.py`: `trapezoidal(x, y)`, `simpson_one_third(x, y)`, `simpson_three_eighth(x, y)`, `trapezoidal_unequal(x, y)`
* `ode.py`: `euler(f, t0, y0, t_end, h)`, `improved_euler(f, t0, y0, t_end, h)`, `rk2(f, t0, y0, t_end, h)`, `rk3(f, t0, y0, t_end, h)`, `rk4(f, t0, y0, t_end, h)`
* `roots.py`: `bisection(f, a, b, tol=1e-6, max_iter=100)`, `false_position(f, a, b, tol=1e-6, max_iter=100)`, `newton_raphson(f, df, x0, tol=1e-6, max_iter=100)`, `fixed_point(g, x0, tol=1e-6, max_iter=100)`
* `optimization.py`: `golden_section_min(f, a, b, tol=1e-5)`, `golden_section_max(f, a, b, tol=1e-5)`
* `linalg_lu.py`: `doolittle_lu(A)`, `crout_lu(A)`, `solve_lu(L, U, b)`, `determinant_lu(L, U)`, `inverse_lu(L, U)`

---

## 7. Database Architecture & Data Dictionary (SQLite — `ecoroute.db`)

```text
ev_profiles (1) ──────< (N) driving_trips (1) ──────< (N) trip_telemetry_points
     │                           │
     │                           └──────< (N) simulation_runs
     │
     └──────< (N) battery_pack_configs
```

### 7.1 `ev_profiles`
| Column | SQL Type | Constraints | Description |
| :--- | :--- | :--- | :--- |
| `profile_id` | `INTEGER` | `PRIMARY KEY AUTOINCREMENT` | Unique EV profile identifier |
| `name` | `TEXT` | `NOT NULL UNIQUE` | Display name (e.g., `Tesla Model 3 RWD`) |
| `battery_capacity_kwh` | `REAL` | `NOT NULL CHECK(> 0)` | Usable pack capacity ($\text{kWh}$) |
| `mass_kg` | `REAL` | `NOT NULL CHECK(> 0)` | Vehicle mass ($\text{kg}$) |
| `drag_coeff` | `REAL` | `NOT NULL CHECK(> 0)` | Aerodynamic drag coefficient $C_d$ |
| `frontal_area_m2` | `REAL` | `NOT NULL CHECK(> 0)` | Frontal area $A$ ($\text{m}^2$) |
| `rolling_resistance` | `REAL` | `NOT NULL CHECK(> 0)` | Rolling resistance coefficient $C_{rr}$ |
| `drive_efficiency` | `REAL` | `NOT NULL DEFAULT 0.90` | Drivetrain efficiency $\eta_{\text{drive}}$ |
| `regen_efficiency` | `REAL` | `NOT NULL DEFAULT 0.60` | Regenerative recovery efficiency $\eta_{\text{regen}}$ |
| `ac_power_kw` | `REAL` | `NOT NULL DEFAULT 1.2` | Default auxiliary/AC load ($\text{kW}$) |
| `is_preset` | `INTEGER` | `NOT NULL DEFAULT 0` | `1` for built-in presets, `0` for custom |
| `created_at` | `TEXT` | `NOT NULL DEFAULT CURRENT_TIMESTAMP` | Creation UTC timestamp |

### 7.2 `driving_trips`
| Column | SQL Type | Constraints | Description |
| :--- | :--- | :--- | :--- |
| `trip_id` | `INTEGER` | `PRIMARY KEY AUTOINCREMENT` | Unique trip identifier |
| `profile_id` | `INTEGER` | `NOT NULL REFERENCES ev_profiles(profile_id) ON DELETE CASCADE` | Associated EV profile |
| `trip_name` | `TEXT` | `NOT NULL` | Trip label |
| `source_filename` | `TEXT` | `NOT NULL` | Original uploaded/sample CSV filename |
| `raw_point_count` | `INTEGER` | `NOT NULL` | Number of raw uneven CSV rows |
| `duration_sec` | `REAL` | `NOT NULL` | Total elapsed trip duration ($\text{s}$) |
| `uploaded_at` | `TEXT` | `NOT NULL DEFAULT CURRENT_TIMESTAMP` | Upload timestamp |

### 7.3 `trip_telemetry_points`
| Column | SQL Type | Constraints | Description |
| :--- | :--- | :--- | :--- |
| `point_id` | `INTEGER` | `PRIMARY KEY AUTOINCREMENT` | Row identifier |
| `trip_id` | `INTEGER` | `NOT NULL REFERENCES driving_trips(trip_id) ON DELETE CASCADE` | Parent trip |
| `time_sec` | `REAL` | `NOT NULL` | Timestamp ($\text{s}$) |
| `speed_kmh` | `REAL` | `NOT NULL` | Speed ($\text{km/h}$) |
| `acceleration_ms2` | `REAL` | `NULL` | Computed acceleration ($\text{m/s}^2$) |
| `power_kw` | `REAL` | `NULL` | Net battery electrical power ($\text{kW}$) |
| `is_interpolated` | `INTEGER` | `NOT NULL DEFAULT 0` | `0` = raw CSV point, `1` = resampled point |

### 7.4 `simulation_runs`
| Column | SQL Type | Constraints | Description |
| :--- | :--- | :--- | :--- |
| `run_id` | `INTEGER` | `PRIMARY KEY AUTOINCREMENT` | Unique simulation run ID |
| `trip_id` | `INTEGER` | `NOT NULL REFERENCES driving_trips(trip_id) ON DELETE CASCADE` | Simulated trip |
| `interpolation_method` | `TEXT` | `NOT NULL` | e.g., `divided_diff_windowed`, `lagrange` |
| `integration_method` | `TEXT` | `NOT NULL` | e.g., `simpson_1_3`, `simpson_3_8`, `trapezoidal` |
| `ode_method` | `TEXT` | `NOT NULL` | e.g., `rk4`, `improved_euler`, `euler` |
| `root_method` | `TEXT` | `NOT NULL` | e.g., `newton_raphson`, `bisection` |
| `step_size_h` | `REAL` | `NOT NULL` | ODE step size ($\text{s}$) |
| `total_distance_km` | `REAL` | `NOT NULL` | Integrated trip distance ($\text{km}$) |
| `total_energy_kwh` | `REAL` | `NOT NULL` | Net integrated energy ($\text{kWh}$) |
| `initial_soc_pct` | `REAL` | `NOT NULL` | Initial battery SoC ($\%$) |
| `final_soc_pct` | `REAL` | `NOT NULL` | Final battery SoC ($\%$) |
| `depletion_time_sec` | `REAL` | `NULL` | Predicted time to $\text{SoC}=0\%$ ($\text{s}$) |
| `optimal_speed_kmh` | `REAL` | `NOT NULL` | Golden Section optimal cruising speed ($\text{km/h}$) |
| `max_range_km` | `REAL` | `NOT NULL` | Maximum range at optimal speed ($\text{km}$) |
| `propagated_error_pct` | `REAL` | `NOT NULL` | Propagated relative uncertainty ($\%$) |
| `created_at` | `TEXT` | `NOT NULL DEFAULT CURRENT_TIMESTAMP` | Execution timestamp |

### 7.5 `battery_pack_configs`
| Column | SQL Type | Constraints | Description |
| :--- | :--- | :--- | :--- |
| `pack_id` | `INTEGER` | `PRIMARY KEY AUTOINCREMENT` | Unique pack calculation ID |
| `profile_id` | `INTEGER` | `NOT NULL REFERENCES ev_profiles(profile_id) ON DELETE CASCADE` | Associated EV profile |
| `num_cells` | `INTEGER` | `NOT NULL CHECK(num_cells BETWEEN 2 AND 8)` | Number of cells modeled |
| `lu_method` | `TEXT` | `NOT NULL` | `doolittle` or `crout` |
| `matrix_a_json` | `TEXT` | `NOT NULL` | Serialized $n \times n$ conductance matrix $G$ |
| `vector_b_json` | `TEXT` | `NOT NULL` | Serialized current source vector $\mathbf{I}$ |
| `solution_x_json` | `TEXT` | `NOT NULL` | Serialized solved cell node voltages |
| `determinant` | `REAL` | `NOT NULL` | $\det(G)$ |
| `residual_norm` | `REAL` | `NOT NULL` | $\|A\mathbf{x} - \mathbf{b}\|_\infty$ verification error |
| `created_at` | `TEXT` | `NOT NULL DEFAULT CURRENT_TIMESTAMP` | Execution timestamp |

---

## 8. Non-Functional Requirements (`NFR-01` – `NFR-12`)

| ID | Category | Specification | Verification Method |
| :---: | :--- | :--- | :--- |
| `NFR-01` | **Performance** | Full simulation (resampling + differentiation + 4 integrations + 5 ODEs + 4 root-finders) on a 600s drive cycle completes in **< 2.0 s**. | Timing test in `pytest` |
| `NFR-02` | **Root & Opt. Accuracy** | Bisection, False Position, Newton-Raphson, Fixed-Point, and Golden Section Search converge within $10^{-6}$ of `SymPy` exact roots/extrema. | `pytest` vs `SymPy` |
| `NFR-03` | **Integration Order** | Simpson's 1/3 and 3/8 achieve exact results (within $10^{-10}$) on cubic polynomials; Trapezoidal error scales as $O(h^2)$. | `pytest` polynomial tests |
| `NFR-04` | **ODE Order** | Global error scales as $O(h)$ for Euler, $O(h^2)$ for Improved Euler/RK2, $O(h^3)$ for RK3, and $O(h^4)$ for RK4 on analytical IVPs. | `pytest` step-halving tests |
| `NFR-05` | **LU Residual Accuracy** | Both Doolittle and Crout achieve $\|A\mathbf{x} - \mathbf{b}\|_\infty < 10^{-10}$ and $\|AA^{-1} - I\|_\infty < 10^{-10}$ on well-conditioned matrices. | `pytest` linear algebra suite |
| `NFR-06` | **Reliability** | Invalid CSVs, non-bracketing intervals, zero derivatives, divergent fixed-point maps, and singular matrices never raise unhandled exceptions in UI. | Negative edge-case tests |
| `NFR-07` | **Usability** | Every dashboard view shows the governing formula, method selector, interactive Plotly graph, and human-readable interpretation banner. | Manual UX & viva review |
| `NFR-08` | **Maintainability** | Strict decoupling between `ecoroute_core/`, `physics/`, `database/`, and `ui/`; PEP 8 formatting and docstrings on all public functions. | Code review & linting |
| `NFR-09` | **Test Coverage** | Every numerical function in `ecoroute_core/` has at least 1 normal analytical test and 1 edge/failure-case test in `tests/`. | `pytest` run report |
| `NFR-10` | **Portability** | Runs cleanly on Windows/macOS/Linux with `pip install -r requirements.txt` and `streamlit run app.py` with zero external services required. | Clean venv smoke test |
| `NFR-11` | **Input Security** | All SQLite operations use parameterized queries (`?`); CSV uploads enforce size limits ($\le 5\text{ MB}$) and strict numeric coercion (no `eval()`). | Static code audit |
| `NFR-12` | **Reproducibility** | Deterministic outputs across runs; every saved `simulation_runs` record stores exact solver names, parameters, and step size $h$. | Regression test |

---

## 9. Verification & QA Strategy (`pytest`)
All verification tests live in `tests/` and benchmark every custom solver against known analytical solutions (computed symbolically via `SymPy` or textbook lab manual tasks):
1. **Lab 2–3 Tests (`test_errors_calculus.py`):** Verify error propagation against manual Lab 2 cuboid/shape values, integer-sqrt rounding error, $\pi$ Taylor truncation decay, and EVT/IVT/MVT on Lab 3 polynomials.
2. **Lab 4–5 Tests (`test_roots.py`):** Verify all 4 root-finders on Lab 4 & 5 transcendental/polynomial equations plus EV $\text{SoC}(t)=0$, non-bracketing rejection, zero-derivative handling, and divergence detection.
3. **Lab 6–8 Tests (`test_interp_diff.py`):** Verify exact reproduction of degree $\le 3$ polynomials, Lab 6 $\tan(0.12)$ & $x=300$ values, Lab 7 uneven data, Runge's phenomenon guard, and Lab 8 corrected forward/backward derivatives against exact `SymPy` derivatives.
4. **Lab 9–10 Tests (`test_integration.py`):** Verify Trapezoidal, Simpson 1/3, Simpson 3/8 (including arbitrary-$n$ composite fallback), and Unequal Segments against `SymPy` definite integrals.
5. **Lab 11–13 Tests (`test_ode_opt.py`):** Verify Euler, Improved Euler, RK2, RK3, RK4 against exact analytical ODE $y' = -2y + x^3 e^{-2x}$ and verify RK4 error $\ll$ Euler error; verify Golden Section Search against `SymPy` analytical minimum of $E_{\text{Wh/km}}(v)$.
6. **Lab 14 Tests (`test_lu_pack.py`):** Verify Doolittle & Crout produce $LU = A$, identical $\mathbf{x}$, $\det(A)$, and $A^{-1}$ on Lab 14 matrices and 4-cell/6-cell battery packs, and raise clean errors on singular matrices.

---

## 10. Complete Traceability Matrix & Exhaustive 36-Ticket GitHub Project Plan

### 10.1 Labs 1–14 Traceability Matrix

| Lab(s) | GSL-321 Topic | SRS Req. | Python Module | Owner |
| :---: | :--- | :---: | :--- | :--- |
| **1** | Python Foundations & Matrices | All | All modules | All Members |
| **2** | Errors & Uncertainty Propagation | `FR-12` | `ecoroute_core/errors.py` | Omer (`@omer9618`) |
| **3** | EVT, IVT & MVT | `FR-09, FR-10, FR-12` | `ecoroute_core/calculus.py` | Omer (`@omer9618`) |
| **4** | Bisection & False Position | `FR-09` | `ecoroute_core/roots.py` | Omer (`@omer9618`) |
| **5** | Newton-Raphson & Fixed-Point | `FR-09` | `ecoroute_core/roots.py` | Omer (`@omer9618`) |
| **6** | Newton Forward & Backward Interp. | `FR-04` | `ecoroute_core/interpolation.py` | Hamza (`@hamzasworld786`) |
| **7** | Divided Difference & Lagrange | `FR-03` | `ecoroute_core/interpolation.py` | Hamza (`@hamzasworld786`) |
| **8** | Forward & Backward Differentiation | `FR-05` | `ecoroute_core/differentiation.py` | Hamza (`@hamzasworld786`) |
| **9** | Trapezoidal & Simpson's 1/3 | `FR-07` | `ecoroute_core/integration.py` | Hamza (`@hamzasworld786`) |
| **10** | Simpson's 3/8 & Unequal Segments | `FR-07` | `ecoroute_core/integration.py` | Hamza (`@hamzasworld786`) |
| **11** | Euler & Improved Euler ODEs | `FR-08` | `ecoroute_core/ode.py` | Maaz (`@maazahmed001`) |
| **12** | Runge-Kutta (RK2, RK3, RK4) | `FR-08` | `ecoroute_core/ode.py` | Maaz (`@maazahmed001`) |
| **13** | Golden Section Search | `FR-10` | `ecoroute_core/optimization.py` | Maaz (`@maazahmed001`) |
| **14** | LU Decomposition (Doolittle & Crout) | `FR-11` | `ecoroute_core/linalg_lu.py` | Omer (`@omer9618`) |

### 10.2 Exhaustive 36-Ticket Balanced Workload Distribution (12 / 12 / 12)
Tracked live on [https://github.com/users/maazahmed001/projects/1](https://github.com/users/maazahmed001/projects/1) across **6 Milestones**:
* **M1 — Architecture, Environment & Data Foundation** (6 tickets)
* **M2 — Interpolation, Differentiation & Physics Pipeline (Labs 6–8)** (5 tickets)
* **M3 — Numerical Integration & Battery ODE Solvers (Labs 9–12)** (6 tickets)
* **M4 — Root-Finding, Optimization & Multi-Cell LU Solvers (Labs 2–5, 13–14)** (10 tickets)
* **M5 — Interactive Streamlit UI, Visualizations & Export** (5 tickets)
* **M6 — Verification, Pytest QA Suite & Viva Packaging** (4 tickets)

Total: **36 atomic tickets** — **12 assigned to `@maazahmed001`**, **12 assigned to `@hamzasworld786`**, and **12 assigned to `@omer9618`**. See `docs/GitHub_Project_Board.md` for the full 36-ticket catalog.
