import { useEffect, useMemo, useState } from 'react';
import {
  CartesianGrid,
  Line,
  LineChart,
  ResponsiveContainer,
  Tooltip,
  XAxis,
  YAxis,
} from 'recharts';
import { api, type SimulationParams, type SimulationResponse } from '../lib/api';
import { fmtNum, fmtSci } from '../lib/utils';
import {
  CHART_TOOLTIP_STYLE,
  KpiStrip,
  PageHeader,
  Panel,
  PanelHeader,
  SegmentedControl,
} from '../components/StudioUI';

export function OdeRootsPage({
  data,
  params,
  onPatchParams,
}: {
  data: SimulationResponse;
  params: SimulationParams;
  onPatchParams: (patch: Partial<SimulationParams>) => void;
}) {
  const { ode, roots } = data;
  const [targetTab, setTargetTab] = useState<'empty_0' | 'reserve_15'>('empty_0');
  const [chartTab, setChartTab] = useState<'ode' | 'convergence'>('ode');
  const [selectedRootMethod, setSelectedRootMethod] = useState<string>('newton_raphson');
  const [edgeCases, setEdgeCases] = useState<
    Array<{ id: string; title: string; expression: string; converged: boolean; iterations: number; message: string }>
  >([]);

  useEffect(() => {
    api
      .getRootEdgeCases()
      .then((res) => setEdgeCases(res.cases))
      .catch(() => {});
  }, []);

  const activeBundle = roots[targetTab];

  const odeChartData = useMemo(() => {
    const euler = ode.trajectories.euler;
    const heun = ode.trajectories.improved_euler;
    const rk4 = ode.trajectories.rk4;
    if (!rk4) return [];
    return rk4.t.map((tk, i) => ({
      t: Number(tk.toFixed(1)),
      euler: euler?.y[i] !== undefined ? Number(euler.y[i].toFixed(4)) : null,
      heun: heun?.y[i] !== undefined ? Number(heun.y[i].toFixed(4)) : null,
      rk4: Number(rk4.y[i].toFixed(4)),
    }));
  }, [ode]);

  const convergenceChartData = useMemo(() => {
    const methods = activeBundle.methods;
    const maxLen = Math.max(
      1,
      ...Object.values(methods).map((m) => m.history.length),
    );
    const rows = [];
    for (let k = 0; k < Math.min(maxLen, 25); k++) {
      const row: Record<string, number | null> = { iter: k + 1 };
      for (const key of ['bisection', 'false_position', 'newton_raphson', 'fixed_point']) {
        const entry = methods[key]?.history[k];
        const rawErr = entry ? Math.abs(entry.abs_error ?? entry.f_x ?? 0) : null;
        row[key] = rawErr !== null && rawErr > 0 ? Number(Math.log10(Math.max(rawErr, 1e-16)).toFixed(2)) : null;
      }
      rows.push(row);
    }
    return rows;
  }, [activeBundle]);

  const activeMethodDetail = activeBundle.methods[selectedRootMethod] ?? Object.values(activeBundle.methods)[0];
  const rk4Row = ode.summary_rows.find((r) => r.method === 'rk4');

  return (
    <div className="space-y-6">
      <PageHeader
        title="Battery SoC Dynamics & Depletion Solvers"
        subtitle="Five numerical ODE solvers coupled with four iterative root-finding methods to pinpoint exact 0% depletion and 15% reserve times."
      />

      <Panel className="py-3">
        <div className="flex flex-wrap items-center justify-between gap-4 text-xs">
          <div className="flex flex-wrap items-center gap-4">
            <div className="flex items-center gap-2">
              <span className="text-[#63636B]">ODE Step h</span>
              <SegmentedControl
                ariaLabel="ODE step size"
                value={String(params.ode_step_h)}
                onChange={(v) => onPatchParams({ ode_step_h: Number(v) })}
                options={[
                  { value: '1', label: '1s' },
                  { value: '2', label: '2s' },
                  { value: '5', label: '5s' },
                  { value: '10', label: '10s' },
                  { value: '20', label: '20s' },
                ]}
              />
            </div>

            <div className="flex items-center gap-2">
              <span className="text-[#63636B]">Target</span>
              <SegmentedControl
                ariaLabel="Root-finding SoC target"
                value={targetTab}
                onChange={setTargetTab}
                options={[
                  { value: 'empty_0', label: '0% Empty' },
                  { value: 'reserve_15', label: '15% Reserve' },
                ]}
              />
            </div>

            <div className="flex items-center gap-2">
              <span className="text-[#63636B]">Voltage Sag</span>
              <SegmentedControl
                ariaLabel="Voltage sag coupling"
                value={String(params.soc_voltage_sag_coeff)}
                onChange={(v) => onPatchParams({ soc_voltage_sag_coeff: Number(v) })}
                options={[
                  { value: '0', label: 'Ideal' },
                  { value: '0.05', label: '5% Sag' },
                  { value: '0.1', label: '10% Sag' },
                ]}
              />
            </div>
          </div>

          <label className="inline-flex items-center gap-2 cursor-pointer select-none text-[#09090B]">
            <input
              type="checkbox"
              checked={params.include_ode_truncation}
              onChange={(e) => onPatchParams({ include_ode_truncation: e.target.checked })}
              className="accent-[#09090B] cursor-pointer"
            />
            <span>Run Step-Size Truncation Study</span>
          </label>
        </div>
      </Panel>

      <KpiStrip
        items={[
          {
            label: targetTab === 'empty_0' ? 'Depletion Time (0%)' : '15% Reserve Time',
            value: activeBundle.consensus_time_sec ? fmtNum(activeBundle.consensus_time_sec / 60, 1) : '—',
            unit: 'min',
            sub: activeBundle.consensus_time_sec
              ? `${fmtNum(activeBundle.consensus_time_sec, 1)} s exact consensus`
              : 'Already below target',
          },
          {
            label: targetTab === 'empty_0' ? 'Projected Range' : '15% Reserve Range',
            value: fmtNum(activeBundle.consensus_range_km, 1),
            unit: 'km',
            sub: '4-method consensus',
            tone: 'green',
          },
          {
            label: 'Cross-Method Spread',
            value: fmtSci(activeBundle.max_root_spread_sec, 2),
            unit: 's',
            sub: `tolerance ${params.root_tol.toExponential(0)}`,
            tone: 'green',
          },
          {
            label: 'RK4 Final Cycle SoC',
            value: fmtNum(rk4Row?.final_soc_pct, 3),
            unit: '%',
            sub: `err ${fmtSci(rk4Row?.final_abs_error, 2)} vs fine ref`,
          },
        ]}
      />

      <div className="grid grid-cols-1 lg:grid-cols-12 gap-5">
        <Panel className="lg:col-span-7">
          <PanelHeader
            title={chartTab === 'ode' ? 'Battery SoC Trajectory Comparison' : 'Root-Finder Error Decay (Log₁₀)'}
            subtitle={
              chartTab === 'ode'
                ? `Integrating d(SoC)/dt = −P(t)/(36·E_max) at h = ${ode.step_h.toFixed(1)}s`
                : 'Iterative convergence rate across bracketing and open root-finders'
            }
            right={
              <SegmentedControl
                ariaLabel="Chart mode"
                value={chartTab}
                onChange={setChartTab}
                options={[
                  { value: 'ode', label: 'SoC ODEs' },
                  { value: 'convergence', label: 'Root Decay' },
                ]}
              />
            }
          />
          <div className="h-[260px] w-full">
            <ResponsiveContainer width="100%" height="100%">
              {chartTab === 'ode' ? (
                <LineChart data={odeChartData} margin={{ top: 8, right: 8, left: -8, bottom: 0 }}>
                  <CartesianGrid stroke="#F4F4F5" vertical={false} />
                  <XAxis
                    dataKey="t"
                    tick={{ fontSize: 11, fill: '#63636B', fontFamily: 'JetBrains Mono, monospace' }}
                    tickFormatter={(v) => `${v}s`}
                    axisLine={{ stroke: '#E4E4E7' }}
                    tickLine={false}
                  />
                  <YAxis
                    domain={['auto', 'auto']}
                    tick={{ fontSize: 11, fill: '#63636B', fontFamily: 'JetBrains Mono, monospace' }}
                    tickFormatter={(v) => `${v.toFixed(1)}%`}
                    axisLine={false}
                    tickLine={false}
                  />
                  <Tooltip contentStyle={CHART_TOOLTIP_STYLE} />
                  <Line type="monotone" dataKey="euler" name="Euler O(h)" stroke="#71717A" strokeDasharray="3 3" dot={false} strokeWidth={1.5} isAnimationActive={false} />
                  <Line type="monotone" dataKey="heun" name="Heun O(h²)" stroke="#D97706" dot={false} strokeWidth={1.6} isAnimationActive={false} />
                  <Line type="monotone" dataKey="rk4" name="RK4 O(h⁴)" stroke="#18181B" dot={false} strokeWidth={2.2} isAnimationActive={false} />
                </LineChart>
              ) : (
                <LineChart data={convergenceChartData} margin={{ top: 8, right: 8, left: -12, bottom: 0 }}>
                  <CartesianGrid stroke="#F4F4F5" vertical={false} />
                  <XAxis
                    dataKey="iter"
                    tick={{ fontSize: 11, fill: '#63636B', fontFamily: 'JetBrains Mono, monospace' }}
                    axisLine={{ stroke: '#E4E4E7' }}
                    tickLine={false}
                  />
                  <YAxis
                    tick={{ fontSize: 11, fill: '#63636B', fontFamily: 'JetBrains Mono, monospace' }}
                    tickFormatter={(v) => `1e${v}`}
                    axisLine={false}
                    tickLine={false}
                  />
                  <Tooltip contentStyle={CHART_TOOLTIP_STYLE} />
                  <Line type="monotone" dataKey="bisection" name="Bisection" stroke="#71717A" strokeWidth={1.5} dot={{ r: 2.5 }} isAnimationActive={false} />
                  <Line type="monotone" dataKey="false_position" name="False Position" stroke="#D97706" strokeWidth={1.6} dot={{ r: 2.5 }} isAnimationActive={false} />
                  <Line type="monotone" dataKey="fixed_point" name="Fixed-Point" stroke="#15803D" strokeWidth={1.6} dot={{ r: 2.5 }} isAnimationActive={false} />
                  <Line type="monotone" dataKey="newton_raphson" name="Newton-Raphson" stroke="#18181B" strokeWidth={2.2} dot={{ r: 3 }} isAnimationActive={false} />
                </LineChart>
              )}
            </ResponsiveContainer>
          </div>
        </Panel>

        <Panel className="lg:col-span-5">
          <PanelHeader
            title="Root-Finding Benchmark"
            subtitle={`Solving SoC(t*) = ${activeBundle.target_soc}%`}
          />
          <div className="overflow-x-auto">
            <table className="w-full text-xs border-collapse">
              <thead>
                <tr className="border-b border-[#E4E4E7] text-[#63636B]">
                  <th className="py-2 px-2 text-left font-medium">Method</th>
                  <th className="py-2 px-2 text-right font-medium">Iters</th>
                  <th className="py-2 px-2 text-right font-medium">Time (min)</th>
                  <th className="py-2 px-2 text-right font-medium">|f(t*)|</th>
                </tr>
              </thead>
              <tbody className="divide-y divide-[#F4F4F5] font-mono-num">
                {activeBundle.summary_rows.map((row) => (
                  <tr key={row.method} className="hover:bg-[#FAFAFA]">
                    <td className="py-2 px-2 font-sans font-medium text-[#09090B]">{row.method}</td>
                    <td className="py-2 px-2 text-right text-[#09090B]">{row.iterations}</td>
                    <td className="py-2 px-2 text-right text-[#09090B]">{fmtNum(row.root_time_min, 2)}</td>
                    <td className="py-2 px-2 text-right text-[#15803D]">{fmtSci(row.final_residual, 1)}</td>
                  </tr>
                ))}
              </tbody>
            </table>
          </div>

          <div className="mt-4 pt-3 border-t border-[#E4E4E7]">
            <div className="flex items-center justify-between gap-2 mb-2">
              <span className="text-xs font-medium text-[#09090B]">Iteration Trace</span>
              <SegmentedControl
                ariaLabel="Select root solver trace"
                value={selectedRootMethod}
                onChange={setSelectedRootMethod}
                options={[
                  { value: 'newton_raphson', label: 'Newton' },
                  { value: 'false_position', label: 'False Pos' },
                  { value: 'bisection', label: 'Bisect' },
                  { value: 'fixed_point', label: 'Fixed-Pt' },
                ]}
              />
            </div>
            <div className="max-h-[155px] overflow-y-auto border border-[#E4E4E7] rounded-[4px]">
              <table className="w-full text-[11px] font-mono-num border-collapse">
                <thead className="sticky top-0 bg-[#FAFAFA] border-b border-[#E4E4E7] text-[#63636B]">
                  <tr>
                    <th className="py-1.5 px-2 text-left">k</th>
                    <th className="py-1.5 px-2 text-right">t_k (s)</th>
                    <th className="py-1.5 px-2 text-right">Residual</th>
                    <th className="py-1.5 px-2 text-right">|Δt|</th>
                  </tr>
                </thead>
                <tbody className="divide-y divide-[#F4F4F5]">
                  {(activeMethodDetail?.history ?? []).slice(0, 15).map((h, i) => (
                    <tr key={i}>
                      <td className="py-1 px-2 text-[#63636B]">{h.k ?? i + 1}</td>
                      <td className="py-1 px-2 text-right text-[#09090B]">{fmtNum(h.x_k ?? h.c ?? h.x_next, 3)}</td>
                      <td className="py-1 px-2 text-right text-[#52525B]">{fmtSci(h.f_x ?? h.f_c, 2)}</td>
                      <td className="py-1 px-2 text-right text-[#63636B]">{fmtSci(h.abs_error, 2)}</td>
                    </tr>
                  ))}
                </tbody>
              </table>
            </div>
          </div>
        </Panel>
      </div>

      {/* 5-Solver ODE Benchmark Table */}
      <Panel>
        <PanelHeader
          title="ODE Solver Accuracy & Cost Benchmark"
          subtitle={`Comparing all 5 solvers at h = ${ode.step_h.toFixed(1)}s against fine RK4 reference (h = ${ode.reference_h.toFixed(2)}s)`}
        />
        <div className="overflow-x-auto">
          <table className="w-full text-xs border-collapse">
            <thead>
              <tr className="border-b border-[#E4E4E7] text-[#63636B]">
                <th className="py-2 px-3 text-left font-medium">Solver</th>
                <th className="py-2 px-3 text-right font-medium">Order</th>
                <th className="py-2 px-3 text-right font-medium">Steps</th>
                <th className="py-2 px-3 text-right font-medium">RHS Evals</th>
                <th className="py-2 px-3 text-right font-medium">Final SoC (%)</th>
                <th className="py-2 px-3 text-right font-medium">Abs Err vs Ref</th>
                <th className="py-2 px-3 text-right font-medium">Runtime (ms)</th>
              </tr>
            </thead>
            <tbody className="divide-y divide-[#F4F4F5] font-mono-num">
              {ode.summary_rows.map((row) => (
                <tr key={row.method} className="hover:bg-[#FAFAFA]">
                  <td className="py-2 px-3 font-sans font-medium text-[#09090B]">{row.label}</td>
                  <td className="py-2 px-3 text-right text-[#52525B]">O(h^{row.order})</td>
                  <td className="py-2 px-3 text-right text-[#52525B]">{row.num_steps}</td>
                  <td className="py-2 px-3 text-right text-[#52525B]">{row.function_evals}</td>
                  <td className="py-2 px-3 text-right text-[#09090B]">{row.final_soc_pct.toFixed(5)}</td>
                  <td className="py-2 px-3 text-right text-[#15803D]">{fmtSci(row.final_abs_error, 2)}</td>
                  <td className="py-2 px-3 text-right text-[#63636B]">{row.elapsed_ms.toFixed(3)}</td>
                </tr>
              ))}
            </tbody>
          </table>
        </div>
      </Panel>

      {/* Optional Step-Size Truncation Study */}
      {ode.truncation_study ? (
        <Panel>
          <PanelHeader
            title="Step-Size Global Truncation Error Study"
            subtitle="Absolute final SoC error across h = 1s to 20s with nonlinear voltage sag enabled"
          />
          <div className="overflow-x-auto">
            <table className="w-full text-xs font-mono-num border-collapse">
              <thead>
                <tr className="border-b border-[#E4E4E7] text-[#63636B]">
                  <th className="py-2 px-3 text-left font-medium">Step h (s)</th>
                  <th className="py-2 px-3 text-right font-medium">Euler Err</th>
                  <th className="py-2 px-3 text-right font-medium">Heun Err</th>
                  <th className="py-2 px-3 text-right font-medium">RK2 Err</th>
                  <th className="py-2 px-3 text-right font-medium">RK3 Err</th>
                  <th className="py-2 px-3 text-right font-medium">RK4 Err</th>
                </tr>
              </thead>
              <tbody className="divide-y divide-[#F4F4F5]">
                {ode.truncation_study.map((r) => (
                  <tr key={r.step_h_sec} className="hover:bg-[#FAFAFA]">
                    <td className="py-2 px-3 text-[#09090B] font-medium">{r.step_h_sec.toFixed(1)}s</td>
                    <td className="py-2 px-3 text-right text-[#52525B]">{fmtSci(r.euler_abs_error, 2)}</td>
                    <td className="py-2 px-3 text-right text-[#52525B]">{fmtSci(r.improved_euler_abs_error, 2)}</td>
                    <td className="py-2 px-3 text-right text-[#52525B]">{fmtSci(r.rk2_abs_error, 2)}</td>
                    <td className="py-2 px-3 text-right text-[#52525B]">{fmtSci(r.rk3_abs_error, 2)}</td>
                    <td className="py-2 px-3 text-right text-[#15803D]">{fmtSci(r.rk4_abs_error, 2)}</td>
                  </tr>
                ))}
              </tbody>
            </table>
          </div>
        </Panel>
      ) : null}

      {/* Solver Guardrail Edge-Case Verification */}
      {edgeCases.length > 0 ? (
        <Panel>
          <PanelHeader
            title="Root-Solver Numerical Guardrails"
            subtitle="Live verification of pathological cases handled cleanly without runtime failure"
          />
          <div className="grid grid-cols-1 md:grid-cols-3 gap-3 text-xs">
            {edgeCases.map((c) => (
              <div key={c.id} className="bg-[#FAFAFA] border border-[#E4E4E7] rounded-[4px] p-3">
                <div className="font-medium text-[#09090B]">{c.title}</div>
                <div className="font-mono-num text-[11px] text-[#63636B] mt-1">{c.expression}</div>
                <p className="text-[#52525B] mt-2 leading-relaxed">{c.message}</p>
              </div>
            ))}
          </div>
        </Panel>
      ) : null}
    </div>
  );
}
