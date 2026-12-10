<#
.SYNOPSIS
    Rebuilds the EcoRoute GitHub Project (#1) cleanly with 6 Milestones, 13 Labels,
    custom Project fields (Priority, Lab Ref, Module), and 36 exhaustive atomic tickets
    evenly assigned across @maazahmed001 (12), @hamzasworld786 (12), and @omer9618 (12).

.USAGE
    .\setup_github_project.ps1
#>

$ErrorActionPreference = "Stop"

$Owner = "maazahmed001"
$Repo  = "EcoRoute"
$FullRepo = "$Owner/$Repo"

$ghDefaultDir = "C:\Program Files\GitHub CLI"
if ((Test-Path "$ghDefaultDir\gh.exe") -and ($env:Path -notlike "*$ghDefaultDir*")) {
    $env:Path = "$ghDefaultDir;$env:Path"
}

if (-not (Get-Command gh -ErrorAction SilentlyContinue)) {
    Write-Host "GitHub CLI (gh) not found. Install via: winget install --id GitHub.cli" -ForegroundColor Yellow
    exit 1
}

Write-Host "=== 1. Verifying GitHub CLI Auth and Team Collaborators ===" -ForegroundColor Cyan
gh auth status | Out-Null
$collabs = gh api "repos/$FullRepo/collaborators" --jq '.[].login'
Write-Host ("  Active repo collaborators: " + ($collabs -join ", ")) -ForegroundColor Green

Write-Host "`n=== 2. Cleaning Up Old Coarse Issues (#1-#12) and Old Project Items ===" -ForegroundColor Cyan
$projList = gh project list --owner $Owner --format json | ConvertFrom-Json
$proj = $projList.projects | Where-Object { $_.number -eq 1 } | Select-Object -First 1
if (-not $proj) {
    $proj = gh project create --owner $Owner --title "EcoRoute - EV Battery & Range Predictor" --format json | ConvertFrom-Json
}
$projNumber = $proj.number
$projId = $proj.id
$projUrl = $proj.url
Write-Host "  Using Project #$projNumber ($projUrl)" -ForegroundColor Green

# Ensure linked to repo & PUBLIC visibility so all collaborators & instructors can view
$null = gh project link $projNumber --owner $Owner --repo $FullRepo 2>$null
$projReadme = @"
# EcoRoute - EV Battery & Range Predictor (v2.0 Exhaustive Board)

**Course:** GSL-321 Numerical Analysis (BSE-7A, Bahria University Karachi Campus)
**Instructors:** Engr. Adnan Ur Rehman (Course) / Engr. Hashim Raza (Lab)
**SRS Baseline:** docs/EcoRoute_SRS.md (Version 2.0)

## Balanced Team Workload (36 Tickets - 12 Each)
- **Maaz Ahmed** (02-131232-109) - @maazahmed001 - 12 Tickets: Architecture, Docs, Battery SoC ODEs (Labs 11-12), Eco-Speed Optimizer (Lab 13), Streamlit App Shell & Plotly UI, Export & Integration
- **Hamza Tanveer** (02-131232-122) - @hamzasworld786 - 12 Tickets: SQLite DB, EV Presets, CSV Parser, Interpolation (Labs 6-7), Differentiation (Lab 8), EV Physics, Integration (Labs 9-10), Telemetry UI & Calculus QA
- **Muhammad Omer Siddiqui** (02-131232-067) - @omer9618 - 12 Tickets: Pytest Harness, Root-Finding (Labs 4-5), Multi-Cell LU Balancing (Lab 14), Errors & EVT/IVT/MVT (Labs 2-3), Solvers/LU UI & Edge-Case Hardening
"@

gh project edit $projNumber --owner $Owner `
    --title "EcoRoute - EV Battery & Range Predictor" `
    --visibility PUBLIC `
    --description "GSL-321 Numerical Analysis Final Project (36-Ticket SRS v2.0 Board) | Team: @maazahmed001, @hamzasworld786, @omer9618" `
    --readme $projReadme | Out-Null

# Remove existing items from Project #1 so the rebuild is spotless
$existingItems = (gh project item-list $projNumber --owner $Owner --limit 200 --format json | ConvertFrom-Json).items
foreach ($item in $existingItems) {
    gh project item-delete $projNumber --owner $Owner --id $item.id | Out-Null
}
Write-Host ("  Cleared " + $existingItems.Count + " old item(s) from Project #$projNumber.") -ForegroundColor DarkGray

# Close existing open coarse issues (non-M1..M6 v1 issues) with clean supersede note
$openIssues = gh issue list --repo $FullRepo --state open --limit 200 --json number,title | ConvertFrom-Json
foreach ($oi in $openIssues) {
    if ($oi.title -notmatch '^\[M[1-6]\]') {
        gh issue close $oi.number --repo $FullRepo --comment "Superseded by exhaustive SRS v2.0 36-ticket breakdown (12 tickets per team member)." | Out-Null
    }
}

Write-Host "`n=== 3. Configuring Labels ===" -ForegroundColor Cyan
$labels = @(
    @{ name = "setup";          color = "0052CC"; desc = "Project scaffolding, architecture, integration" },
    @{ name = "docs";           color = "0075CA"; desc = "Proposal, SRS v2.0, diagrams, README" },
    @{ name = "data";           color = "5319E7"; desc = "CSV parser, validator, sample drive cycles" },
    @{ name = "database";       color = "BFDADC"; desc = "SQLite schema, presets, persistence" },
    @{ name = "physics";        color = "006B75"; desc = "EV longitudinal power & battery pack physics" },
    @{ name = "interpolation";  color = "1D76DB"; desc = "Labs 6-7: Forward, Backward, Divided Diff & Lagrange" },
    @{ name = "calculus";       color = "7057FF"; desc = "Labs 8-10: Numerical Differentiation & Integration" },
    @{ name = "ode";            color = "0E8A16"; desc = "Labs 11-12: Euler, Improved Euler, RK2, RK3, RK4" },
    @{ name = "optimization";   color = "FBCA04"; desc = "Lab 13: Golden Section Search" },
    @{ name = "root-finding";   color = "D93F0B"; desc = "Labs 4-5: Bisection, False Position, Newton, Fixed-Point" },
    @{ name = "linear-algebra"; color = "B60205"; desc = "Lab 14: Doolittle & Crout LU Decomposition" },
    @{ name = "errors-qa";      color = "C2E0C6"; desc = "Labs 2-3, Pytest QA Suite & Edge-Case Hardening" },
    @{ name = "frontend-ui";    color = "F9D0C4"; desc = "Streamlit Multi-Page Dashboard & Plotly Charts" }
)
foreach ($lbl in $labels) {
    gh label create $lbl.name --repo $FullRepo --color $lbl.color --description $lbl.desc --force | Out-Null
}
Write-Host "  [OK] 13 labels configured." -ForegroundColor Green

Write-Host "`n=== 4. Configuring 6 Milestones ===" -ForegroundColor Cyan
# Close old v1 milestones if present
$oldMilestones = gh api "repos/$FullRepo/milestones?state=open&per_page=100" | ConvertFrom-Json
foreach ($om in $oldMilestones) {
    if ($om.title -notmatch '^M[1-6] - ') {
        $null = gh api -X PATCH "repos/$FullRepo/milestones/$($om.number)" -f state=closed 2>$null
    }
}

$milestones = @(
    @{ title = "M1 - Architecture, Environment & Data Foundation"; desc = "Repo structure, SRS v2.0, SQLite schema, EV presets, CSV parser, and Pytest harness." },
    @{ title = "M2 - Interpolation, Differentiation & Physics (Labs 6-8)"; desc = "Divided Difference, Lagrange, Forward/Backward Interpolation, Differentiation, and EV Power Model." },
    @{ title = "M3 - Integration & Battery ODE Solvers (Labs 9-12)"; desc = "Trapezoidal, Simpson 1/3 & 3/8, Unequal Segments, Euler, Improved Euler, RK2, RK3, RK4." },
    @{ title = "M4 - Root-Finding, Optimization, LU & Errors (Labs 2-5, 13-14)"; desc = "Bisection, False Pos, Newton, Fixed-Point, Golden Section, Doolittle/Crout LU, Error Prop & EVT/IVT/MVT." },
    @{ title = "M5 - Interactive Streamlit UI & Export"; desc = "7-page interactive Streamlit dashboard, Plotly visualizations, Run History & Report Exporter." },
    @{ title = "M6 - Verification, QA Suite & Viva Packaging"; desc = "Full SymPy-benchmarked Pytest suites, edge-case hardening, <2s profiling & viva demo." }
)
foreach ($ms in $milestones) {
    $null = gh api -X POST "repos/$FullRepo/milestones" -f title="$($ms.title)" -f description="$($ms.desc)" 2>$null
}
Write-Host "  [OK] 6 milestones ready." -ForegroundColor Green

Write-Host "`n=== 5. Ensuring Custom Project Fields (Priority, Lab Ref, Module) ===" -ForegroundColor Cyan
$fieldsJson = (gh project field-list $projNumber --owner $Owner --format json | ConvertFrom-Json).fields
$existingFieldNames = $fieldsJson | ForEach-Object { $_.name }

if ($existingFieldNames -notcontains "Priority") {
    gh project field-create $projNumber --owner $Owner --name "Priority" --data-type SINGLE_SELECT --single-select-options "High,Medium,Low" | Out-Null
}
if ($existingFieldNames -notcontains "Lab Ref") {
    gh project field-create $projNumber --owner $Owner --name "Lab Ref" --data-type TEXT | Out-Null
}
if ($existingFieldNames -notcontains "Module") {
    gh project field-create $projNumber --owner $Owner --name "Module" --data-type SINGLE_SELECT --single-select-options "Core,Data-DB,Physics,UI,QA,Docs" | Out-Null
}

# Re-fetch fields to get IDs and option IDs
$fieldsJson = (gh project field-list $projNumber --owner $Owner --format json | ConvertFrom-Json).fields
$priorityField = $fieldsJson | Where-Object { $_.name -eq "Priority" } | Select-Object -First 1
$labRefField   = $fieldsJson | Where-Object { $_.name -eq "Lab Ref" }  | Select-Object -First 1
$moduleField   = $fieldsJson | Where-Object { $_.name -eq "Module" }   | Select-Object -First 1
$statusField   = $fieldsJson | Where-Object { $_.name -eq "Status" }   | Select-Object -First 1
$todoOptId     = ($statusField.options | Where-Object { $_.name -eq "Todo" } | Select-Object -First 1).id

function Get-OptionId($field, [string]$optName) {
    return ($field.options | Where-Object { $_.name -eq $optName } | Select-Object -First 1).id
}

Write-Host "  [OK] Custom project fields ready." -ForegroundColor Green

Write-Host "`n=== 6. Creating 36 Exhaustive Tickets (12 per Member) & Populating Board ===" -ForegroundColor Cyan

$tickets = @(
    # ==================== M1 (6 Tickets) ====================
    @{
        title = "[M1][Setup] Initialize Python Package Structure, Dependencies & Shared Dataclasses"
        owner = "maazahmed001"; label = "setup"; milestone = "M1 - Architecture, Environment & Data Foundation"
        priority = "High"; labRef = "Lab 1"; module = "Core"
        body = "**Owner:** @maazahmed001 (Maaz Ahmed, 02-131232-109)`n**SRS Ref:** Section 6.1, NFR-08, NFR-10`n`n### Description`nScaffold the clean 4-layer repository layout and shared typed result dataclasses used across all numerical solvers.`n`n### Tasks`n- [ ] Create packages: ecoroute_core/, physics/, database/, services/, ui/, data/, tests/`n- [ ] Define shared dataclasses in ecoroute_core/types.py (RootResult, ODEResult, IntegrationResult, InterpolationResult, OptimizationResult, LUResult)`n- [ ] Create pinned requirements.txt (streamlit, numpy, pandas, sympy, plotly, matplotlib, pytest)`n- [ ] Verify clean import smoke test across all modules`n`n### Acceptance Criteria`n- Zero circular imports between ecoroute_core/ and ui/ or database/.`n- pip install -r requirements.txt succeeds cleanly on Python 3.11+."
    },
    @{
        title = "[M1][Docs] Finalize Exhaustive SRS v2.0, Proposal & Architecture Diagrams"
        owner = "maazahmed001"; label = "docs"; milestone = "M1 - Architecture, Environment & Data Foundation"
        priority = "High"; labRef = "Labs 1-14"; module = "Docs"
        body = "**Owner:** @maazahmed001 (Maaz Ahmed, 02-131232-109)`n**Collaborators:** @hamzasworld786, @omer9618`n**SRS Ref:** EcoRoute SRS v2.0`n`n### Description`nMaintain submission-ready Proposal (DOCX/MD), exhaustive IEEE 29148 SRS v2.0 (DOCX/MD), architecture diagrams, and README documentation.`n`n### Tasks`n- [ ] Finalize Bahria-formatted EcoRoute_Project_Proposal.docx`n- [ ] Finalize exhaustive IEEE 29148 EcoRoute_SRS.md & EcoRoute_SRS.docx`n- [ ] Document full Labs 1-14 traceability matrix and 36-ticket board plan`n- [ ] Keep README.md synced with installation and live demo instructions`n`n### Acceptance Criteria`n- All 14 labs, 5 DB tables, 14 FR groups, and 12 NFRs documented and committed."
    },
    @{
        title = "[M1][DB] Design & Implement 5-Table SQLite Schema & Auto-Migration Layer"
        owner = "hamzasworld786"; label = "database"; milestone = "M1 - Architecture, Environment & Data Foundation"
        priority = "High"; labRef = "DB Layer"; module = "Data-DB"
        body = "**Owner:** @hamzasworld786 (Hamza Tanveer, 02-131232-122)`n**SRS Ref:** Section 7, FR-14, NFR-11`n`n### Description`nImplement database/db.py managing SQLite connection lifecycle, PRAGMA foreign_keys=ON, and automatic creation of all 5 normalized tables.`n`n### Tasks`n- [ ] Create tables: ev_profiles, driving_trips, trip_telemetry_points, simulation_runs, battery_pack_configs`n- [ ] Enforce CHECK constraints, UNIQUE profile names, and ON DELETE CASCADE foreign keys`n- [ ] Implement CRUD helper functions using strictly parameterized SQL (?)`n- [ ] Add safe DB initialization for fresh environments`n`n### Acceptance Criteria`n- Fresh startup creates ecoroute.db with all 5 tables and passes schema/FK tests."
    },
    @{
        title = "[M1][DB] Seed Built-In EV Presets (Tesla Model 3, BYD Atto 3, Nissan Leaf) & Profile CRUD"
        owner = "hamzasworld786"; label = "database"; milestone = "M1 - Architecture, Environment & Data Foundation"
        priority = "High"; labRef = "FR-01"; module = "Data-DB"
        body = "**Owner:** @hamzasworld786 (Hamza Tanveer, 02-131232-122)`n**SRS Ref:** Section 3.1, FR-01.1 - FR-01.3`n`n### Description`nSeed realistic EV vehicle specifications into ev_profiles and implement validation + CRUD for custom user profiles.`n`n### Tasks`n- [ ] Seed Tesla Model 3 RWD (60 kWh, 1760 kg, Cd 0.23), BYD Atto 3 (60.5 kWh, 1750 kg, Cd 0.29), Nissan Leaf (40 kWh, 1580 kg, Cd 0.28)`n- [ ] Support create, edit, clone, and delete of non-preset custom profiles`n- [ ] Validate physical bounds (capacity > 0, mass > 200, 0 < eta_drive <= 1, 0 <= eta_regen < 1)`n- [ ] Support temporary runtime overrides (AC kW, payload, headwind, grade) without altering saved presets`n`n### Acceptance Criteria`n- Idempotent seeding (no duplicate presets on restart) and full CRUD tests passing."
    },
    @{
        title = "[M1][Data] Build Irregular CSV Drive-Cycle Parser, Strict Validator & 3 Sample Datasets"
        owner = "hamzasworld786"; label = "data"; milestone = "M1 - Architecture, Environment & Data Foundation"
        priority = "High"; labRef = "FR-02"; module = "Data-DB"
        body = "**Owner:** @hamzasworld786 (Hamza Tanveer, 02-131232-122)`n**SRS Ref:** FR-02.1 - FR-02.3, NFR-06, NFR-11`n`n### Description`nImplement services/csv_loader.py to parse and validate irregular (time_sec, speed_kmh) CSV logs and bundle 3 realistic sample drive cycles.`n`n### Tasks`n- [ ] Create data/urban_stop_and_go.csv (uneven 2-7s gaps)`n- [ ] Create data/highway_cruise.csv (uneven 5-15s gaps)`n- [ ] Create data/mixed_karachi_commute.csv (traffic + Shahrah-e-Faisal cruise)`n- [ ] Validate headers, numeric parsing, >= 4 rows, strictly increasing timestamps, 0 <= speed <= 300 km/h, file size <= 5 MB`n- [ ] Return clear row-level validation error messages on invalid CSVs`n`n### Acceptance Criteria`n- All 3 sample CSVs parse cleanly and invalid files raise descriptive ValueError messages."
    },
    @{
        title = "[M1][QA] Configure Pytest Harness, Fixtures & SymPy Ground-Truth Verification Helpers"
        owner = "omer9618"; label = "errors-qa"; milestone = "M1 - Architecture, Environment & Data Foundation"
        priority = "High"; labRef = "QA Base"; module = "QA"
        body = "**Owner:** @omer9618 (Muhammad Omer Siddiqui, 02-131232-067)`n**SRS Ref:** Section 9, NFR-02, NFR-09`n`n### Description`nSet up tests/conftest.py with reusable fixtures (temp SQLite DB, sample EV profiles, synthetic analytical drive cycles) and SymPy exact-solution helper utilities.`n`n### Tasks`n- [ ] Configure pytest.ini / pyproject.toml for clean discovery`n- [ ] Create temp SQLite fixture and sample CSV fixtures in tests/conftest.py`n- [ ] Build SymPy helper utilities for exact roots, exact derivatives, exact integrals, and exact ODE benchmarks`n- [ ] Document pytest execution command for all team members`n`n### Acceptance Criteria`n- Running pytest from repo root discovers test suite cleanly with zero warnings."
    },

    # ==================== M2 (5 Tickets) ====================
    @{
        title = "[M2][Lab 7] Implement Newton's Divided Difference Interpolation (Windowed Cubic & Global)"
        owner = "hamzasworld786"; label = "interpolation"; milestone = "M2 - Interpolation, Differentiation & Physics (Labs 6-8)"
        priority = "High"; labRef = "Lab 7"; module = "Core"
        body = "**Owner:** @hamzasworld786 (Hamza Tanveer, 02-131232-122)`n**SRS Ref:** FR-03.1, FR-03.3, FR-03.4`n`n### Description`nImplement Newton's Divided Difference formula from scratch in ecoroute_core/interpolation.py for unevenly spaced driving telemetry.`n`n### Tasks`n- [ ] Build recursive/tabular divided difference table builder returning full 2D table for UI display`n- [ ] Implement local 4-point windowed cubic evaluation (default for N > 8 to prevent Runge's phenomenon)`n- [ ] Implement global N-point polynomial evaluation toggle`n- [ ] Implement resample_uniform(t, v, dt=1.0) supporting dt in {0.5, 1.0, 2.0} seconds`n`n### Acceptance Criteria`n- Reproduces Lab 7 manual task (x=301 -> ~2.4786) and exact degree <= 3 polynomials within 1e-10."
    },
    @{
        title = "[M2][Lab 7] Implement Lagrange Interpolation & Runge's Phenomenon Comparison Mode"
        owner = "hamzasworld786"; label = "interpolation"; milestone = "M2 - Interpolation, Differentiation & Physics (Labs 6-8)"
        priority = "High"; labRef = "Lab 7"; module = "Core"
        body = "**Owner:** @hamzasworld786 (Hamza Tanveer, 02-131232-122)`n**SRS Ref:** FR-03.2, FR-03.3`n`n### Description`nImplement nth-order Lagrange Interpolation from scratch and add a comparison helper demonstrating windowed cubic vs global oscillation on long irregular trips.`n`n### Tasks`n- [ ] Implement lagrange_interpolate(x, y, x_q, window=4) returning interpolated value and basis terms`n- [ ] Support global mode (window=None) to compare against windowed cubic mode`n- [ ] Validate distinct x-nodes (guard against zero denominator x_i - x_j == 0)`n- [ ] Cross-check that global Lagrange and global Divided Difference agree within 1e-9`n`n### Acceptance Criteria`n- Matches Lab 7 Task 3 exact output and demonstrates Runge's phenomenon safely."
    },
    @{
        title = "[M2][Lab 6] Implement Newton's Forward & Backward Interpolation + Difference Tables"
        owner = "hamzasworld786"; label = "interpolation"; milestone = "M2 - Interpolation, Differentiation & Physics (Labs 6-8)"
        priority = "High"; labRef = "Lab 6"; module = "Core"
        body = "**Owner:** @hamzasworld786 (Hamza Tanveer, 02-131232-122)`n**SRS Ref:** FR-04.1 - FR-04.3`n`n### Description`nImplement Newton's Forward and Backward Difference Interpolation formulas for querying uniform 1-second grids and short-term boundary extrapolation.`n`n### Tasks`n- [ ] Implement forward_difference_table() and newton_forward(x, y, x_q)`n- [ ] Implement backward_difference_table() and newton_backward(x, y, x_q)`n- [ ] Validate uniform grid spacing h within 1e-6 before executing`n- [ ] Return full difference tables for UI rendering`n`n### Acceptance Criteria`n- Matches Lab 6 Task 1 (tan(0.12) = 0.120528) and Task 2 (x=300 -> 1148.00)."
    },
    @{
        title = "[M2][Lab 8] Implement Corrected Newton Forward & Backward Differentiation for dv/dt"
        owner = "hamzasworld786"; label = "calculus"; milestone = "M2 - Interpolation, Differentiation & Physics (Labs 6-8)"
        priority = "High"; labRef = "Lab 8"; module = "Core"
        body = "**Owner:** @hamzasworld786 (Hamza Tanveer, 02-131232-122)`n**SRS Ref:** FR-05.1 - FR-05.3, Section 2.4`n`n### Description`nImplement corrected Newton Forward and Backward Differentiation in ecoroute_core/differentiation.py to compute instantaneous acceleration a(t) = dv/dt from uniform speed grids.`n`n### Tasks`n- [ ] Implement newton_forward_diff() using exact formula (1/h)*sum((-1)^(i-1) * Delta^i y / i) - fixing manual's **i typo`n- [ ] Implement newton_backward_diff() using exact formula (1/h)*sum(Nabla^i y / i)`n- [ ] Implement differentiate_series(t, v, order=3) switching seamlessly from Forward (leading/interior) to Backward (trailing points)`n- [ ] Flag hard-acceleration events (a > 2.5 m/s^2) and regenerative braking events (a < -0.5 m/s^2)`n`n### Acceptance Criteria`n- Matches exact SymPy derivatives on cubic polynomials within 1e-10."
    },
    @{
        title = "[M2][Physics] Implement EV Longitudinal Power Model (Aero, Rolling, Inertia, Regen & AC)"
        owner = "hamzasworld786"; label = "physics"; milestone = "M2 - Interpolation, Differentiation & Physics (Labs 6-8)"
        priority = "High"; labRef = "FR-06"; module = "Physics"
        body = "**Owner:** @hamzasworld786 (Hamza Tanveer, 02-131232-122)`n**SRS Ref:** Section 3.2, FR-06.1 - FR-06.2`n`n### Description`nImplement physics/ev_model.py computing wheel force, traction electrical power, regenerative braking energy recovery, and auxiliary/AC power draw at every timestamp.`n`n### Tasks`n- [ ] Compute component forces: F_aero = 0.5*rho*Cd*A*(v+v_wind)^2, F_roll = Crr*m*g*cos(theta), F_grade = m*g*sin(theta), F_inertia = m*a`n- [ ] Apply drivetrain efficiency (P_wheel / eta_drive) for traction and regen efficiency (P_wheel * eta_regen) for deceleration`n- [ ] Add constant auxiliary/AC load P_AC`n- [ ] Return full component breakdown, peak traction kW, peak regen kW, and braking recovery percentage`n`n### Acceptance Criteria`n- Unit-consistent SI calculations matching physical EV benchmarks (~130-180 Wh/km at 80-100 km/h)."
    },

    # ==================== M3 (6 Tickets) ====================
    @{
        title = "[M3][Lab 9] Implement Trapezoidal & Simpson's 1/3 Numerical Integration (Distance & Energy)"
        owner = "hamzasworld786"; label = "calculus"; milestone = "M3 - Integration & Battery ODE Solvers (Labs 9-12)"
        priority = "High"; labRef = "Lab 9"; module = "Core"
        body = "**Owner:** @hamzasworld786 (Hamza Tanveer, 02-131232-122)`n**SRS Ref:** FR-07.1, FR-07.3, NFR-03`n`n### Description`nImplement Trapezoidal Rule and Simpson's 1/3 Rule in ecoroute_core/integration.py for integrating uniform speed (distance in km) and power (energy in kWh).`n`n### Tasks`n- [ ] Implement trapezoidal(x, y) for uniform discrete points and callable functions`n- [ ] Implement simpson_one_third(x, y) with even-interval check and 1-segment trapezoidal tail fallback when n is odd`n- [ ] Compute gross traction energy, regenerated energy, net energy (kWh), distance (km), and Wh/km`n- [ ] Return structured IntegrationResult with sub-rule metadata`n`n### Acceptance Criteria`n- Exact (within 1e-10) on quadratic/cubic polynomials for Simpson's 1/3; matches Lab 9 tasks."
    },
    @{
        title = "[M3][Lab 10] Implement Simpson's 3/8 (Composite Fallback) & Unequal-Segment Integration"
        owner = "hamzasworld786"; label = "calculus"; milestone = "M3 - Integration & Battery ODE Solvers (Labs 9-12)"
        priority = "High"; labRef = "Lab 10"; module = "Core"
        body = "**Owner:** @hamzasworld786 (Hamza Tanveer, 02-131232-122)`n**SRS Ref:** FR-07.2, FR-07.3, Section 2.4`n`n### Description`nImplement Simpson's 3/8 Rule (with automatic composite fallback for arbitrary n) and Unequal-Segment Trapezoidal Integration directly on raw uneven CSV logs.`n`n### Tasks`n- [ ] Implement simpson_three_eighth(x, y) supporting n % 3 == 0 cleanly and automatic composite fallback (3/8 + 1/3 or Trapezoidal tail) for n % 3 != 0`n- [ ] Implement trapezoidal_unequal(x, y) summing 0.5*(x_{i+1}-x_i)*(y_i+y_{i+1}) directly on raw irregular logs`n- [ ] Build 4-method comparison table helper comparing Trap, Simpson 1/3, Simpson 3/8, and Unequal Segments`n`n### Acceptance Criteria`n- Matches Lab 10 tasks and handles any interval count n >= 2 without crashing."
    },
    @{
        title = "[M3][Lab 11] Implement Euler's Method Battery SoC ODE Solver & Step-Count Loop Guard"
        owner = "maazahmed001"; label = "ode"; milestone = "M3 - Integration & Battery ODE Solvers (Labs 9-12)"
        priority = "High"; labRef = "Lab 11"; module = "Core"
        body = "**Owner:** @maazahmed001 (Maaz Ahmed, 02-131232-109)`n**SRS Ref:** FR-08.1, Section 2.4, NFR-04`n`n### Description`nImplement Euler's Method in ecoroute_core/ode.py for solving the Battery SoC differential equation d(SoC)/dt = -(P_batt(t) / (E_cap * 3,600,000)) * 100%.`n`n### Tasks`n- [ ] Implement euler(f, t0, y0, t_end, h) using exact integer step count N = round((t_end - t0) / h)`n- [ ] Record full time and state history arrays (t_vals, y_vals) in ODEResult`n- [ ] Support optional clamping/floor tracking when SoC crosses 0% (while preserving raw curve for root-finding)`n- [ ] Support multi-cycle repeating power function wrapper for full-range projection`n`n### Acceptance Criteria`n- Matches Lab 11 Task 1 exact Euler steps with zero floating-point loop overshoot."
    },
    @{
        title = "[M3][Lab 11] Implement Improved Euler (Predictor-Corrector / Heun) Battery SoC Solver"
        owner = "maazahmed001"; label = "ode"; milestone = "M3 - Integration & Battery ODE Solvers (Labs 9-12)"
        priority = "High"; labRef = "Lab 11"; module = "Core"
        body = "**Owner:** @maazahmed001 (Maaz Ahmed, 02-131232-109)`n**SRS Ref:** FR-08.1, NFR-04`n`n### Description`nImplement Improved Euler (Predictor-Corrector / Heun's Method) in ecoroute_core/ode.py achieving O(h^2) global accuracy.`n`n### Tasks`n- [ ] Implement predictor step p_y = y_n + h * f(t_n, y_n)`n- [ ] Implement corrector step y_{n+1} = y_n + (h/2) * (f(t_n, y_n) + f(t_{n+1}, p_y))`n- [ ] Return full ODEResult history including predictor-corrector step diagnostics`n`n### Acceptance Criteria`n- Demonstrates O(h^2) error reduction under step halving and matches Lab 11 Task 2."
    },
    @{
        title = "[M3][Lab 12] Implement Runge-Kutta ODE Solvers (RK2, RK3 & RK4) for Battery SoC"
        owner = "maazahmed001"; label = "ode"; milestone = "M3 - Integration & Battery ODE Solvers (Labs 9-12)"
        priority = "High"; labRef = "Lab 12"; module = "Core"
        body = "**Owner:** @maazahmed001 (Maaz Ahmed, 02-131232-109)`n**SRS Ref:** FR-08.2, NFR-04`n`n### Description`nImplement 2nd-order, 3rd-order, and 4th-order Runge-Kutta methods (RK2, RK3, RK4) from scratch in ecoroute_core/ode.py.`n`n### Tasks`n- [ ] Implement rk2(f, t0, y0, t_end, h) with k1, k2`n- [ ] Implement rk3(f, t0, y0, t_end, h) with k1, k2, k3 weighted (1, 4, 1)/6`n- [ ] Implement rk4(f, t0, y0, t_end, h) with k1, k2, k3, k4 weighted (1, 2, 2, 1)/6`n- [ ] Verify exact integer step counts and smooth power interpolation at midpoint t + h/2`n`n### Acceptance Criteria`n- Matches Lab 12 Tasks 1a/1b/1c and achieves O(h^4) convergence for RK4."
    },
    @{
        title = "[M3][Labs 11-12] Build ODE Solver Benchmarker & Step-Size Truncation Error Analyzer"
        owner = "maazahmed001"; label = "ode"; milestone = "M3 - Integration & Battery ODE Solvers (Labs 9-12)"
        priority = "Medium"; labRef = "Labs 11-12"; module = "Core"
        body = "**Owner:** @maazahmed001 (Maaz Ahmed, 02-131232-109)`n**SRS Ref:** FR-08.3, NFR-04`n`n### Description`nBuild a benchmarking utility comparing Euler, Improved Euler, RK2, RK3, and RK4 across selectable step sizes h in {1, 2, 5, 10, 20} seconds.`n`n### Tasks`n- [ ] Run all 5 solvers on identical EV SoC ODE & compute global error vs fine-step RK4 reference`n- [ ] Measure execution time (ms) and function evaluations per solver`n- [ ] Return structured comparison dataframe ready for Plotly charts and CSV export`n`n### Acceptance Criteria`n- Clearly demonstrates Euler drift vs RK4 accuracy as step size h increases."
    },

    # ==================== M4 (10 Tickets) ====================
    @{
        title = "[M4][Lab 4] Implement Bisection & False Position (Regula Falsi) Root-Finders for SoC(t)=0"
        owner = "omer9618"; label = "root-finding"; milestone = "M4 - Root-Finding, Optimization, LU & Errors (Labs 2-5, 13-14)"
        priority = "High"; labRef = "Lab 4"; module = "Core"
        body = "**Owner:** @omer9618 (Muhammad Omer Siddiqui, 02-131232-067)`n**SRS Ref:** FR-09.1, FR-09.3, NFR-02`n`n### Description`nImplement Bisection and False Position (Regula Falsi) bracketing root-finders from scratch in ecoroute_core/roots.py.`n`n### Tasks`n- [ ] Validate IVT bracketing precondition f(a) * f(b) < 0 cleanly`n- [ ] Implement bisection(f, a, b, tol=1e-6, max_iter=100) recording full iteration history`n- [ ] Implement false_position(f, a, b, tol=1e-6, max_iter=100) with stagnation detection warning`n- [ ] Return typed RootResult (root, converged, iterations, residual, history, warning)`n`n### Acceptance Criteria`n- Matches Lab 4 tasks within 1e-6 and gracefully reports unbracketed intervals."
    },
    @{
        title = "[M4][Lab 5] Implement Newton-Raphson & Fixed-Point Iteration Root-Finders with Safeguards"
        owner = "omer9618"; label = "root-finding"; milestone = "M4 - Root-Finding, Optimization, LU & Errors (Labs 2-5, 13-14)"
        priority = "High"; labRef = "Lab 5"; module = "Core"
        body = "**Owner:** @omer9618 (Muhammad Omer Siddiqui, 02-131232-067)`n**SRS Ref:** FR-09.2, FR-09.3, NFR-02, NFR-06`n`n### Description`nImplement Newton-Raphson and Fixed-Point Iteration open root-finding methods with numerical stability safeguards.`n`n### Tasks`n- [ ] Implement newton_raphson(f, df, x0, tol=1e-6, max_iter=100) with zero-derivative guard (|df| < 1e-15)`n- [ ] Support optional central-difference numerical derivative fallback when df is not provided symbolically`n- [ ] Implement fixed_point(g, x0, tol=1e-6, max_iter=100) with |g'(x0)| < 1 contraction check and overflow/divergence guard`n- [ ] Record per-iteration tables (k, x_k, f(x_k), |dx|)`n`n### Acceptance Criteria`n- Matches Lab 5 Tasks 1 & 2 within 1e-6 and never crashes on zero slope or diverging g(x)."
    },
    @{
        title = "[M4][Labs 4-5] Build Root-Finder Convergence Benchmarker & 15% Reserve Threshold Solver"
        owner = "omer9618"; label = "root-finding"; milestone = "M4 - Root-Finding, Optimization, LU & Errors (Labs 2-5, 13-14)"
        priority = "Medium"; labRef = "Labs 4-5"; module = "Core"
        body = "**Owner:** @omer9618 (Muhammad Omer Siddiqui, 02-131232-067)`n**SRS Ref:** FR-09.3, FR-09.4`n`n### Description`nConnect all 4 root-finders to the continuous interpolated SoC(t) curve to predict exact 0% empty time, 15% charging-reserve time, and compare convergence speed.`n`n### Tasks`n- [ ] Construct continuous callable SoC(t) - target_soc from ODE output (with automatic repeating-cycle projection if single trip does not deplete battery)`n- [ ] Run Bisection, False Position, Newton-Raphson, and Fixed-Point side-by-side`n- [ ] Output convergence summary (root time, predicted range km, iteration count, final |f(root)|, log-error traces)`n`n### Acceptance Criteria`n- All 4 converging methods agree on depletion timestamp within tolerance."
    },
    @{
        title = "[M4][Lab 13] Implement Steady-State Wh/km Objective & Golden Section Search (Min/Max)"
        owner = "maazahmed001"; label = "optimization"; milestone = "M4 - Root-Finding, Optimization, LU & Errors (Labs 2-5, 13-14)"
        priority = "High"; labRef = "Lab 13"; module = "Core"
        body = "**Owner:** @maazahmed001 (Maaz Ahmed, 02-131232-109)`n**SRS Ref:** FR-10.1, FR-10.2, NFR-02`n`n### Description`nImplement Golden Section Search (minimization and maximization) in ecoroute_core/optimization.py to find the optimal constant EV cruising speed v*.`n`n### Tasks`n- [ ] Implement steady-state E_Wh_per_km(v) and Range_km(v) objective functions in physics/ev_model.py`n- [ ] Implement golden_section_min(f, a, b, tol=1e-5) and golden_section_max(f, a, b, tol=1e-5) using phi = (1 + sqrt(5))/2`n- [ ] Record full bracket-shrinking iteration history (k, a, b, x1, x2, f(x1), f(x2), width)`n- [ ] Cross-verify v* symbolically using SymPy EVT derivative f'(v) = 0`n`n### Acceptance Criteria`n- Matches Lab 13 tasks and SymPy analytical optimum of E_Wh_per_km(v) within 1e-5."
    },
    @{
        title = "[M4][Lab 13] Add Optimal Eco-Speed Sensitivity Sweep (AC Load, Mass & Headwind vs Range)"
        owner = "maazahmed001"; label = "optimization"; milestone = "M4 - Root-Finding, Optimization, LU & Errors (Labs 2-5, 13-14)"
        priority = "Medium"; labRef = "Lab 13"; module = "Physics"
        body = "**Owner:** @maazahmed001 (Maaz Ahmed, 02-131232-109)`n**SRS Ref:** FR-10.3`n`n### Description`nBuild a parameter sensitivity analyzer showing how optimal cruising speed v* and maximum range shift under varying AC power, payload weight, and headwind.`n`n### Tasks`n- [ ] Sweep AC power (0.0 to 4.0 kW) and compute optimal speed v* and max range via Golden Section Search`n- [ ] Sweep headwind (0 to 40 km/h) and passenger mass (+0 to +400 kg)`n- [ ] Return structured tables explaining physically why higher AC load pushes optimal cruising speed upward`n`n### Acceptance Criteria`n- Produces smooth monotonic shift curves validated against physical EV behavior."
    },
    @{
        title = "[M4][Lab 14] Build n-Cell EV Battery Pack Balancing Resistor Network Matrix Generator"
        owner = "omer9618"; label = "linear-algebra"; milestone = "M4 - Root-Finding, Optimization, LU & Errors (Labs 2-5, 13-14)"
        priority = "High"; labRef = "Lab 14"; module = "Physics"
        body = "**Owner:** @omer9618 (Muhammad Omer Siddiqui, 02-131232-067)`n**SRS Ref:** Section 3.3, FR-11.1`n`n### Description`nImplement physics/battery_pack.py to assemble the Kirchhoff nodal conductance system G * V_node = I_src for an n-cell EV battery pack balancing circuit.`n`n### Tasks`n- [ ] Support configurable n cells (2 <= n <= 8) with individual cell voltages V_i, internal resistances R_i, and inter-cell balancing resistors R_b`n- [ ] Assemble symmetric tridiagonal conductance matrix G and source vector I_src`n- [ ] Compute inter-cell balancing currents I_b = (V_node[i] - V_node[i+1]) / R_b and balancing power dissipation`n- [ ] Support custom raw n x n matrix input mode for arbitrary linear systems`n`n### Acceptance Criteria`n- Matrix G is strictly diagonally dominant (guaranteed invertible) for all positive resistances."
    },
    @{
        title = "[M4][Lab 14] Implement Doolittle's & Crout's LU Decomposition with Zero-Pivot Checks"
        owner = "omer9618"; label = "linear-algebra"; milestone = "M4 - Root-Finding, Optimization, LU & Errors (Labs 2-5, 13-14)"
        priority = "High"; labRef = "Lab 14"; module = "Core"
        body = "**Owner:** @omer9618 (Muhammad Omer Siddiqui, 02-131232-067)`n**SRS Ref:** FR-11.2, Section 2.4, NFR-05`n`n### Description`nImplement Doolittle's Method (L_ii = 1) and Crout's Method (U_ii = 1) from scratch in ecoroute_core/linalg_lu.py.`n`n### Tasks`n- [ ] Implement doolittle_lu(A) returning (L, U)`n- [ ] Implement crout_lu(A) returning (L, U)`n- [ ] Detect zero or near-zero pivots (< 1e-12) and raise clear SingularityError diagnostics`n- [ ] Verify reconstruction error ||L @ U - A||_inf < 1e-10`n`n### Acceptance Criteria`n- Matches Lab 14 tasks and verifies L @ U == A for both Doolittle and Crout."
    },
    @{
        title = "[M4][Lab 14] Implement Forward/Backward Substitution, Determinant, Matrix Inverse & Residual"
        owner = "omer9618"; label = "linear-algebra"; milestone = "M4 - Root-Finding, Optimization, LU & Errors (Labs 2-5, 13-14)"
        priority = "High"; labRef = "Lab 14"; module = "Core"
        body = "**Owner:** @omer9618 (Muhammad Omer Siddiqui, 02-131232-067)`n**SRS Ref:** FR-11.3, FR-11.4, NFR-05`n`n### Description`nImplement linear system solver, determinant computation, matrix inversion via LU columns, and infinity-norm residual verification in ecoroute_core/linalg_lu.py.`n`n### Tasks`n- [ ] Implement solve_lu(L, U, b) using general forward substitution (Ly = b, dividing by L_ii) and backward substitution (Ux = y, dividing by U_ii) so it works for BOTH Doolittle and Crout`n- [ ] Implement determinant_lu(L, U) = prod(diag(L)) * prod(diag(U))`n- [ ] Implement inverse_lu(L, U) solving LU * x_j = e_j for each identity column`n- [ ] Return LUResult with L, U, x, det, inverse, and residual ||Ax - b||_inf`n`n### Acceptance Criteria`n- ||Ax - b||_inf < 1e-10 and ||A * A^-1 - I||_inf < 1e-10 on Lab 14 & battery pack systems."
    },
    @{
        title = "[M4][Lab 2] Implement Error Metrics (Abs/Rel/Round-Off/Trunc) & Sensor Uncertainty Propagation"
        owner = "omer9618"; label = "errors-qa"; milestone = "M4 - Root-Finding, Optimization, LU & Errors (Labs 2-5, 13-14)"
        priority = "High"; labRef = "Lab 2"; module = "Core"
        body = "**Owner:** @omer9618 (Muhammad Omer Siddiqui, 02-131232-067)`n**SRS Ref:** FR-12.1, FR-12.2`n`n### Description`nImplement Lab 2 error analysis suite in ecoroute_core/errors.py and propagate EV sensor measurement tolerances into range confidence intervals.`n`n### Tasks`n- [ ] Implement absolute_error() and relative_error_pct()`n- [ ] Implement propagate_add_sub() and propagate_mul_div() + EV range uncertainty propagator (+/-dv speed, +/-dV voltage, +/-dE capacity)`n- [ ] Implement integer-arithmetic custom_sqrt vs math.sqrt rounding error comparator`n- [ ] Implement Taylor series truncation error analyzer (arctan/pi & exp series)`n`n### Acceptance Criteria`n- Reproduces Lab 2 tasks accurately and outputs Range +/- Delta_Range bounds for any trip."
    },
    @{
        title = "[M4][Lab 3] Implement EVT (Peak Power/Speed), IVT (Depletion) & MVT (Acceleration) Verifiers"
        owner = "omer9618"; label = "errors-qa"; milestone = "M4 - Root-Finding, Optimization, LU & Errors (Labs 2-5, 13-14)"
        priority = "High"; labRef = "Lab 3"; module = "Core"
        body = "**Owner:** @omer9618 (Muhammad Omer Siddiqui, 02-131232-067)`n**SRS Ref:** FR-12.3, FR-09, FR-10`n`n### Description`nImplement Extreme Value Theorem (EVT), Intermediate Value Theorem (IVT), and Mean Value Theorem (MVT) verifiers in ecoroute_core/calculus.py.`n`n### Tasks`n- [ ] Implement extreme_value_theorem(expr, a, b) via SymPy f'(x)=0 + endpoints and discrete trip peak power/speed extrema`n- [ ] Implement intermediate_value_theorem(f, a, b) verifying sign-change root existence for SoC(t)=0`n- [ ] Implement mean_value_theorem(expr, a, b) finding c where f'(c) = secant slope, plus discrete trip timestamp where instantaneous acceleration matches average trip acceleration`n`n### Acceptance Criteria`n- Reproduces all Lab 3 tasks (Tasks 1-4) and generates structured data for annotated plots."
    },

    # ==================== M5 (5 Tickets) ====================
    @{
        title = "[M5][UI] Build Streamlit App Shell, Navigation Sidebar, EV Selector & KPI Banner"
        owner = "maazahmed001"; label = "frontend-ui"; milestone = "M5 - Interactive Streamlit UI & Export"
        priority = "High"; labRef = "UI Shell"; module = "UI"
        body = "**Owner:** @maazahmed001 (Maaz Ahmed, 02-131232-109)`n**SRS Ref:** FR-13.1, FR-13.2, NFR-07`n`n### Description`nBuild app.py, ui/sidebar.py, and ui/page_overview.py delivering the unified multi-page navigation shell, EV profile controls, CSV uploader, and top KPI banner.`n`n### Tasks`n- [ ] Build sidebar with EV preset selector, custom profile creator, runtime modifiers (AC, mass, wind, slope), CSV uploader/sample selector, SoC0, step size h, and tolerance`n- [ ] Build KPI summary cards: Total Distance (km), Energy Used (kWh), Final SoC (%), Predicted Range +/- Error (km), Optimal Eco-Speed (km/h)`n- [ ] Wire 7 clean navigation tabs/pages with session-state caching for fast interactivity`n`n### Acceptance Criteria`n- Clean responsive layout running smoothly at localhost:8501 with zero Streamlit key errors."
    },
    @{
        title = "[M5][UI] Build Interpolation, Acceleration & Integration Interactive Dashboard Pages"
        owner = "hamzasworld786"; label = "frontend-ui"; milestone = "M5 - Interactive Streamlit UI & Export"
        priority = "High"; labRef = "Labs 6-10"; module = "UI"
        body = "**Owner:** @hamzasworld786 (Hamza Tanveer, 02-131232-122)`n**SRS Ref:** FR-13.2 (Pages 2 & 3)`n`n### Description`nBuild ui/page_interp_diff.py (Labs 6-8) and ui/page_integration.py (Labs 9-10) with interactive Plotly visualizations and difference/comparison tables.`n`n### Tasks`n- [ ] Plot raw irregular CSV points vs uniform 1s interpolated curve with windowed vs global Runge toggle`n- [ ] Display interactive Divided/Forward/Backward Difference Tables and arbitrary timestamp query box`n- [ ] Plot acceleration dv/dt highlighting hard-acceleration and regen zones + stacked EV power breakdown chart`n- [ ] Display 4-method Integration comparison table (Trapezoidal, Simpson 1/3, Simpson 3/8, Unequal) with shaded area plot`n`n### Acceptance Criteria`n- All charts zoom/hover smoothly and display active mathematical formulas clearly."
    },
    @{
        title = "[M5][UI] Build SoC ODE Simulator & Golden Section Eco-Speed Interactive Plotly Views"
        owner = "maazahmed001"; label = "frontend-ui"; milestone = "M5 - Interactive Streamlit UI & Export"
        priority = "High"; labRef = "Labs 11-13"; module = "UI"
        body = "**Owner:** @maazahmed001 (Maaz Ahmed, 02-131232-109)`n**SRS Ref:** FR-13.2 (Pages 4 & 5)`n`n### Description`nBuild ODE comparison views in ui/page_ode_roots.py (Labs 11-12) and the full Eco-Speed Optimizer view in ui/page_optimizer.py (Lab 13).`n`n### Tasks`n- [ ] Plot overlaid SoC(t) curves for Euler, Improved Euler, RK2, RK3, RK4 with live step-size slider h`n- [ ] Display global truncation error vs fine-step RK4 bar chart and table`n- [ ] Plot Wh/km vs Speed and Max Range vs Speed curves marking Golden Section optimal v* and EVT cross-check`n- [ ] Display Golden Section bracket-shrinking iteration table and AC/headwind sensitivity chart`n`n### Acceptance Criteria`n- Live parameter changes update ODE and Golden Section charts in under 1 second."
    },
    @{
        title = "[M5][UI] Build Root-Finding Convergence, Multi-Cell LU Pack & Error Analysis Dashboard Pages"
        owner = "omer9618"; label = "frontend-ui"; milestone = "M5 - Interactive Streamlit UI & Export"
        priority = "High"; labRef = "Labs 2-5, 14"; module = "UI"
        body = "**Owner:** @omer9618 (Muhammad Omer Siddiqui, 02-131232-067)`n**SRS Ref:** FR-13.2 (Pages 4, 6 & 7)`n`n### Description`nBuild root-finding comparison panel (Labs 4-5), Multi-Cell LU Pack Solver view (ui/page_lu_pack.py, Lab 14), and Error/Calculus Lab view (ui/page_errors_history.py, Labs 2-3).`n`n### Tasks`n- [ ] Display IVT check badge, depletion times (0% and 15%), per-iteration root tables, and log-scale convergence plot`n- [ ] Build n-cell (2-8) battery pack editor + manual matrix input; display L, U, det(G), G^-1, cell voltages, balancing currents chart, and residual`n- [ ] Build sensor uncertainty slider panel displaying Range +/- Delta_Range confidence band`n- [ ] Display annotated EVT (peak power), MVT (average vs instantaneous accel), and round-off/truncation plots`n`n### Acceptance Criteria`n- All edge cases (singular matrix, zero slope, non-bracketing) render clear UI alert banners."
    },
    @{
        title = "[M5][UI] Build Simulation Run History Viewer & CSV/Markdown Summary Report Exporter"
        owner = "maazahmed001"; label = "frontend-ui"; milestone = "M5 - Interactive Streamlit UI & Export"
        priority = "Medium"; labRef = "FR-14"; module = "UI"
        body = "**Owner:** @maazahmed001 (Maaz Ahmed, 02-131232-109)`n**SRS Ref:** FR-14.1 - FR-14.3`n`n### Description`nAdd persistent simulation run saving, side-by-side historical run comparison, and 1-click download of processed telemetry CSV and Markdown benchmark reports.`n`n### Tasks`n- [ ] Add Save Simulation Run button persisting full metrics into SQLite simulation_runs`n- [ ] Build filterable Run History table comparing past trips, EV profiles, and solver choices`n- [ ] Generate downloadable 1-second processed telemetry CSV (time, speed, accel, power, SoC)`n- [ ] Generate downloadable Markdown summary report with all numerical outputs`n`n### Acceptance Criteria`n- Saved runs reload across browser refreshes and downloads produce clean valid files."
    },

    # ==================== M6 (4 Tickets) ====================
    @{
        title = "[M6][QA] Write Pytest Verification Suite for Labs 6-10, EV Physics & SQLite Persistence"
        owner = "hamzasworld786"; label = "errors-qa"; milestone = "M6 - Verification, QA Suite & Viva Packaging"
        priority = "High"; labRef = "Labs 6-10"; module = "QA"
        body = "**Owner:** @hamzasworld786 (Hamza Tanveer, 02-131232-122)`n**SRS Ref:** Section 9, NFR-03, NFR-09`n`n### Description`nWrite automated pytest verification suites for Interpolation (Labs 6-7), Differentiation (Lab 8), Integration (Labs 9-10), EV Physics, CSV loader, and SQLite CRUD.`n`n### Tasks`n- [ ] Create tests/test_interp_diff.py verifying manual Lab 6-8 tasks and exact polynomial derivatives/interpolants`n- [ ] Create tests/test_integration.py verifying Trap, Simpson 1/3, Simpson 3/8 (arbitrary n fallback), and Unequal Segments vs SymPy`n- [ ] Create tests/test_physics_db_pipeline.py covering EV presets, power physics, CSV validation, and SQLite CRUD/cascades`n`n### Acceptance Criteria`n- 100% passing pytest suite with analytical accuracy tolerances enforced."
    },
    @{
        title = "[M6][QA] Write Pytest Verification Suite for Labs 2-5 & 11-14 Solvers vs SymPy Benchmarks"
        owner = "omer9618"; label = "errors-qa"; milestone = "M6 - Verification, QA Suite & Viva Packaging"
        priority = "High"; labRef = "Labs 2-5, 11-14"; module = "QA"
        body = "**Owner:** @omer9618 (Muhammad Omer Siddiqui, 02-131232-067)`n**SRS Ref:** Section 9, NFR-02, NFR-04, NFR-05`n`n### Description`nWrite automated pytest verification suites benchmarking Error Analysis (Lab 2), Calculus Theorems (Lab 3), Root-Finders (Labs 4-5), ODEs (Labs 11-12), Golden Section (Lab 13), and LU Decomposition (Lab 14) against SymPy.`n`n### Tasks`n- [ ] Create tests/test_errors_calculus.py verifying Lab 2 & Lab 3 exact outputs`n- [ ] Create tests/test_roots.py verifying all 4 root-finders within 1e-6`n- [ ] Create tests/test_ode_opt.py verifying ODE convergence orders (Euler -> RK4) and Golden Section vs SymPy optimum`n- [ ] Create tests/test_lu_pack.py verifying Doolittle & Crout LU, det, inverse, and residual < 1e-10`n`n### Acceptance Criteria`n- All numerical verification suites pass deterministically with zero skips."
    },
    @{
        title = "[M6][QA] Edge-Case Hardening (Bad CSVs, Singular Matrices, Zero Derivatives, Divergence)"
        owner = "omer9618"; label = "errors-qa"; milestone = "M6 - Verification, QA Suite & Viva Packaging"
        priority = "High"; labRef = "NFR-06"; module = "QA"
        body = "**Owner:** @omer9618 (Muhammad Omer Siddiqui, 02-131232-067)`n**SRS Ref:** NFR-06, NFR-11`n`n### Description`nAudit and harden every solver and input parser against adversarial, degenerate, and boundary inputs.`n`n### Tasks`n- [ ] Test malformed CSVs (missing headers, NaNs, duplicate/descending timestamps, negative speeds, <4 rows)`n- [ ] Test singular matrices & zero-pivot matrices in Doolittle and Crout LU`n- [ ] Test non-bracketing root intervals, zero derivatives in Newton-Raphson, diverging Fixed-Point maps, and False Position stagnation`n- [ ] Test constant-speed trips (a=0) and very short trips where SoC does not reach 0%`n`n### Acceptance Criteria`n- Every failure condition returns a graceful, well-typed diagnostic error with zero crashes."
    },
    @{
        title = "[M6][Integration] End-to-End Pipeline Orchestrator, Performance Profiling (<2s) & Viva Demo"
        owner = "maazahmed001"; label = "setup"; milestone = "M6 - Verification, QA Suite & Viva Packaging"
        priority = "High"; labRef = "Labs 1-14"; module = "Core"
        body = "**Owner:** @maazahmed001 (Maaz Ahmed, 02-131232-109)`n**Collaborators:** @hamzasworld786, @omer9618`n**SRS Ref:** NFR-01, NFR-10, NFR-12`n`n### Description`nImplement services/pipeline.py orchestrating all 14 labs seamlessly, verify end-to-end latency < 2.0s on a 600s trip, and prepare final viva demo walkthrough.`n`n### Tasks`n- [ ] Implement unified run_full_simulation() orchestrator connecting CSV -> Interp -> Diff -> Physics -> Integration -> ODE -> Roots -> Optimizer -> Errors -> SQLite`n- [ ] Profile 600-second drive cycle execution and confirm total runtime < 2.0 seconds`n- [ ] Run clean-environment smoke test (fresh venv + pip install + pytest + streamlit run app.py)`n- [ ] Prepare final viva presentation checklist mapping live screens to Labs 1-14`n`n### Acceptance Criteria`n- Full pytest suite passes, 600s pipeline runs in < 2.0s, and live demo covers all 14 labs seamlessly."
    }
)

$countByOwner = @{ maazahmed001 = 0; hamzasworld786 = 0; omer9618 = 0 }
$idx = 0

foreach ($tk in $tickets) {
    $idx++
    $issueUrl = gh issue create `
        --repo $FullRepo `
        --title $tk.title `
        --body $tk.body `
        --label $tk.label `
        --milestone $tk.milestone `
        --assignee $tk.owner

    $issueUrl = ($issueUrl | Out-String).Trim()
    $addedJson = gh project item-add $projNumber --owner $Owner --url $issueUrl --format json | ConvertFrom-Json
    $itemId = $addedJson.id

    # Set Status = Todo, Priority, Lab Ref, Module on Project #1
    if ($todoOptId) {
        gh project item-edit --project-id $projId --id $itemId --field-id $statusField.id --single-select-option-id $todoOptId | Out-Null
    }
    $prioOptId = Get-OptionId $priorityField $tk.priority
    if ($prioOptId) {
        gh project item-edit --project-id $projId --id $itemId --field-id $priorityField.id --single-select-option-id $prioOptId | Out-Null
    }
    if ($labRefField) {
        gh project item-edit --project-id $projId --id $itemId --field-id $labRefField.id --text $tk.labRef | Out-Null
    }
    $modOptId = Get-OptionId $moduleField $tk.module
    if ($modOptId) {
        gh project item-edit --project-id $projId --id $itemId --field-id $moduleField.id --single-select-option-id $modOptId | Out-Null
    }

    $countByOwner[$tk.owner]++
    Write-Host ("  [{0:D2}/36] @{1,-14} | {2}" -f $idx, $tk.owner, $tk.title) -ForegroundColor Green
}

Write-Host "`n=== SUMMARY ===" -ForegroundColor Cyan
Write-Host ("  Project URL      : " + $projUrl) -ForegroundColor White
Write-Host ("  @maazahmed001    : " + $countByOwner["maazahmed001"] + " tickets") -ForegroundColor Green
Write-Host ("  @hamzasworld786  : " + $countByOwner["hamzasworld786"] + " tickets") -ForegroundColor Green
Write-Host ("  @omer9618        : " + $countByOwner["omer9618"] + " tickets") -ForegroundColor Green
Write-Host ("  Total on board   : " + $idx + " tickets") -ForegroundColor Cyan
