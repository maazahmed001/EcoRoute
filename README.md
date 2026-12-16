# EcoRoute — Electric Vehicle (EV) Battery & Range Predictor

> An Electric Vehicle (EV) battery drain, range prediction, and eco-speed optimization dashboard powered by from-scratch Python numerical analysis algorithms.

**Course:** Numerical Analysis (`GSL-321`) — Class `BSE-7(A)`  
**Institution:** Department of Software Engineering, Bahria University (Karachi Campus)  
**Instructors:** Engr. Adnan Ur Rehman (Course) & Engr. Hashim Raza (Lab)  
**Project Board:** [GitHub Projects (36 Tickets / 6 Milestones)](https://github.com/users/maazahmed001/projects/1)

---

## Team Members

| Name | Enrollment No. | GitHub | Assigned Modules |
| :--- | :--- | :--- | :--- |
| **Maaz Ahmed** | `02-131232-109` | [@maazahmed001](https://github.com/maazahmed001) | Architecture, Battery SoC ODEs (Labs 11–12), Golden Section Optimization (Lab 13), Streamlit Dashboard & Plotly UI |
| **Hamza Tanveer** | `02-131232-122` | [@hamzasworld786](https://github.com/hamzasworld786) | CSV Telemetry Pipeline, EV Physics Power Model, Interpolation (Labs 6–7), Differentiation (Lab 8), Integration (Labs 9–10), SQLite DB |
| **Omer Siddiqui** | `02-131232-067` | [@omer9618](https://github.com/omer9618) | Root-Finding (Labs 4–5), Multi-Cell LU Decomposition (Lab 14), Error Propagation & EVT/IVT/MVT (Labs 2–3), Pytest QA Suite |

---

## Numerical Analysis Syllabus Coverage (Labs 1–14)

| Lab(s) | Numerical Method | Application in EcoRoute |
| :---: | :--- | :--- |
| **Lab 2** | Error Analysis & Propagation | Sensor uncertainty propagation into range error bars; truncation vs. round-off benchmarking |
| **Lab 3** | EVT, IVT & MVT | Peak power/speed (EVT), battery depletion guarantee (IVT), avg vs. instantaneous acceleration (MVT) |
| **Labs 4–5** | Bisection, False Position, Newton-Raphson & Fixed-Point | Solving $\text{SoC}(t) = 0$ and $15\%$ low-battery reserve thresholds |
| **Labs 6–7** | Newton Forward/Backward, Divided Difference & Lagrange | Resampling irregular CSV speed logs onto a uniform 1-second grid |
| **Lab 8** | Newton Forward & Backward Differentiation | Computing instantaneous acceleration ($dv/dt$) for power spikes and regenerative braking |
| **Labs 9–10** | Trapezoidal, Simpson's 1/3, Simpson's 3/8 & Unequal Segments | Integrating speed for total distance ($\text{km}$) and power for total energy ($\text{kWh}$) |
| **Labs 11–12** | Euler, Improved Euler, RK2, RK3 & RK4 | Solving the battery State-of-Charge ODE $\frac{d(\text{SoC})}{dt} = -\frac{P_{\text{motor}} + P_{\text{AC}}}{E_{\text{capacity}}}$ |
| **Lab 13** | Golden Section Search | Finding optimal constant cruising speed ($v^*$) that minimizes $\text{Wh/km}$ and maximizes range |
| **Lab 14** | LU Decomposition (Doolittle & Crout) | Solving multi-cell battery pack resistor balancing networks ($A\mathbf{x} = \mathbf{b}$), $\det(A)$, and $A^{-1}$ |

---

## Documentation
* **Project Proposal:** [`docs/EcoRoute_Project_Proposal.md`](docs/EcoRoute_Project_Proposal.md) | [`docs/EcoRoute_Project_Proposal.docx`](docs/EcoRoute_Project_Proposal.docx)
* **Software Requirements Specification (SRS):** [`docs/EcoRoute_SRS.md`](docs/EcoRoute_SRS.md) | [`docs/EcoRoute_SRS.docx`](docs/EcoRoute_SRS.docx)
* **GitHub Project Board Plan:** [`docs/GitHub_Project_Board.md`](docs/GitHub_Project_Board.md)

## Tech Stack
* **Frontend:** Streamlit, Plotly, Matplotlib — custom **Volt Paper & Graphite Telemetry** design system (`ui/styles.css`, `ui/design_system.py`)
* **Backend & Numerical Engine:** Python 3.10+, custom `ecoroute_core` package, NumPy, Pandas, SymPy
* **Database & QA:** SQLite (`sqlite3`), Pytest

---

## Quickstart & Testing

```bash
# 1. Install dependencies
pip install -r requirements.txt

# 2. Launch the 7-page interactive Streamlit dashboard
streamlit run app.py

# 3. Run the complete SymPy-benchmarked Pytest QA suite (Labs 2-14 + Design System + Edge Cases)
python -m pytest -v
```
