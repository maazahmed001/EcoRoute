# EcoRoute — EV Battery & Range Telemetry

EcoRoute is a full-stack electric vehicle battery range, powertrain energy, and multi-cell pack balancing simulation workspace powered by a from-scratch Python numerical engine, SQLite persistence, FastAPI REST API, and React + Tailwind CSS frontend.

## Architecture

- **Numerical Engine (`ecoroute_core/`)**: From-scratch implementations of polynomial interpolation (Newton Forward/Backward, Divided Differences, Lagrange), finite-difference kinematics, numerical quadrature (Trapezoidal, Simpson's 1/3 & 3/8, Unequal Segments), five Battery SoC ODE solvers (Euler, Improved Euler/Heun, RK2, RK3, RK4), four iterative root-finders (Bisection, False Position, Newton-Raphson, Fixed-Point), Golden Section Search + SymPy EVT eco-speed optimization, Doolittle/Crout LU factorization with partial pivoting, sensor uncertainty propagation, and symbolic EVT/IVT/MVT theorem verification.
- **Physics & Persistence (`physics/`, `database/`, `services/`)**: Longitudinal EV drivetrain power model with 22 built-in global and regional EV presets, 2–8 cell Kirchhoff passive balancing network model, strict irregular CSV parser, and 5-table SQLite schema (`ecoroute.db`).
- **API & Web Studio (`api/`, `web/`)**: FastAPI REST layer serving a Scandinavian Studio Light React + TypeScript + Tailwind CSS + Recharts workspace across 7 interactive pages (`Overview`, `Telemetry`, `Power`, `ODE & Roots`, `Eco-Speed`, `LU Pack`, `Errors`).

## Quick Start

### 1. Install Python dependencies
```bash
pip install -r requirements.txt
```

### 2. Build the React frontend
```bash
cd web
npm install
npm run build
cd ..
```

### 3. Launch EcoRoute
```bash
python -m uvicorn api.server:app --host 127.0.0.1 --port 8000
```
Open `http://127.0.0.1:8000` in your browser.

### Development Mode (Hot Reload)
Run the API on port `8000` and Vite dev server on port `5173`:
```bash
python -m uvicorn api.server:app --reload --port 8000
# in a second terminal:
cd web && npm run dev
```

## Running Tests
```bash
python -m pytest -q
```

## Deploying to AWS Amplify Hosting (Frontend)
This repository includes [amplify.yml](amplify.yml) preconfigured to build `web/` into `web/dist`. Connect `maazahmed001/EcoRoute` in the AWS Amplify Console on branch `main` (or `dev`) and Amplify will build automatically.

Because Amplify Hosting serves static assets, deploy the FastAPI backend (`api/server.py`) separately (for example on AWS Lambda, Render Free Tier, or another HTTPS host) and set the `VITE_API_BASE_URL` environment variable in Amplify to that backend's base URL. CORS already permits `*.amplifyapp.com` origins plus any comma-separated origins in `ALLOWED_ORIGINS`.
