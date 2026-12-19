export interface EVProfile {
  profile_id: number;
  name: string;
  battery_capacity_kwh: number;
  mass_kg: number;
  drag_coeff: number;
  frontal_area_m2: number;
  rolling_resistance: number;
  drive_efficiency: number;
  regen_efficiency: number;
  ac_power_kw: number;
  is_preset: boolean;
  segment: string;
}

export interface DatasetItem {
  id: string;
  label: string;
  short_label: string;
  description: string;
  filename: string;
  is_custom: boolean;
  raw_point_count: number;
  duration_sec: number;
  min_gap_sec: number;
  max_gap_sec: number;
  mean_gap_sec: number;
  is_uniform: boolean;
}

export interface SimulationParams {
  profile_id: number | null;
  dataset_id: string;
  initial_soc_pct: number;
  ac_power_kw: number;
  payload_kg: number;
  headwind_kmh: number;
  road_grade_pct: number;
  dt_resample: number;
  interp_method: 'divided_diff' | 'lagrange';
  interp_window: number | null;
  diff_order: number;
  integration_method: 'trapezoidal' | 'simpson_1_3' | 'simpson_3_8' | 'trapezoidal_unequal';
  ode_method: 'euler' | 'improved_euler' | 'rk2' | 'rk3' | 'rk4';
  ode_step_h: number;
  soc_voltage_sag_coeff: number;
  root_tol: number;
  opt_v_min_kmh: number;
  opt_v_max_kmh: number;
  dv_kmh: number;
  dV_volt: number;
  dE_kwh: number;
  pack_voltage_v: number;
  include_runge: boolean;
  include_ode_truncation: boolean;
  include_sensitivity: boolean;
}

export interface RootMethodDetail {
  method: string;
  root: number | null;
  f_root: number | null;
  iterations: number;
  converged: boolean;
  message: string;
  warning: string;
  history: Array<Record<string, number | null>>;
}

export interface RootSummaryRow {
  method: string;
  converged: boolean;
  root_time_sec: number | null;
  root_time_min: number | null;
  predicted_range_km: number | null;
  iterations: number;
  final_residual: number | null;
}

export interface RootBundle {
  target_soc: number;
  bracket: [number, number] | null;
  consensus_time_sec: number | null;
  consensus_range_km: number | null;
  max_root_spread_sec: number | null;
  summary_rows: RootSummaryRow[];
  methods: Record<string, RootMethodDetail>;
}

export interface SimulationResponse {
  meta: {
    profile: EVProfile;
    dataset: {
      id: string;
      trip_name: string;
      source_filename: string;
      raw_point_count: number;
      uniform_point_count: number;
      duration_sec: number;
      min_gap_sec: number;
      max_gap_sec: number;
      mean_gap_sec: number;
    };
    effective_mass_kg: number;
    effective_ac_kw: number;
    initial_soc_pct: number;
    elapsed_ms: number;
    stage_timings_ms: Record<string, number>;
  };
  overview: {
    predicted_range_km: number | null;
    depletion_time_sec: number | null;
    reserve_15_range_km: number | null;
    reserve_15_time_sec: number | null;
    cycle_distance_km: number;
    cycle_net_kwh: number;
    cycle_regen_kwh: number;
    cycle_wh_per_km: number;
    braking_recovery_pct: number;
    final_soc_pct: number;
    optimal_speed_kmh: number;
    min_wh_per_km: number;
    max_steady_range_km: number;
    peak_power_kw: number;
    peak_regen_kw: number;
    energy_attribution: {
      aero_kwh: number;
      roll_kwh: number;
      inertia_kwh: number;
      ac_kwh: number;
      regen_kwh: number;
      aero_pct: number;
      roll_pct: number;
      inertia_pct: number;
      ac_pct: number;
    };
  };
  telemetry: {
    raw_t: number[];
    raw_v: number[];
    t: number[];
    speed_kmh: number[];
    accel_ms2: number[];
    accel_events: Record<string, unknown>;
    diff_order: number;
    interp_method: string;
    interp_window: number | null;
    divided_diff_preview: { t: number[]; v: number[]; table: Array<Array<number | null>> };
    forward_diff_preview: { t: number[]; v: number[]; table: Array<Array<number | null>> };
    runge: {
      t_uniform: number[];
      v_windowed: number[];
      v_global: Array<number | null>;
      window_size: number;
      global_degree: number;
      global_subsampled: boolean;
      global_overflow: boolean;
      windowed_max_overshoot: number;
      global_max_overshoot: number | null;
      max_abs_difference: number | null;
      runge_detected: boolean;
    } | null;
  };
  power: {
    t: number[];
    speed_kmh: number[];
    p_aero_kw: number[];
    p_roll_kw: number[];
    p_inertia_kw: number[];
    p_regen_kw: number[];
    p_ac_kw: number[];
    p_batt_kw: number[];
    soc_pct: number[];
    integration_comparison: Array<{
      method: string;
      label: string;
      distance_km: number;
      net_energy_kwh: number | null;
      gross_energy_kwh: number | null;
      regen_energy_kwh: number | null;
      wh_per_km: number | null;
      num_intervals: number;
      fallback_used: boolean;
      dist_diff_pct?: number | null;
      energy_diff_pct?: number | null;
    }>;
    primary_integration: {
      method: string;
      label: string;
      distance_km: number;
      net_energy_kwh: number;
      regen_energy_kwh: number;
      wh_per_km: number;
    };
  };
  ode: {
    step_h: number;
    reference_h: number;
    summary_rows: Array<{
      method: string;
      label: string;
      order: number;
      step_h: number;
      num_steps: number;
      function_evals: number;
      final_soc_pct: number;
      soc_drop_pct: number;
      final_abs_error: number;
      max_abs_error: number;
      elapsed_ms: number;
    }>;
    trajectories: Record<string, { method: string; step_h: number; num_steps: number; t: number[]; y: number[]; order: number }>;
    reference: { step_h: number; t: number[]; y: number[] };
    truncation_study: Array<Record<string, number>> | null;
  };
  roots: {
    empty_0: RootBundle;
    reserve_15: RootBundle;
  };
  optimization: {
    optimal_speed_kmh: number;
    min_wh_per_km: number;
    max_range_km: number;
    iterations: number;
    converged: boolean;
    abs_diff_vs_evt_kmh: number | null;
    speed_agreement_kmh: number | null;
    history: Array<Record<string, number>>;
    evt_verification: Record<string, unknown> | null;
    curve: Array<{ speed_kmh: number; power_kw: number; wh_per_km: number; range_km: number }>;
    sensitivity: {
      ac: Array<{ ac_power_kw: number; optimal_speed_kmh: number; min_wh_per_km: number; max_range_km: number }>;
      headwind: Array<{ headwind_kmh: number; optimal_speed_kmh: number; min_wh_per_km: number; max_range_km: number }>;
      payload: Array<{ payload_kg: number; total_mass_kg: number; optimal_speed_kmh: number; min_wh_per_km: number; max_range_km: number }>;
    } | null;
  };
  errors_calculus: {
    range_uncertainty: {
      nominal_range_km: number;
      delta_range_km: number;
      range_low_km: number;
      range_high_km: number;
      relative_uncertainty_pct: number;
      energy_nominal_kwh: number;
      energy_uncertainty_kwh: number;
      speed_rel_pct: number;
      voltage_rel_pct: number;
      capacity_rel_pct: number;
      speed_variance_share_pct: number;
      voltage_variance_share_pct: number;
      capacity_variance_share_pct: number;
    } | null;
    evt_power: Record<string, unknown> | null;
    evt_speed: Record<string, unknown> | null;
    mvt_accel: Record<string, unknown> | null;
  };
}

export interface LUPackScenario {
  id: string;
  label: string;
  description: string;
  cell_voltages_v: number[];
  internal_resistances_ohm: number[];
  balancing_resistances_ohm: number[];
}

export interface LUPackResponse {
  label: string;
  num_cells: number;
  method: string;
  cell_voltages_v: number[];
  internal_resistances_ohm: number[];
  balancing_resistances_ohm: number[];
  conductance_matrix_g: number[][];
  source_vector_i: number[];
  node_voltages_v: number[];
  balancing_currents_a: number[];
  balancing_power_w: number[];
  cell_currents_a: number[];
  internal_power_loss_w: number[];
  total_balancing_power_w: number;
  total_internal_loss_w: number;
  total_thermal_loss_w: number;
  ocv_spread_v: number;
  node_voltage_spread_v: number;
  is_diagonally_dominant: boolean;
  cross_method_max_diff_v: number;
  kcl_sum_cell_currents_a: number;
  lu: {
    L: number[][];
    U: number[][];
    A_inv: number[][] | null;
    determinant: number;
    residual_norm: number;
    lu_error_norm: number | null;
    inverse_error_norm: number | null;
  };
}

export interface CustomLUResponse {
  method: string;
  x: number[];
  y: number[] | null;
  L: number[][];
  U: number[][];
  permutation: number[] | null;
  A_inv: number[][] | null;
  determinant: number;
  residual_norm: number;
  lu_error_norm: number | null;
  inverse_error_norm: number | null;
}

export interface SavedRun {
  run_id: number;
  trip_id: number;
  trip_name?: string;
  profile_name?: string;
  interpolation_method: string;
  integration_method: string;
  ode_method: string;
  root_method: string;
  step_size_h: number;
  total_distance_km: number;
  total_energy_kwh: number;
  initial_soc_pct: number;
  final_soc_pct: number;
  depletion_time_sec: number | null;
  optimal_speed_kmh: number;
  max_range_km: number;
  propagated_error_pct: number;
  created_at: string;
}

export interface SavedPack {
  pack_id: number;
  pack_name: string;
  num_cells: number;
  lu_method: string;
  residual_norm: number | null;
  created_at: string;
}

const API_BASE = (import.meta.env.VITE_API_BASE_URL ?? '').replace(/\/+$/, '');

function apiUrl(path: string): string {
  return `${API_BASE}${path}`;
}

async function apiFetch<T>(url: string, init?: RequestInit): Promise<T> {
  const res = await fetch(apiUrl(url), init);
  const contentType = res.headers.get('content-type') || '';
  if (!res.ok) {
    let msg = `Request failed (${res.status})`;
    if (contentType.includes('application/json')) {
      try {
        const body = await res.json();
        if (body?.detail) msg = String(body.detail);
      } catch {
        // keep default
      }
    }
    throw new Error(msg);
  }
  if (!contentType.includes('application/json')) {
    throw new Error(
      'EcoRoute backend API is unreachable at this URL. Configure VITE_API_BASE_URL to your FastAPI server.',
    );
  }
  return (await res.json()) as T;
}

export const api = {
  getProfiles: () => apiFetch<{ profiles: EVProfile[] }>('/api/profiles'),
  createProfile: (payload: Omit<EVProfile, 'profile_id' | 'is_preset' | 'segment'>) =>
    apiFetch<{ profile: EVProfile }>('/api/profiles', {
      method: 'POST',
      headers: { 'Content-Type': 'application/json' },
      body: JSON.stringify(payload),
    }),
  deleteProfile: (id: number) => apiFetch<{ deleted: boolean }>(`/api/profiles/${id}`, { method: 'DELETE' }),

  getDatasets: () => apiFetch<{ datasets: DatasetItem[] }>('/api/datasets'),
  uploadDataset: (file: File) => {
    const fd = new FormData();
    fd.append('file', file);
    return apiFetch<{ dataset: DatasetItem }>('/api/datasets/upload', { method: 'POST', body: fd });
  },

  simulate: (params: SimulationParams) =>
    apiFetch<SimulationResponse>('/api/simulate', {
      method: 'POST',
      headers: { 'Content-Type': 'application/json' },
      body: JSON.stringify(params),
    }),

  getRootEdgeCases: () =>
    apiFetch<{
      cases: Array<{
        id: string;
        title: string;
        expression: string;
        converged: boolean;
        iterations: number;
        message: string;
        warning: string;
      }>;
    }>('/api/roots/edge-cases'),

  verifySymbolicCalculus: (payload: {
    expression: string;
    variable: string;
    a: number;
    b: number;
    target_value: number;
  }) =>
    apiFetch<{ evt: Record<string, unknown>; ivt: Record<string, unknown>; mvt: Record<string, unknown> }>(
      '/api/calculus/symbolic',
      {
        method: 'POST',
        headers: { 'Content-Type': 'application/json' },
        body: JSON.stringify(payload),
      },
    ),

  getLUScenarios: () => apiFetch<{ scenarios: LUPackScenario[] }>('/api/lu/scenarios'),
  solveLUPack: (payload: {
    cell_voltages_v: number[];
    internal_resistances_ohm: number[];
    balancing_resistances_ohm: number[];
    method: 'doolittle' | 'crout';
    label: string;
  }) =>
    apiFetch<LUPackResponse>('/api/lu/pack', {
      method: 'POST',
      headers: { 'Content-Type': 'application/json' },
      body: JSON.stringify(payload),
    }),
  solveLUCustom: (payload: {
    matrix_a: number[][];
    vector_b: number[];
    method: 'doolittle' | 'crout' | 'doolittle_pivoted' | 'crout_pivoted';
  }) =>
    apiFetch<CustomLUResponse>('/api/lu/custom', {
      method: 'POST',
      headers: { 'Content-Type': 'application/json' },
      body: JSON.stringify(payload),
    }),

  getRuns: () => apiFetch<{ runs: SavedRun[] }>('/api/runs'),
  saveRun: (params: SimulationParams) =>
    apiFetch<{ run_id: number; run: SavedRun }>('/api/runs/save', {
      method: 'POST',
      headers: { 'Content-Type': 'application/json' },
      body: JSON.stringify(params),
    }),
  deleteRun: (id: number) => apiFetch<{ deleted: boolean }>(`/api/runs/${id}`, { method: 'DELETE' }),

  getPacks: () => apiFetch<{ packs: SavedPack[] }>('/api/packs'),
  savePack: (payload: {
    profile_id: number | null;
    pack_name: string;
    cell_voltages_v: number[];
    internal_resistances_ohm: number[];
    balancing_resistances_ohm: number[];
    lu_method: 'doolittle' | 'crout';
  }) =>
    apiFetch<{ pack_id: number; packs: SavedPack[] }>('/api/packs/save', {
      method: 'POST',
      headers: { 'Content-Type': 'application/json' },
      body: JSON.stringify(payload),
    }),
  deletePack: (id: number) => apiFetch<{ deleted: boolean }>(`/api/packs/${id}`, { method: 'DELETE' }),

  downloadExport: async (kind: 'csv' | 'markdown', params: SimulationParams) => {
    const res = await fetch(apiUrl(`/api/export/${kind}`), {
      method: 'POST',
      headers: { 'Content-Type': 'application/json' },
      body: JSON.stringify(params),
    });
    if (!res.ok) throw new Error(`Export failed (${res.status})`);
    const blob = await res.blob();
    const disp = res.headers.get('content-disposition') || '';
    const match = disp.match(/filename="([^"]+)"/);
    const filename = match ? match[1] : kind === 'csv' ? 'ecoroute_telemetry.csv' : 'ecoroute_report.md';
    const url = URL.createObjectURL(blob);
    const a = document.createElement('a');
    a.href = url;
    a.download = filename;
    document.body.appendChild(a);
    a.click();
    a.remove();
    URL.revokeObjectURL(url);
    return filename;
  },
};
