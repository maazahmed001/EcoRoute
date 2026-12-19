import { useEffect, useState } from 'react';
import { Trash2 } from 'lucide-react';
import { api, type SavedPack, type SavedRun, type SimulationParams, type SimulationResponse } from '../lib/api';
import { fmtNum, fmtSci } from '../lib/utils';
import { KpiStrip, PageHeader, Panel, PanelHeader, StudioButton } from '../components/StudioUI';

export function ErrorsPage({
  data,
  params,
  onPatchParams,
  refreshToken,
  onNotify,
}: {
  data: SimulationResponse;
  params: SimulationParams;
  onPatchParams: (patch: Partial<SimulationParams>) => void;
  refreshToken: number;
  onNotify: (msg: string) => void;
}) {
  const { errors_calculus } = data;
  const unc = errors_calculus.range_uncertainty;
  const evtP = errors_calculus.evt_power as Record<string, number> | null;
  const evtV = errors_calculus.evt_speed as Record<string, number> | null;
  const mvtA = errors_calculus.mvt_accel as Record<string, number | boolean> | null;

  const [expr, setExpr] = useState('x**3 - 3*x');
  const [boundA, setBoundA] = useState('-2');
  const [boundB, setBoundB] = useState('2');
  const [targetVal, setTargetVal] = useState('0');
  const [symResult, setSymResult] = useState<{
    evt: Record<string, unknown>;
    ivt: Record<string, unknown>;
    mvt: Record<string, unknown>;
  } | null>(null);
  const [symError, setSymError] = useState<string | null>(null);

  const [runs, setRuns] = useState<SavedRun[]>([]);
  const [packs, setPacks] = useState<SavedPack[]>([]);

  const loadHistory = () => {
    api.getRuns().then((r) => setRuns(r.runs)).catch(() => {});
    api.getPacks().then((p) => setPacks(p.packs)).catch(() => {});
  };

  useEffect(() => {
    loadHistory();
  }, [refreshToken]);

  const runSymbolic = async () => {
    setSymError(null);
    try {
      const res = await api.verifySymbolicCalculus({
        expression: expr,
        variable: 'x',
        a: Number(boundA),
        b: Number(boundB),
        target_value: Number(targetVal),
      });
      setSymResult(res);
    } catch (err) {
      setSymResult(null);
      setSymError(err instanceof Error ? err.message : 'Verification failed.');
    }
  };

  useEffect(() => {
    runSymbolic();
  }, []);

  const handleDeleteRun = async (id: number) => {
    try {
      await api.deleteRun(id);
      setRuns((prev) => prev.filter((r) => r.run_id !== id));
      onNotify(`Deleted saved run #${id}.`);
    } catch {
      onNotify('Unable to delete run.');
    }
  };

  const handleDeletePack = async (id: number) => {
    try {
      await api.deletePack(id);
      setPacks((prev) => prev.filter((p) => p.pack_id !== id));
      onNotify(`Deleted saved pack #${id}.`);
    } catch {
      onNotify('Unable to delete pack.');
    }
  };

  return (
    <div className="space-y-6">
      <PageHeader
        title="Sensor Uncertainty, Calculus Bounds & History"
        subtitle="Propagate EV speed, pack voltage, and capacity measurement tolerances into Range ± ΔRange confidence intervals, verify EVT/IVT/MVT theorems, and manage saved SQLite runs."
      />

      {/* Sensor Uncertainty Controls */}
      <Panel>
        <div className="grid grid-cols-1 sm:grid-cols-3 gap-5 text-xs">
          <label className="space-y-2">
            <div className="flex justify-between">
              <span className="text-[#52525B]">Speed Sensor Tolerance (±Δv)</span>
              <span className="font-mono-num font-medium text-[#09090B]">±{params.dv_kmh.toFixed(1)} km/h</span>
            </div>
            <input
              type="range"
              min={0}
              max={5}
              step={0.2}
              value={params.dv_kmh}
              onChange={(e) => onPatchParams({ dv_kmh: Number(e.target.value) })}
              className="studio-range w-full"
            />
          </label>

          <label className="space-y-2">
            <div className="flex justify-between">
              <span className="text-[#52525B]">Pack Voltage Tolerance (±ΔV)</span>
              <span className="font-mono-num font-medium text-[#09090B]">±{params.dV_volt.toFixed(1)} V</span>
            </div>
            <input
              type="range"
              min={0}
              max={15}
              step={0.5}
              value={params.dV_volt}
              onChange={(e) => onPatchParams({ dV_volt: Number(e.target.value) })}
              className="studio-range w-full"
            />
          </label>

          <label className="space-y-2">
            <div className="flex justify-between">
              <span className="text-[#52525B]">Capacity Tolerance (±ΔE)</span>
              <span className="font-mono-num font-medium text-[#09090B]">±{params.dE_kwh.toFixed(1)} kWh</span>
            </div>
            <input
              type="range"
              min={0}
              max={3}
              step={0.1}
              value={params.dE_kwh}
              onChange={(e) => onPatchParams({ dE_kwh: Number(e.target.value) })}
              className="studio-range w-full"
            />
          </label>
        </div>
      </Panel>

      {unc ? (
        <KpiStrip
          items={[
            {
              label: 'Nominal Range',
              value: fmtNum(unc.nominal_range_km, 1),
              unit: 'km',
              sub: `at ${params.initial_soc_pct}% initial SoC`,
            },
            {
              label: 'Confidence Band (±ΔR)',
              value: `±${fmtNum(unc.delta_range_km, 2)}`,
              unit: 'km',
              sub: `[${fmtNum(unc.range_low_km, 1)}, ${fmtNum(unc.range_high_km, 1)}] km`,
              tone: 'amber',
            },
            {
              label: 'Combined Rel. Error',
              value: fmtNum(unc.relative_uncertainty_pct, 2),
              unit: '%',
              sub: `ΔE_trip = ±${fmtNum(unc.energy_uncertainty_kwh, 4)} kWh`,
            },
            {
              label: 'Variance Share (v / V / E)',
              value: `${unc.speed_variance_share_pct.toFixed(0)}/${unc.voltage_variance_share_pct.toFixed(0)}/${unc.capacity_variance_share_pct.toFixed(0)}`,
              unit: '%',
              sub: 'Quadrature variance attribution',
              tone: 'green',
            },
          ]}
        />
      ) : null}

      {/* Discrete Trip EVT/MVT + Interactive Symbolic Theorem Verifier */}
      <div className="grid grid-cols-1 lg:grid-cols-12 gap-5">
        <Panel className="lg:col-span-5 space-y-3 text-xs">
          <PanelHeader
            title="Active Trip Calculus Bounds"
            subtitle="Discrete Extreme Value & Mean Value verification over the resampled cycle"
          />
          {evtP ? (
            <div className="bg-[#FAFAFA] border border-[#E4E4E7] rounded-[4px] p-3">
              <div className="font-medium text-[#09090B]">Power Extrema (EVT)</div>
              <div className="font-mono-num text-[#52525B] mt-1">
                Max {fmtNum(evtP.max_value, 2)} kW @ t = {fmtNum(evtP.max_time_sec, 1)}s
                <br />
                Min {fmtNum(evtP.min_value, 2)} kW @ t = {fmtNum(evtP.min_time_sec, 1)}s
              </div>
            </div>
          ) : null}
          {evtV ? (
            <div className="bg-[#FAFAFA] border border-[#E4E4E7] rounded-[4px] p-3">
              <div className="font-medium text-[#09090B]">Speed Extrema (EVT)</div>
              <div className="font-mono-num text-[#52525B] mt-1">
                Max {fmtNum(evtV.max_value, 1)} km/h @ t = {fmtNum(evtV.max_time_sec, 1)}s
                <br />
                Min {fmtNum(evtV.min_value, 1)} km/h @ t = {fmtNum(evtV.min_time_sec, 1)}s
              </div>
            </div>
          ) : null}
          {mvtA ? (
            <div className="bg-[#FAFAFA] border border-[#E4E4E7] rounded-[4px] p-3">
              <div className="font-medium text-[#09090B]">Average Acceleration Match (MVT)</div>
              <div className="font-mono-num text-[#52525B] mt-1">
                Secant slope {fmtNum(Number(mvtA.avg_accel_ms2), 4)} m/s² matched at t* ={' '}
                {fmtNum(Number(mvtA.primary_c_sec ?? mvtA.closest_sample_time_sec), 1)}s (a ={' '}
                {fmtNum(Number(mvtA.closest_sample_accel_ms2), 4)} m/s²)
              </div>
            </div>
          ) : null}
        </Panel>

        <Panel className="lg:col-span-7 space-y-4 text-xs">
          <PanelHeader
            title="Symbolic Theorem Verifier (EVT · IVT · MVT)"
            subtitle="Evaluate exact symbolic critical points, sign-change guarantees, and MVT tangents via SymPy"
          />
          <div className="grid grid-cols-1 sm:grid-cols-12 gap-2.5 items-end">
            <label className="sm:col-span-5">
              <span className="block text-[#52525B] mb-1">f(x)</span>
              <input
                type="text"
                value={expr}
                onChange={(e) => setExpr(e.target.value)}
                className="w-full px-2.5 py-1.5 border border-[#E4E4E7] rounded-[4px] font-mono-num text-[#09090B] bg-white"
              />
            </label>
            <label className="sm:col-span-2">
              <span className="block text-[#52525B] mb-1">a</span>
              <input
                type="number"
                value={boundA}
                onChange={(e) => setBoundA(e.target.value)}
                className="w-full px-2 py-1.5 border border-[#E4E4E7] rounded-[4px] font-mono-num text-[#09090B] bg-white"
              />
            </label>
            <label className="sm:col-span-2">
              <span className="block text-[#52525B] mb-1">b</span>
              <input
                type="number"
                value={boundB}
                onChange={(e) => setBoundB(e.target.value)}
                className="w-full px-2 py-1.5 border border-[#E4E4E7] rounded-[4px] font-mono-num text-[#09090B] bg-white"
              />
            </label>
            <label className="sm:col-span-1">
              <span className="block text-[#52525B] mb-1">k</span>
              <input
                type="number"
                value={targetVal}
                onChange={(e) => setTargetVal(e.target.value)}
                className="w-full px-2 py-1.5 border border-[#E4E4E7] rounded-[4px] font-mono-num text-[#09090B] bg-white"
              />
            </label>
            <div className="sm:col-span-2">
              <StudioButton variant="solid" onClick={runSymbolic} className="w-full">
                Verify
              </StudioButton>
            </div>
          </div>

          {symError ? (
            <div className="p-2.5 rounded-[4px] bg-[#FEF2F2] border border-[#FECACA] text-[#B91C1C]">
              {symError}
            </div>
          ) : symResult ? (
            <div className="grid grid-cols-1 sm:grid-cols-3 gap-3 font-mono-num">
              <div className="bg-[#FAFAFA] border border-[#E4E4E7] rounded-[4px] p-3">
                <div className="font-sans font-medium text-[#09090B]">EVT Extrema</div>
                <div className="text-[#52525B] mt-1.5">
                  Min: {fmtNum(Number(symResult.evt.min_value), 4)} @ x={fmtNum(Number(symResult.evt.min_x), 3)}
                </div>
                <div className="text-[#52525B] mt-0.5">
                  Max: {fmtNum(Number(symResult.evt.max_value), 4)} @ x={fmtNum(Number(symResult.evt.max_x), 3)}
                </div>
              </div>
              <div className="bg-[#FAFAFA] border border-[#E4E4E7] rounded-[4px] p-3">
                <div className="font-sans font-medium text-[#09090B]">IVT Guarantee</div>
                <div
                  className={
                    symResult.ivt.root_guaranteed ? 'text-[#15803D] font-medium mt-1.5' : 'text-[#B45309] mt-1.5'
                  }
                >
                  {symResult.ivt.root_guaranteed ? 'Root Guaranteed' : 'No Sign Change'}
                </div>
                <div className="text-[#63636B] mt-0.5">
                  f(a)={fmtNum(Number(symResult.ivt.f_a), 2)}, f(b)={fmtNum(Number(symResult.ivt.f_b), 2)}
                </div>
              </div>
              <div className="bg-[#FAFAFA] border border-[#E4E4E7] rounded-[4px] p-3">
                <div className="font-sans font-medium text-[#09090B]">MVT Tangent</div>
                <div className="text-[#52525B] mt-1.5">
                  Secant: {fmtNum(Number(symResult.mvt.secant_slope), 4)}
                </div>
                <div className="text-[#15803D] mt-0.5 truncate">
                  c ={' '}
                  {Array.isArray(symResult.mvt.c_points) && symResult.mvt.c_points.length > 0
                    ? (symResult.mvt.c_points as number[]).map((v) => v.toFixed(3)).join(', ')
                    : '—'}
                </div>
              </div>
            </div>
          ) : null}
        </Panel>
      </div>

      {/* Persisted SQLite Run & Pack History */}
      <Panel>
        <PanelHeader
          title="Saved Simulation Runs"
          subtitle="Persisted SQLite telemetry archive (use Export → Save Run to History to log the active run)"
          right={<span className="font-mono-num text-[#63636B]">{runs.length} runs</span>}
        />
        {runs.length === 0 ? (
          <div className="py-6 text-center text-xs text-[#63636B]">
            No runs saved yet. Open the Export menu in the top bar and click &ldquo;Save Run to History&rdquo;.
          </div>
        ) : (
          <div className="overflow-x-auto">
            <table className="w-full text-xs border-collapse">
              <thead>
                <tr className="border-b border-[#E4E4E7] text-[#63636B]">
                  <th className="py-2 px-3 text-left font-medium">#</th>
                  <th className="py-2 px-3 text-left font-medium">Vehicle / Trip</th>
                  <th className="py-2 px-3 text-right font-medium">Distance</th>
                  <th className="py-2 px-3 text-right font-medium">Energy</th>
                  <th className="py-2 px-3 text-right font-medium">SoC</th>
                  <th className="py-2 px-3 text-right font-medium">v* (km/h)</th>
                  <th className="py-2 px-3 text-right font-medium">Err %</th>
                  <th className="py-2 px-3 text-right font-medium">Action</th>
                </tr>
              </thead>
              <tbody className="divide-y divide-[#F4F4F5] font-mono-num">
                {runs.map((r) => (
                  <tr key={r.run_id} className="hover:bg-[#FAFAFA]">
                    <td className="py-2 px-3 text-[#63636B]">{r.run_id}</td>
                    <td className="py-2 px-3 font-sans text-[#09090B]">
                      {r.profile_name ?? 'EV'} · <span className="text-[#63636B]">{r.trip_name ?? `Trip #${r.trip_id}`}</span>
                    </td>
                    <td className="py-2 px-3 text-right text-[#09090B]">{r.total_distance_km.toFixed(2)} km</td>
                    <td className="py-2 px-3 text-right text-[#09090B]">{r.total_energy_kwh.toFixed(3)} kWh</td>
                    <td className="py-2 px-3 text-right text-[#52525B]">
                      {r.initial_soc_pct.toFixed(0)}%→{r.final_soc_pct.toFixed(1)}%
                    </td>
                    <td className="py-2 px-3 text-right text-[#B45309]">{r.optimal_speed_kmh.toFixed(1)}</td>
                    <td className="py-2 px-3 text-right text-[#15803D]">{r.propagated_error_pct.toFixed(2)}%</td>
                    <td className="py-2 px-3 text-right">
                      <button
                        type="button"
                        onClick={() => handleDeleteRun(r.run_id)}
                        aria-label={`Delete run ${r.run_id}`}
                        className="p-1 text-[#63636B] hover:text-[#B91C1C] cursor-pointer"
                      >
                        <Trash2 className="w-3.5 h-3.5" />
                      </button>
                    </td>
                  </tr>
                ))}
              </tbody>
            </table>
          </div>
        )}
      </Panel>

      {packs.length > 0 ? (
        <Panel>
          <PanelHeader
            title="Saved Battery Pack Configurations"
            subtitle="Persisted multi-cell balancing networks"
            right={<span className="font-mono-num text-[#63636B]">{packs.length} saved</span>}
          />
          <div className="overflow-x-auto">
            <table className="w-full text-xs border-collapse">
              <thead>
                <tr className="border-b border-[#E4E4E7] text-[#63636B]">
                  <th className="py-2 px-3 text-left font-medium">Pack Name</th>
                  <th className="py-2 px-3 text-right font-medium">Cells</th>
                  <th className="py-2 px-3 text-right font-medium">LU Method</th>
                  <th className="py-2 px-3 text-right font-medium">Residual</th>
                  <th className="py-2 px-3 text-right font-medium">Action</th>
                </tr>
              </thead>
              <tbody className="divide-y divide-[#F4F4F5] font-mono-num">
                {packs.map((p) => (
                  <tr key={p.pack_id} className="hover:bg-[#FAFAFA]">
                    <td className="py-2 px-3 font-sans font-medium text-[#09090B]">{p.pack_name}</td>
                    <td className="py-2 px-3 text-right text-[#52525B]">{p.num_cells}</td>
                    <td className="py-2 px-3 text-right text-[#52525B]">{p.lu_method}</td>
                    <td className="py-2 px-3 text-right text-[#15803D]">{fmtSci(p.residual_norm, 2)}</td>
                    <td className="py-2 px-3 text-right">
                      <button
                        type="button"
                        onClick={() => handleDeletePack(p.pack_id)}
                        aria-label={`Delete pack ${p.pack_name}`}
                        className="p-1 text-[#63636B] hover:text-[#B91C1C] cursor-pointer"
                      >
                        <Trash2 className="w-3.5 h-3.5" />
                      </button>
                    </td>
                  </tr>
                ))}
              </tbody>
            </table>
          </div>
        </Panel>
      ) : null}
    </div>
  );
}
