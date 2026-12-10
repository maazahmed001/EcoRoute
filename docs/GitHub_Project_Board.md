# EcoRoute — Exhaustive GitHub Project Board (36 Tickets / 6 Milestones)

* **Repository:** [https://github.com/maazahmed001/EcoRoute](https://github.com/maazahmed001/EcoRoute)
* **Live Project Board:** [https://github.com/users/maazahmed001/projects/1](https://github.com/users/maazahmed001/projects/1)
* **SRS Reference:** [`docs/EcoRoute_SRS.md`](./EcoRoute_SRS.md) (Version 2.0)

## Balanced Team Workload (12 Tickets Each)

| Team Member | Enrollment No. | GitHub Handle | Tickets Assigned | Primary Ownership |
| :--- | :---: | :--- | :---: | :--- |
| **Maaz Ahmed** | `02-131232-109` | [`@maazahmed001`](https://github.com/maazahmed001) | **12** | Architecture, Docs, Battery SoC ODEs (Labs 11–12), Eco-Speed Optimizer (Lab 13), Streamlit Shell/UI, Export & Integration |
| **Hamza Tanveer** | `02-131232-122` | [`@hamzasworld786`](https://github.com/hamzasworld786) | **12** | SQLite DB, EV Presets, CSV Parser, Interpolation (Labs 6–7), Differentiation (Lab 8), EV Power Physics, Integration (Labs 9–10), Telemetry UI & Calculus QA |
| **Muhammad Omer Siddiqui** | `02-131232-067` | [`@omer9618`](https://github.com/omer9618) | **12** | Pytest Harness, Root-Finding (Labs 4–5), Multi-Cell LU Balancing (Lab 14), Errors & EVT/IVT/MVT (Labs 2–3), Solvers/LU UI & Edge-Case Hardening |

---

## Complete 36-Ticket Catalog

### Milestone 1: Architecture, Environment & Data Foundation (6 Tickets)
| # | Ticket Title | Lab / Area | SRS Ref | Priority | Assignee |
| :-: | :--- | :--- | :---: | :---: | :--- |
| 1 | `[M1][Setup] Initialize Python Package Structure, Dependencies & Shared Dataclasses` | Core Setup | `NFR-08` | High | `@maazahmed001` |
| 2 | `[M1][Docs] Finalize Exhaustive SRS v2.0, Proposal & Architecture Diagrams` | Docs | All | High | `@maazahmed001` |
| 3 | `[M1][DB] Design & Implement 5-Table SQLite Schema & Auto-Migration Layer` | Database | `FR-14` | High | `@hamzasworld786` |
| 4 | `[M1][DB] Seed Built-In EV Presets (Tesla Model 3, BYD Atto 3, Nissan Leaf) & Profile CRUD` | Database | `FR-01` | High | `@hamzasworld786` |
| 5 | `[M1][Data] Build Irregular CSV Drive-Cycle Parser, Strict Validator & 3 Sample Datasets` | Data | `FR-02` | High | `@hamzasworld786` |
| 6 | `[M1][QA] Configure Pytest Harness, Fixtures & SymPy Ground-Truth Verification Helpers` | QA | `NFR-02` | High | `@omer9618` |

### Milestone 2: Interpolation, Differentiation & Physics Pipeline (5 Tickets)
| # | Ticket Title | Lab / Area | SRS Ref | Priority | Assignee |
| :-: | :--- | :--- | :---: | :---: | :--- |
| 7 | `[M2][Lab 7] Implement Newton's Divided Difference Interpolation (Windowed Cubic & Global)` | Lab 7 | `FR-03` | High | `@hamzasworld786` |
| 8 | `[M2][Lab 7] Implement Lagrange Interpolation & Runge's Phenomenon Comparison Mode` | Lab 7 | `FR-03` | High | `@hamzasworld786` |
| 9 | `[M2][Lab 6] Implement Newton's Forward & Backward Interpolation + Difference Tables` | Lab 6 | `FR-04` | High | `@hamzasworld786` |
| 10 | `[M2][Lab 8] Implement Corrected Newton Forward & Backward Differentiation for dv/dt` | Lab 8 | `FR-05` | High | `@hamzasworld786` |
| 11 | `[M2][Physics] Implement EV Longitudinal Power Model (Aero, Rolling, Inertia, Regen & AC)` | Physics | `FR-06` | High | `@hamzasworld786` |

### Milestone 3: Numerical Integration & Battery ODE Solvers (6 Tickets)
| # | Ticket Title | Lab / Area | SRS Ref | Priority | Assignee |
| :-: | :--- | :--- | :---: | :---: | :--- |
| 12 | `[M3][Lab 9] Implement Trapezoidal & Simpson's 1/3 Numerical Integration (Distance & Energy)` | Lab 9 | `FR-07` | High | `@hamzasworld786` |
| 13 | `[M3][Lab 10] Implement Simpson's 3/8 (Composite Fallback) & Unequal-Segment Integration` | Lab 10 | `FR-07` | High | `@hamzasworld786` |
| 14 | `[M3][Lab 11] Implement Euler's Method Battery SoC ODE Solver & Step-Count Loop Guard` | Lab 11 | `FR-08` | High | `@maazahmed001` |
| 15 | `[M3][Lab 11] Implement Improved Euler (Predictor-Corrector / Heun) Battery SoC Solver` | Lab 11 | `FR-08` | High | `@maazahmed001` |
| 16 | `[M3][Lab 12] Implement Runge-Kutta ODE Solvers (RK2, RK3 & RK4) for Battery SoC` | Lab 12 | `FR-08` | High | `@maazahmed001` |
| 17 | `[M3][Labs 11-12] Build ODE Solver Benchmarker & Step-Size Truncation Error Analyzer` | Labs 11-12 | `FR-08` | Medium | `@maazahmed001` |

### Milestone 4: Root-Finding, Optimization, Multi-Cell LU & Error Analysis (10 Tickets)
| # | Ticket Title | Lab / Area | SRS Ref | Priority | Assignee |
| :-: | :--- | :--- | :---: | :---: | :--- |
| 18 | `[M4][Lab 4] Implement Bisection & False Position (Regula Falsi) Root-Finders for SoC(t)=0` | Lab 4 | `FR-09` | High | `@omer9618` |
| 19 | `[M4][Lab 5] Implement Newton-Raphson & Fixed-Point Iteration Root-Finders with Safeguards` | Lab 5 | `FR-09` | High | `@omer9618` |
| 20 | `[M4][Labs 4-5] Build Root-Finder Convergence Benchmarker & 15% Reserve Threshold Solver` | Labs 4-5 | `FR-09` | Medium | `@omer9618` |
| 21 | `[M4][Lab 13] Implement Steady-State Wh/km Objective & Golden Section Search (Min/Max)` | Lab 13 | `FR-10` | High | `@maazahmed001` |
| 22 | `[M4][Lab 13] Add Optimal Eco-Speed Sensitivity Sweep (AC Load, Mass & Headwind vs Range)` | Lab 13 | `FR-10` | Medium | `@maazahmed001` |
| 23 | `[M4][Lab 14] Build n-Cell EV Battery Pack Balancing Resistor Network Matrix Generator` | Lab 14 | `FR-11` | High | `@omer9618` |
| 24 | `[M4][Lab 14] Implement Doolittle's & Crout's LU Decomposition with Zero-Pivot Checks` | Lab 14 | `FR-11` | High | `@omer9618` |
| 25 | `[M4][Lab 14] Implement Forward/Backward Substitution, Determinant, Matrix Inverse & Residual` | Lab 14 | `FR-11` | High | `@omer9618` |
| 26 | `[M4][Lab 2] Implement Error Metrics (Abs/Rel/Round-Off/Trunc) & Sensor Uncertainty Propagation` | Lab 2 | `FR-12` | High | `@omer9618` |
| 27 | `[M4][Lab 3] Implement EVT (Peak Power/Speed), IVT (Depletion) & MVT (Acceleration) Verifiers` | Lab 3 | `FR-12` | High | `@omer9618` |

### Milestone 5: Interactive Streamlit UI, Visualizations & Export (5 Tickets)
| # | Ticket Title | Lab / Area | SRS Ref | Priority | Assignee |
| :-: | :--- | :--- | :---: | :---: | :--- |
| 28 | `[M5][UI] Build Streamlit App Shell, Navigation Sidebar, EV Selector & KPI Banner` | UI Shell | `FR-13` | High | `@maazahmed001` |
| 29 | `[M5][UI] Build Interpolation, Acceleration & Integration Interactive Dashboard Pages` | UI L6-10 | `FR-13` | High | `@hamzasworld786` |
| 30 | `[M5][UI] Build SoC ODE Simulator & Golden Section Eco-Speed Interactive Plotly Views` | UI L11-13 | `FR-13` | High | `@maazahmed001` |
| 31 | `[M5][UI] Build Root-Finding Convergence, Multi-Cell LU Pack & Error Analysis Dashboard Pages` | UI L2-5,14 | `FR-13` | High | `@omer9618` |
| 32 | `[M5][UI] Build Simulation Run History Viewer & CSV/Markdown Summary Report Exporter` | UI Export | `FR-14` | Medium | `@maazahmed001` |

### Milestone 6: Verification, Pytest QA Suite & Final Viva Packaging (4 Tickets)
| # | Ticket Title | Lab / Area | SRS Ref | Priority | Assignee |
| :-: | :--- | :--- | :---: | :---: | :--- |
| 33 | `[M6][QA] Write Pytest Verification Suite for Labs 6-10, EV Physics & SQLite Persistence` | QA L6-10 | `NFR-03/09` | High | `@hamzasworld786` |
| 34 | `[M6][QA] Write Pytest Verification Suite for Labs 2-5 & 11-14 Solvers vs SymPy Benchmarks` | QA L2-5,11-14 | `NFR-02/04/05` | High | `@omer9618` |
| 35 | `[M6][QA] Edge-Case Hardening (Bad CSVs, Singular Matrices, Zero Derivatives, Divergence)` | QA Hardening | `NFR-06/11` | High | `@omer9618` |
| 36 | `[M6][Integration] End-to-End Pipeline Orchestrator, Performance Profiling (<2s) & Viva Demo` | Integration | `NFR-01/10` | High | `@maazahmed001` |
