# EcoRoute — GitHub Project Board Plan
**Repository:** [https://github.com/maazahmed001/EcoRoute](https://github.com/maazahmed001/EcoRoute)
**Projects URL:** [https://github.com/maazahmed001/EcoRoute/projects](https://github.com/maazahmed001/EcoRoute/projects)

## Team Members
| Member | Enrollment No. | GitHub |
| :--- | :--- | :--- |
| **Maaz Ahmed** | `02-131232-109` | [`@maazahmed001`](https://github.com/maazahmed001) |
| **Hamza Tanveer** | `02-131232-122` | [`@hamzasworld786`](https://github.com/hamzasworld786) |
| **Omer Siddiqui** | `02-131232-067` | [`@omer9618`](https://github.com/omer9618) |

---

## Project Metadata
* **Project Title:** `EcoRoute — EV Battery & Range Predictor`
* **Template:** Board (Kanban: `Todo` / `In Progress` / `Done`)
* **Short Description:** `GSL-321 Numerical Analysis Final Project — EV Battery Drain, Range Predictor & Eco-Speed Optimizer | Team: @maazahmed001, @hamzasworld786, @omer9618`

---

## Board Issues & Team Assignments (12 Tasks / 4 Milestones)

| # | Milestone | Issue Title | Label | Assignee |
| :-: | :--- | :--- | :--- | :--- |
| 1 | M1: Foundation & Data Pipeline | `[Setup] Repository Architecture, Core Package & SRS Baseline` | `setup` | `@maazahmed001` |
| 2 | M1: Foundation & Data Pipeline | `[Data & DB] CSV Drive-Cycle Parser, EV Physics Power Model & SQLite Schema` | `database` | `@hamzasworld786` |
| 3 | M2: Core Numerical Engine | `[Labs 6-7] Telemetry Interpolation — Forward, Backward, Divided Diff & Lagrange` | `interpolation` | `@hamzasworld786` |
| 4 | M2: Core Numerical Engine | `[Lab 8] Numerical Differentiation for Acceleration dv/dt` | `calculus` | `@hamzasworld786` |
| 5 | M2: Core Numerical Engine | `[Labs 9-10] Distance & Energy Integration — Trapezoidal, Simpson 1/3, 3/8 & Unequal` | `calculus` | `@hamzasworld786` |
| 6 | M2: Core Numerical Engine | `[Labs 11-12] Battery SoC ODE Simulator — Euler, Improved Euler, RK2, RK3, RK4` | `ode` | `@maazahmed001` |
| 7 | M2: Core Numerical Engine | `[Lab 13] Optimal Eco-Cruising Speed Optimizer — Golden Section Search` | `optimization` | `@maazahmed001` |
| 8 | M2: Core Numerical Engine | `[Labs 4-5] Battery Depletion Root-Finder — Bisection, False Position, Newton & Fixed-Point` | `root-finding` | `@omer9618` |
| 9 | M2: Core Numerical Engine | `[Lab 14] Multi-Cell Battery Pack Balancing Solver — Doolittle & Crout LU` | `linear-algebra` | `@omer9618` |
| 10 | M2: Core Numerical Engine | `[Labs 2-3] Error Propagation, Truncation/Round-Off Analysis & EVT/IVT/MVT Verifier` | `errors-qa` | `@omer9618` |
| 11 | M3: Interactive Streamlit Dashboard | `[UI] Interactive Streamlit Dashboard, Plotly Charts & Report Export` | `frontend-ui` | `@maazahmed001` |
| 12 | M4: Verification, QA & Viva Polish | `[QA] Pytest Automated Verification Suite & Edge-Case Hardening` | `errors-qa` | `@omer9618` |

---

## One-Command Automated Setup
Run [`setup_github_project.ps1`](./setup_github_project.ps1) to create the project, invite `@hamzasworld786` and `@omer9618`, configure all labels & milestones, create all 12 issues, and add them directly to the board:

```powershell
winget install --id GitHub.cli
gh auth login --scopes "repo,project"
.\setup_github_project.ps1
```
