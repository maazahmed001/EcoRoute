<#
.SYNOPSIS
    Automatically creates the EcoRoute GitHub Project, Milestones, Labels, Collaborator Invites,
    and all 12 Issues assigned across @maazahmed001, @hamzasworld786, and @omer9618.

.USAGE
    1. Run:  .\setup_github_project.ps1
       (It will locate gh.exe automatically and prompt gh auth login if you are not logged in yet.)
#>

$ErrorActionPreference = "Stop"

$Owner = "maazahmed001"
$Repo  = "EcoRoute"
$FullRepo = "$Owner/$Repo"

# Ensure GitHub CLI is on PATH even in the same terminal right after winget install
$ghDefaultDir = "C:\Program Files\GitHub CLI"
if ((Test-Path "$ghDefaultDir\gh.exe") -and ($env:Path -notlike "*$ghDefaultDir*")) {
    $env:Path = "$ghDefaultDir;$env:Path"
}

$ghCmd = Get-Command gh -ErrorAction SilentlyContinue
if (-not $ghCmd) {
    Write-Host "GitHub CLI (gh) was not found. Please open a new terminal or install via: winget install --id GitHub.cli" -ForegroundColor Yellow
    exit 1
}

Write-Host "=== 1. Checking GitHub CLI Auth ===" -ForegroundColor Cyan
$authCheck = gh auth status 2>&1
if ($LASTEXITCODE -ne 0) {
    Write-Host "Not logged in yet. Starting interactive GitHub login (repo + project scopes)..." -ForegroundColor Yellow
    gh auth login --web --git-protocol https --scopes "repo,project"
    if ($LASTEXITCODE -ne 0) {
        Write-Host "GitHub login did not complete. Please run: gh auth login --scopes repo,project" -ForegroundColor Red
        exit 1
    }
} else {
    Write-Host "  [OK] Logged in to GitHub CLI. Ensuring project scope is enabled..." -ForegroundColor Green
    if (($authCheck | Out-String) -notmatch "project") {
        gh auth refresh -s project
    }
}

Write-Host "`n=== 2. Inviting Team Collaborators (hamzasworld786 and omer9618) ===" -ForegroundColor Cyan
foreach ($collab in @("hamzasworld786", "omer9618")) {
    try {
        gh api -X PUT "repos/$FullRepo/collaborators/$collab" -f permission=push | Out-Null
        Write-Host "  [OK] Invited / verified collaborator: @$collab" -ForegroundColor Green
    } catch {
        Write-Host "  [WARN] Could not invite @$collab automatically: $($_.Exception.Message)" -ForegroundColor Yellow
    }
}

Write-Host "`n=== 3. Creating Labels ===" -ForegroundColor Cyan
$labels = @(
    @{ name = "setup";          color = "0052CC"; desc = "Project setup, architecture, and docs" },
    @{ name = "interpolation";  color = "1D76DB"; desc = "Labs 6-7: Forward, Backward, Divided Diff and Lagrange" },
    @{ name = "calculus";       color = "5319E7"; desc = "Labs 8-10: Numerical Differentiation and Integration" },
    @{ name = "ode";            color = "0E8A16"; desc = "Labs 11-12: Euler, Improved Euler, RK2, RK3, RK4" },
    @{ name = "optimization";   color = "FBCA04"; desc = "Lab 13: Golden Section Search" },
    @{ name = "root-finding";   color = "D93F0B"; desc = "Labs 4-5: Bisection, False Position, Newton, Fixed-Point" },
    @{ name = "linear-algebra"; color = "B60205"; desc = "Lab 14: Doolittle and Crout LU Decomposition" },
    @{ name = "errors-qa";      color = "C2E0C6"; desc = "Labs 2-3 and Pytest Verification" },
    @{ name = "frontend-ui";    color = "F9D0C4"; desc = "Streamlit Dashboard and Plotly Visualizations" },
    @{ name = "database";       color = "BFDADC"; desc = "SQLite Schema and Persistence" }
)
foreach ($lbl in $labels) {
    gh label create $lbl.name --repo $FullRepo --color $lbl.color --description $lbl.desc --force | Out-Null
}
Write-Host "  [OK] Labels configured." -ForegroundColor Green

Write-Host "`n=== 4. Creating Milestones ===" -ForegroundColor Cyan
$milestones = @(
    @{ title = "M1: Foundation & Data Pipeline"; desc = "Repository architecture, EV physics model, sample CSVs, and SQLite schema." },
    @{ title = "M2: Core Numerical Engine (Labs 2-14)"; desc = "From-scratch implementation of all GSL-321 numerical methods in ecoroute_core/." },
    @{ title = "M3: Interactive Streamlit Dashboard"; desc = "Multi-page web UI, Plotly charts, live method benchmarking, and CSV export." },
    @{ title = "M4: Verification, QA & Viva Polish"; desc = "Pytest verification against SymPy analytical solutions, edge cases, and final demo." }
)
foreach ($ms in $milestones) {
    $null = gh api -X POST "repos/$FullRepo/milestones" -f title="$($ms.title)" -f description="$($ms.desc)" 2>$null
    if ($LASTEXITCODE -eq 0) {
        Write-Host "  [OK] Created milestone: $($ms.title)" -ForegroundColor Green
    } else {
        Write-Host "  [INFO] Milestone already exists: $($ms.title)" -ForegroundColor DarkGray
    }
}

Write-Host "`n=== 5. Creating GitHub Project and Linking to $FullRepo ===" -ForegroundColor Cyan
$projJson = gh project create --owner $Owner --title "EcoRoute - EV Battery & Range Predictor" --format json | ConvertFrom-Json
$projNumber = $projJson.number
$projUrl = $projJson.url
Write-Host "  [OK] Created Project #$projNumber : $projUrl" -ForegroundColor Green

gh project link $projNumber --owner $Owner --repo $FullRepo | Out-Null

$projReadme = @"
# EcoRoute - EV Battery & Range Predictor

**Course:** GSL-321 Numerical Analysis (BSE-7A, Bahria University Karachi Campus)
**Instructors:** Engr. Adnan Ur Rehman / Engr. Hashim Raza

## Team Members
- **Maaz Ahmed** (02-131232-109) - @maazahmed001 - Architecture, ODEs (Labs 11-12), Optimization (Lab 13), UI
- **Hamza Tanveer** (02-131232-122) - @hamzasworld786 - CSV/Physics, SQLite, Interpolation (Labs 6-7), Differentiation (Lab 8), Integration (Labs 9-10)
- **Omer Siddiqui** (02-131232-067) - @omer9618 - Root-Finding (Labs 4-5), LU Decomposition (Lab 14), Errors & EVT/IVT/MVT (Labs 2-3), Pytest QA
"@

gh project edit $projNumber --owner $Owner `
    --description "GSL-321 Numerical Analysis Final Project - EV Battery Drain, Range Predictor & Eco-Speed Optimizer | Team: @maazahmed001, @hamzasworld786, @omer9618" `
    --readme $projReadme | Out-Null

Write-Host "`n=== 6. Creating 12 Team Issues and Adding to Project Board ===" -ForegroundColor Cyan
$issues = @(
    @{
        title = "[Setup] Repository Architecture, Core Package & SRS Baseline"
        owner = "maazahmed001"
        label = "setup"
        milestone = "M1: Foundation & Data Pipeline"
        body = "**Owner:** @maazahmed001 (Maaz Ahmed, 02-131232-109)`n**Collaborators:** @hamzasworld786, @omer9618`n`n### Tasks`n- [ ] Scaffold folder structure (ecoroute_core/, physics/, database/, ui/, data/, tests/)`n- [ ] Add requirements.txt, .gitignore, and README.md`n- [ ] Commit Proposal and SRS documents (EcoRoute_SRS.md)"
    },
    @{
        title = "[Data & DB] CSV Drive-Cycle Parser, EV Physics Power Model & SQLite Schema"
        owner = "hamzasworld786"
        label = "database"
        milestone = "M1: Foundation & Data Pipeline"
        body = "**Owner:** @hamzasworld786 (Hamza Tanveer, 02-131232-122)`n**SRS Refs:** FR-01, FR-03, FR-10`n`n### Tasks`n- [ ] Create 5-table SQLite schema (ev_profiles, driving_trips, trip_telemetry_points, simulation_runs, battery_pack_configs)`n- [ ] Seed 3 built-in EV presets (Tesla Model 3 RWD, BYD Atto 3, Nissan Leaf)`n- [ ] Create 3 irregular sample CSV drive cycles and CSV validation parser`n- [ ] Implement EV longitudinal power physics model (aero drag, rolling resistance, inertia, regen braking, AC load)"
    },
    @{
        title = "[Labs 6-7] Telemetry Interpolation - Forward, Backward, Divided Diff & Lagrange"
        owner = "hamzasworld786"
        label = "interpolation"
        milestone = "M2: Core Numerical Engine (Labs 2-14)"
        body = "**Owner:** @hamzasworld786 (Hamza Tanveer, 02-131232-122)`n**SRS Ref:** FR-02`n`n### Tasks`n- [ ] Implement Newton's Divided Difference (windowed cubic default + global polynomial option)`n- [ ] Implement Lagrange Interpolation for uneven timestamps`n- [ ] Implement Newton's Forward and Backward Interpolation on uniform grids`n- [ ] Return difference tables for UI inspection"
    },
    @{
        title = "[Lab 8] Numerical Differentiation for Acceleration dv/dt"
        owner = "hamzasworld786"
        label = "calculus"
        milestone = "M2: Core Numerical Engine (Labs 2-14)"
        body = "**Owner:** @hamzasworld786 (Hamza Tanveer, 02-131232-122)`n**SRS Ref:** FR-03`n`n### Tasks`n- [ ] Implement corrected Newton's Forward Differentiation (Delta^i y / i)`n- [ ] Implement corrected Newton's Backward Differentiation (Nabla^i y / i)`n- [ ] Compute instantaneous acceleration a(t) = dv/dt across uniform trip grid"
    },
    @{
        title = "[Labs 9-10] Distance & Energy Integration - Trapezoidal, Simpson 1/3, 3/8 & Unequal"
        owner = "hamzasworld786"
        label = "calculus"
        milestone = "M2: Core Numerical Engine (Labs 2-14)"
        body = "**Owner:** @hamzasworld786 (Hamza Tanveer, 02-131232-122)`n**SRS Ref:** FR-04`n`n### Tasks`n- [ ] Implement Trapezoidal Rule, Simpson's 1/3 Rule, and Simpson's 3/8 Rule (with composite fallback for arbitrary n)`n- [ ] Implement Unequal-Segment Trapezoidal Rule directly on raw irregular CSV data`n- [ ] Output total distance (km), total energy (kWh), and method comparison metrics"
    },
    @{
        title = "[Labs 11-12] Battery SoC ODE Simulator - Euler, Improved Euler, RK2, RK3, RK4"
        owner = "maazahmed001"
        label = "ode"
        milestone = "M2: Core Numerical Engine (Labs 2-14)"
        body = "**Owner:** @maazahmed001 (Maaz Ahmed, 02-131232-109)`n**SRS Ref:** FR-05`n`n### Tasks`n- [ ] Implement d(SoC)/dt = -(P_motor + P_AC) / Battery_Capacity ODE solver suite`n- [ ] Implement Euler, Improved Euler (Predictor-Corrector), RK2, RK3, and RK4 using exact step counts`n- [ ] Generate overlaid trajectories and step-size truncation error benchmarks"
    },
    @{
        title = "[Lab 13] Optimal Eco-Cruising Speed Optimizer - Golden Section Search"
        owner = "maazahmed001"
        label = "optimization"
        milestone = "M2: Core Numerical Engine (Labs 2-14)"
        body = "**Owner:** @maazahmed001 (Maaz Ahmed, 02-131232-109)`n**SRS Ref:** FR-07`n`n### Tasks`n- [ ] Implement steady-state Wh/km(v) objective function`n- [ ] Implement Golden Section Search (min and max) recording shrinking bracket history`n- [ ] Cross-verify optimal speed v* with SymPy EVT analysis"
    },
    @{
        title = "[Labs 4-5] Battery Depletion Root-Finder - Bisection, False Position, Newton & Fixed-Point"
        owner = "omer9618"
        label = "root-finding"
        milestone = "M2: Core Numerical Engine (Labs 2-14)"
        body = "**Owner:** @omer9618 (Omer Siddiqui, 02-131232-067)`n**SRS Ref:** FR-06`n`n### Tasks`n- [ ] Verify depletion root existence using IVT sign-change check`n- [ ] Implement Bisection, False Position, Newton-Raphson, and Fixed-Point Iteration for SoC(t) = 0 and 15% reserve`n- [ ] Return per-iteration convergence history, iteration counts, and stagnation/divergence safeguards"
    },
    @{
        title = "[Lab 14] Multi-Cell Battery Pack Balancing Solver - Doolittle & Crout LU"
        owner = "omer9618"
        label = "linear-algebra"
        milestone = "M2: Core Numerical Engine (Labs 2-14)"
        body = "**Owner:** @omer9618 (Omer Siddiqui, 02-131232-067)`n**SRS Ref:** FR-08`n`n### Tasks`n- [ ] Build n-cell battery pack resistor balancing circuit matrix generator (2 <= n <= 8)`n- [ ] Implement Doolittle's Method and Crout's Method for LU Decomposition with zero-pivot singularity checks`n- [ ] Compute forward/backward substitution solution x, det(A), A^-1, and residual ||Ax - b||"
    },
    @{
        title = "[Labs 2-3] Error Propagation, Truncation/Round-Off Analysis & EVT/IVT/MVT Verifier"
        owner = "omer9618"
        label = "errors-qa"
        milestone = "M2: Core Numerical Engine (Labs 2-14)"
        body = "**Owner:** @omer9618 (Omer Siddiqui, 02-131232-067)`n**SRS Ref:** FR-09`n`n### Tasks`n- [ ] Implement absolute, relative, truncation, and round-off error calculators`n- [ ] Implement sensor uncertainty propagation (+/-dv, +/-dV, +/-dE) into range confidence bands`n- [ ] Implement EVT (peak power/speed) and MVT (average vs. instantaneous acceleration) verifiers"
    },
    @{
        title = "[UI] Interactive Streamlit Dashboard, Plotly Charts & Report Export"
        owner = "maazahmed001"
        label = "frontend-ui"
        milestone = "M3: Interactive Streamlit Dashboard"
        body = "**Owner:** @maazahmed001 (Maaz Ahmed, 02-131232-109)`n**Support:** @hamzasworld786, @omer9618`n**SRS Ref:** FR-10`n`n### Tasks`n- [ ] Build multi-page Streamlit dashboard with EV preset sidebar and CSV uploader`n- [ ] Build interactive Plotly/Matplotlib visualizations for all 14 labs`n- [ ] Add SQLite run history viewer and 1-click CSV/summary report export"
    },
    @{
        title = "[QA] Pytest Automated Verification Suite & Edge-Case Hardening"
        owner = "omer9618"
        label = "errors-qa"
        milestone = "M4: Verification, QA & Viva Polish"
        body = "**Owner:** @omer9618 (Omer Siddiqui, 02-131232-067)`n**Support:** @maazahmed001, @hamzasworld786`n**SRS Refs:** NFR-02, NFR-03`n`n### Tasks`n- [ ] Write pytest unit tests verifying every numerical module against SymPy analytical solutions`n- [ ] Test edge cases (bad CSVs, singular matrices, zero derivatives, non-bracketing intervals)`n- [ ] Final integration review and live viva demo preparation"
    }
)

foreach ($iss in $issues) {
    $createArgs = @(
        "issue", "create",
        "--repo", $FullRepo,
        "--title", $iss.title,
        "--body", $iss.body,
        "--label", $iss.label,
        "--milestone", $iss.milestone
    )
    # Try assigning owner; if collaborator has not accepted invite yet, create issue without assignee
    $issueUrl = gh @createArgs --assignee $iss.owner 2>$null
    if ($LASTEXITCODE -ne 0 -or -not $issueUrl) {
        $issueUrl = gh @createArgs
    }
    $issueUrl = ($issueUrl | Out-String).Trim()
    gh project item-add $projNumber --owner $Owner --url $issueUrl | Out-Null
    Write-Host "  [OK] Added to board: $($iss.title) -> @$($iss.owner)" -ForegroundColor Green
}

Write-Host "`nALL DONE! Open your GitHub Project at: $projUrl" -ForegroundColor Cyan
