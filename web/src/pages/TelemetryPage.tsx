import { useMemo, useState } from 'react';
import {
  Bar,
  BarChart,
  CartesianGrid,
  ComposedChart,
  Line,
  ReferenceLine,
  ResponsiveContainer,
  Scatter,
  Tooltip,
  XAxis,
  YAxis,
} from 'recharts';
import type { SimulationParams, SimulationResponse } from '../lib/api';
import { fmtNum } from '../lib/utils';
import {
  CHART_TOOLTIP_STYLE,
  KpiStrip,
  PageHeader,
  Panel,
  PanelHeader,
  SegmentedControl,
} from '../components/StudioUI';

export function TelemetryPage({
  data,
  params,
  onPatchParams,
}: {
  data: SimulationResponse;
  params: SimulationParams;
  onPatchParams: (patch: Partial<SimulationParams>) => void;
}) {
  const { meta, telemetry } = data;
  const [showRunge, setShowRunge] = useState(false);
  const [tableTab, setTableTab] = useState<'divided' | 'forward'>('divided');

  const speedData = useMemo(() => {
    const rawMap = new Map<number, number>();
    telemetry.raw_t.forEach((t, idx) => rawMap.set(Math.round(t * 10) / 10, telemetry.raw_v[idx]));

    const rungeGlobal = telemetry.runge?.v_global;
    const n = telemetry.t.length;
    const step = Math.max(1, Math.floor(n / 180));
    const rows = [];
    for (let i = 0; i < n; i += step) {
      const tk = Number(telemetry.t[i].toFixed(1));
      const gVal = rungeGlobal && i < rungeGlobal.length ? rungeGlobal[i] : null;
      // Clamp extreme Runge values visually to [-40, 220] for chart readability while reporting true overshoot in banner
      const clampedGlobal =
        gVal !== null && Number.isFinite(gVal) ? Math.max(-40, Math.min(220, gVal)) : null;
      rows.push({
        t: tk,
        speed: Number(telemetry.speed_kmh[i].toFixed(2)),
        rawSpeed: rawMap.get(tk) ?? null,
        globalPoly: clampedGlobal !== null ? Number(clampedGlobal.toFixed(2)) : null,
      });
    }
    return rows;
  }, [telemetry]);

  const accelData = useMemo(() => {
    const n = telemetry.t.length;
    const step = Math.max(1, Math.floor(n / 120));
    const rows = [];
    for (let i = 0; i < n; i += step) {
      rows.push({
        t: Number(telemetry.t[i].toFixed(1)),
        accel: Number(telemetry.accel_ms2[i].toFixed(3)),
      });
    }
    return rows;
  }, [telemetry]);

  const maxAccel = Math.max(...telemetry.accel_ms2);
  const minAccel = Math.min(...telemetry.accel_ms2);
  const activeDiffTable =
    tableTab === 'divided' ? telemetry.divided_diff_preview : telemetry.forward_diff_preview;

  return (
    <div className="space-y-6">
      <PageHeader
        title="Drive-Cycle Resampling & Kinematics"
        subtitle="Uneven GPS timestamps reconstructed via polynomial interpolation, then differentiated to obtain instantaneous acceleration a(t) = dv/dt."
      />

      {/* Method & Numerical Configuration Bar */}
      <Panel className="py-3">
        <div className="flex flex-wrap items-center justify-between gap-3 text-xs">
          <div className="flex flex-wrap items-center gap-4">
            <div className="flex items-center gap-2">
              <span className="text-[#63636B]">Interpolator</span>
              <SegmentedControl
                ariaLabel="Interpolation method"
                value={params.interp_method}
                onChange={(v) => onPatchParams({ interp_method: v })}
                options={[
                  { value: 'divided_diff', label: 'Divided Diff' },
                  { value: 'lagrange', label: 'Lagrange' },
                ]}
              />
            </div>

            <div className="flex items-center gap-2">
              <span className="text-[#63636B]">Δt</span>
              <SegmentedControl
                ariaLabel="Resampling time step"
                value={String(params.dt_resample)}
                onChange={(v) => onPatchParams({ dt_resample: Number(v) })}
                options={[
                  { value: '0.5', label: '0.5s' },
                  { value: '1', label: '1.0s' },
                  { value: '2', label: '2.0s' },
                ]}
              />
            </div>

            <div className="flex items-center gap-2">
              <span className="text-[#63636B]">Derivative Order</span>
              <SegmentedControl
                ariaLabel="Numerical differentiation order"
                value={String(params.diff_order)}
                onChange={(v) => onPatchParams({ diff_order: Number(v) })}
                options={[
                  { value: '1', label: '1st' },
                  { value: '2', label: '2nd' },
                  { value: '3', label: '3rd' },
                  { value: '4', label: '4th' },
                ]}
              />
            </div>
          </div>

          <label className="inline-flex items-center gap-2 cursor-pointer select-none text-[#09090B]">
            <input
              type="checkbox"
              checked={showRunge}
              onChange={(e) => setShowRunge(e.target.checked)}
              className="accent-[#09090B] rounded cursor-pointer"
            />
            <span>Overlay Global Polynomial (Runge Oscillations)</span>
          </label>
        </div>
      </Panel>

      <KpiStrip
        items={[
          {
            label: 'Raw Irregular Samples',
            value: String(meta.dataset.raw_point_count),
            unit: 'pts',
            sub: `${fmtNum(meta.dataset.min_gap_sec, 1)}–${fmtNum(meta.dataset.max_gap_sec, 1)}s uneven gaps`,
          },
          {
            label: 'Uniform Grid Output',
            value: String(meta.dataset.uniform_point_count),
            unit: 'pts',
            sub: `Δt = ${params.dt_resample}s · ${params.interp_window ?? 'Global'}-pt window`,
            tone: 'green',
          },
          {
            label: 'Peak Acceleration (+a)',
            value: `+${fmtNum(maxAccel, 2)}`,
            unit: 'm/s²',
            sub: `Order-${params.diff_order} Newton difference`,
          },
          {
            label: 'Peak Braking (−a)',
            value: fmtNum(minAccel, 2),
            unit: 'm/s²',
            sub: 'Regenerative capture zone',
            tone: 'amber',
          },
        ]}
      />

      {showRunge && telemetry.runge ? (
        <div className="px-4 py-3 rounded-[4px] bg-[#FEF2F2] border border-[#FECACA] text-xs text-[#991B1B] flex flex-wrap items-center justify-between gap-2">
          <span>
            <strong>Runge&apos;s Phenomenon Detected:</strong> A global degree-{telemetry.runge.global_degree}{' '}
            polynomial produces{' '}
            <span className="font-mono-num font-semibold">
              {telemetry.runge.global_overflow
                ? 'IEEE-754 overflow'
                : `${fmtNum(telemetry.runge.global_max_overshoot, 1)} km/h overshoot`}
            </span>{' '}
            versus{' '}
            <span className="font-mono-num font-semibold">
              {fmtNum(telemetry.runge.windowed_max_overshoot, 2)} km/h
            </span>{' '}
            for local windowed cubic interpolation.
          </span>
        </div>
      ) : null}

      <div className="grid grid-cols-1 lg:grid-cols-12 gap-5">
        <Panel className="lg:col-span-7">
          <PanelHeader
            title="Reconstructed Speed Profile v(t)"
            subtitle="Windowed local cubic polynomial passing exactly through raw irregular GPS nodes"
            right={
              <span className="font-mono-num text-[#63636B]">
                — Resampled · • Raw{showRunge ? ' · -- Global' : ''}
              </span>
            }
          />
          <div className="h-[250px] w-full">
            <ResponsiveContainer width="100%" height="100%">
              <ComposedChart data={speedData} margin={{ top: 8, right: 8, left: -12, bottom: 0 }}>
                <CartesianGrid stroke="#F4F4F5" vertical={false} />
                <XAxis
                  dataKey="t"
                  tick={{ fontSize: 11, fill: '#63636B', fontFamily: 'JetBrains Mono, monospace' }}
                  tickFormatter={(v) => `${v}s`}
                  axisLine={{ stroke: '#E4E4E7' }}
                  tickLine={false}
                />
                <YAxis
                  tick={{ fontSize: 11, fill: '#63636B', fontFamily: 'JetBrains Mono, monospace' }}
                  axisLine={false}
                  tickLine={false}
                />
                <Tooltip contentStyle={CHART_TOOLTIP_STYLE} />
                <Line
                  type="monotone"
                  dataKey="speed"
                  name="Windowed Cubic (km/h)"
                  stroke="#18181B"
                  strokeWidth={2}
                  dot={false}
                  isAnimationActive={false}
                />
                <Scatter dataKey="rawSpeed" name="Raw GPS (km/h)" fill="#D97706" isAnimationActive={false} />
                {showRunge ? (
                  <Line
                    type="monotone"
                    dataKey="globalPoly"
                    name="Global Poly (clamped km/h)"
                    stroke="#B91C1C"
                    strokeWidth={1.4}
                    strokeDasharray="4 3"
                    dot={false}
                    connectNulls
                    isAnimationActive={false}
                  />
                ) : null}
              </ComposedChart>
            </ResponsiveContainer>
          </div>
        </Panel>

        <Panel className="lg:col-span-5">
          <PanelHeader
            title="Instantaneous Acceleration a(t)"
            subtitle={`Newton forward/backward finite differences (order ${params.diff_order})`}
            right={<span className="font-mono-num text-[#63636B]">m/s²</span>}
          />
          <div className="h-[250px] w-full">
            <ResponsiveContainer width="100%" height="100%">
              <BarChart data={accelData} margin={{ top: 8, right: 8, left: -16, bottom: 0 }}>
                <CartesianGrid stroke="#F4F4F5" vertical={false} />
                <XAxis
                  dataKey="t"
                  tick={{ fontSize: 11, fill: '#63636B', fontFamily: 'JetBrains Mono, monospace' }}
                  tickFormatter={(v) => `${v}s`}
                  axisLine={{ stroke: '#E4E4E7' }}
                  tickLine={false}
                />
                <YAxis
                  tick={{ fontSize: 11, fill: '#63636B', fontFamily: 'JetBrains Mono, monospace' }}
                  axisLine={false}
                  tickLine={false}
                />
                <Tooltip contentStyle={CHART_TOOLTIP_STYLE} />
                <ReferenceLine y={0} stroke="#D4D4D8" />
                <Bar dataKey="accel" name="Acceleration (m/s²)" fill="#18181B" isAnimationActive={false} />
              </BarChart>
            </ResponsiveContainer>
          </div>
        </Panel>
      </div>

      {/* Difference Tables Inspection */}
      <Panel>
        <PanelHeader
          title="Polynomial Difference Table Inspector"
          subtitle="First 8 nodes of the computed divided or forward difference tableau"
          right={
            <SegmentedControl
              ariaLabel="Difference table type"
              value={tableTab}
              onChange={setTableTab}
              options={[
                { value: 'divided', label: 'Divided Diff (Raw)' },
                { value: 'forward', label: 'Forward Diff (Uniform)' },
              ]}
            />
          }
        />
        <div className="overflow-x-auto">
          <table className="w-full text-xs border-collapse font-mono-num">
            <thead>
              <tr className="border-b border-[#E4E4E7] text-[#63636B]">
                <th className="py-2 px-3 text-left font-medium">t (s)</th>
                <th className="py-2 px-3 text-right font-medium">v(t)</th>
                {activeDiffTable.table[0]?.slice(1, 6).map((_, colIdx) => (
                  <th key={colIdx} className="py-2 px-3 text-right font-medium">
                    {tableTab === 'divided' ? `Order ${colIdx + 1}` : `Δ^${colIdx + 1}v`}
                  </th>
                ))}
              </tr>
            </thead>
            <tbody className="divide-y divide-[#F4F4F5]">
              {activeDiffTable.t.map((tk, rowIdx) => (
                <tr key={rowIdx} className="hover:bg-[#FAFAFA]">
                  <td className="py-2 px-3 text-[#09090B] font-medium">{fmtNum(tk, 1)}</td>
                  <td className="py-2 px-3 text-right text-[#09090B]">{fmtNum(activeDiffTable.v[rowIdx], 2)}</td>
                  {activeDiffTable.table[rowIdx]?.slice(1, 6).map((cell, colIdx) => (
                    <td key={colIdx} className="py-2 px-3 text-right text-[#52525B]">
                      {cell !== null && cell !== undefined ? cell.toFixed(4) : '—'}
                    </td>
                  ))}
                </tr>
              ))}
            </tbody>
          </table>
        </div>
      </Panel>
    </div>
  );
}
