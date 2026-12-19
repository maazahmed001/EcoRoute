import { useMemo } from 'react';
import {
  Area,
  ComposedChart,
  CartesianGrid,
  Line,
  ReferenceLine,
  ResponsiveContainer,
  Tooltip,
  XAxis,
  YAxis,
} from 'recharts';
import type { SimulationResponse } from '../lib/api';
import { fmtNum } from '../lib/utils';
import { CHART_TOOLTIP_STYLE, KpiStrip, PageHeader, Panel, PanelHeader } from '../components/StudioUI';

export function OverviewPage({ data }: { data: SimulationResponse }) {
  const { meta, overview, power, errors_calculus } = data;
  const unc = errors_calculus.range_uncertainty;
  const attr = overview.energy_attribution;

  const chartData = useMemo(() => {
    const n = power.t.length;
    const step = Math.max(1, Math.floor(n / 180));
    const rows = [];
    for (let i = 0; i < n; i += step) {
      rows.push({
        t: Number(power.t[i].toFixed(1)),
        powerKw: Number(power.p_batt_kw[i].toFixed(2)),
        speedKmh: Number(power.speed_kmh[i].toFixed(1)),
      });
    }
    if (n > 1 && (n - 1) % step !== 0) {
      rows.push({
        t: Number(power.t[n - 1].toFixed(1)),
        powerKw: Number(power.p_batt_kw[n - 1].toFixed(2)),
        speedKmh: Number(power.speed_kmh[n - 1].toFixed(1)),
      });
    }
    return rows;
  }, [power]);

  const res15Min = overview.reserve_15_time_sec ? overview.reserve_15_time_sec / 60 : null;

  return (
    <div className="space-y-6">
      <PageHeader
        title="Range & Energy Telemetry"
        subtitle={`${meta.dataset.trip_name} · ${meta.profile.battery_capacity_kwh.toFixed(1)} kWh usable · ${meta.effective_mass_kg.toFixed(0)} kg effective mass · ${meta.profile.segment}`}
      />

      <KpiStrip
        items={[
          {
            label: 'Predicted Range (0% SoC)',
            value: fmtNum(overview.predicted_range_km, 1),
            unit: 'km',
            sub: unc
              ? `±${fmtNum(unc.delta_range_km, 1)} km (${fmtNum(unc.relative_uncertainty_pct, 2)}% band)`
              : `at ${meta.initial_soc_pct}% initial SoC`,
            tone: 'green',
          },
          {
            label: 'Cycle Efficiency',
            value: fmtNum(overview.cycle_wh_per_km, 1),
            unit: 'Wh/km',
            sub: `${fmtNum(overview.cycle_distance_km, 2)} km · ${fmtNum(overview.cycle_net_kwh, 3)} kWh net`,
          },
          {
            label: 'Optimal Eco-Speed v*',
            value: fmtNum(overview.optimal_speed_kmh, 1),
            unit: 'km/h',
            sub: `${fmtNum(overview.max_steady_range_km, 0)} km full-charge steady`,
            tone: 'amber',
          },
          {
            label: '15% Reserve Threshold',
            value: fmtNum(overview.reserve_15_range_km, 0),
            unit: 'km',
            sub: res15Min !== null ? `${fmtNum(res15Min, 0)} min remaining drive` : 'Below reserve threshold',
          },
        ]}
      />

      <div className="grid grid-cols-1 lg:grid-cols-12 gap-5">
        <Panel className="lg:col-span-8">
          <PanelHeader
            title="Net Battery Power & Speed Profile"
            subtitle="Resampled 1s speed trajectory coupled with longitudinal drivetrain power draw"
            right={
              <div className="flex items-center gap-4 font-mono-num">
                <span className="text-[#09090B]">— Power (kW)</span>
                <span className="text-[#B45309]">-- Speed (km/h)</span>
              </div>
            }
          />
          <div className="h-[260px] w-full">
            <ResponsiveContainer width="100%" height="100%">
              <ComposedChart data={chartData} margin={{ top: 8, right: 8, left: -12, bottom: 0 }}>
                <defs>
                  <linearGradient id="powerAreaGrad" x1="0" y1="0" x2="0" y2="1">
                    <stop offset="0%" stopColor="#18181B" stopOpacity={0.14} />
                    <stop offset="100%" stopColor="#18181B" stopOpacity={0.01} />
                  </linearGradient>
                </defs>
                <CartesianGrid stroke="#F4F4F5" strokeDasharray="0" vertical={false} />
                <XAxis
                  dataKey="t"
                  tick={{ fontSize: 11, fill: '#63636B', fontFamily: 'JetBrains Mono, monospace' }}
                  tickFormatter={(v) => `${v}s`}
                  axisLine={{ stroke: '#E4E4E7' }}
                  tickLine={false}
                />
                <YAxis
                  yAxisId="power"
                  tick={{ fontSize: 11, fill: '#63636B', fontFamily: 'JetBrains Mono, monospace' }}
                  axisLine={false}
                  tickLine={false}
                />
                <YAxis
                  yAxisId="speed"
                  orientation="right"
                  tick={{ fontSize: 11, fill: '#B45309', fontFamily: 'JetBrains Mono, monospace' }}
                  axisLine={false}
                  tickLine={false}
                />
                <Tooltip contentStyle={CHART_TOOLTIP_STYLE} />
                <ReferenceLine yAxisId="power" y={0} stroke="#D4D4D8" />
                <Area
                  yAxisId="power"
                  type="monotone"
                  dataKey="powerKw"
                  name="Net Power (kW)"
                  stroke="#18181B"
                  strokeWidth={1.8}
                  fill="url(#powerAreaGrad)"
                  isAnimationActive={false}
                />
                <Line
                  yAxisId="speed"
                  type="monotone"
                  dataKey="speedKmh"
                  name="Speed (km/h)"
                  stroke="#D97706"
                  strokeWidth={1.5}
                  strokeDasharray="4 3"
                  dot={false}
                  isAnimationActive={false}
                />
              </ComposedChart>
            </ResponsiveContainer>
          </div>
        </Panel>

        <Panel className="lg:col-span-4 flex flex-col justify-between">
          <div>
            <PanelHeader
              title="Energy Attribution"
              subtitle="Component share of positive traction & auxiliary demand"
            />
            <div className="space-y-3.5 text-xs">
              {[
                { label: 'Aerodynamic Drag', pct: attr.aero_pct, kwh: attr.aero_kwh, color: '#18181B' },
                { label: 'Rolling Resistance', pct: attr.roll_pct, kwh: attr.roll_kwh, color: '#52525B' },
                { label: 'Acceleration / Inertia', pct: attr.inertia_pct, kwh: attr.inertia_kwh, color: '#A1A1AA' },
                {
                  label: `Auxiliary / AC (${meta.effective_ac_kw.toFixed(1)} kW)`,
                  pct: attr.ac_pct,
                  kwh: attr.ac_kwh,
                  color: '#D97706',
                },
              ].map((row) => (
                <div key={row.label}>
                  <div className="flex justify-between gap-2 mb-1">
                    <span className="text-[#52525B] truncate">{row.label}</span>
                    <span className="font-mono-num text-[#09090B] shrink-0">
                      {row.pct.toFixed(0)}%{' '}
                      <span className="text-[#63636B]">({row.kwh.toFixed(3)} kWh)</span>
                    </span>
                  </div>
                  <div className="h-1.5 bg-[#F4F4F5] overflow-hidden">
                    <div
                      className="h-full"
                      style={{ width: `${Math.min(100, Math.max(1, row.pct))}%`, backgroundColor: row.color }}
                    />
                  </div>
                </div>
              ))}

              <div className="pt-3 border-t border-[#E4E4E7]">
                <div className="flex justify-between">
                  <span className="text-[#15803D] font-medium">Regenerative Recovery</span>
                  <span className="font-mono-num text-[#15803D] font-medium">
                    +{overview.cycle_regen_kwh.toFixed(3)} kWh
                  </span>
                </div>
                <div className="text-[#63636B] mt-0.5 font-mono-num">
                  Peak capture {overview.peak_regen_kw.toFixed(1)} kW · {overview.braking_recovery_pct.toFixed(1)}%
                  braking recovery
                </div>
              </div>
            </div>
          </div>

          <div className="pt-3 mt-4 border-t border-[#E4E4E7] flex items-center justify-between text-xs">
            <span className="text-[#63636B]">Final Cycle SoC</span>
            <span className="font-mono-num text-[#09090B] font-medium">
              {meta.initial_soc_pct.toFixed(1)}% → {overview.final_soc_pct.toFixed(2)}%
            </span>
          </div>
        </Panel>
      </div>

      {/* Vehicle Physics Specification Table */}
      <Panel>
        <PanelHeader
          title="Active Vehicle & Simulation Parameters"
          subtitle="Physical parameters used across the numerical drivetrain and battery models"
          right={
            <span className="font-mono-num text-[#63636B]">
              Total pipeline {meta.elapsed_ms.toFixed(1)} ms
            </span>
          }
        />
        <div className="grid grid-cols-2 sm:grid-cols-4 lg:grid-cols-8 gap-3 text-xs">
          {[
            ['Battery', `${meta.profile.battery_capacity_kwh.toFixed(1)} kWh`],
            ['Curb Mass', `${meta.profile.mass_kg.toFixed(0)} kg`],
            ['Drag Cd', meta.profile.drag_coeff.toFixed(3)],
            ['Frontal Area', `${meta.profile.frontal_area_m2.toFixed(2)} m²`],
            ['Rolling Crr', meta.profile.rolling_resistance.toFixed(4)],
            ['Drive Eff.', `${(meta.profile.drive_efficiency * 100).toFixed(0)}%`],
            ['Regen Eff.', `${(meta.profile.regen_efficiency * 100).toFixed(0)}%`],
            ['Peak Traction', `${overview.peak_power_kw.toFixed(1)} kW`],
          ].map(([label, val]) => (
            <div key={label} className="bg-[#FAFAFA] border border-[#E4E4E7] rounded-[4px] p-2.5">
              <div className="text-[#63636B]">{label}</div>
              <div className="font-mono-num text-[#09090B] font-medium mt-1">{val}</div>
            </div>
          ))}
        </div>
      </Panel>
    </div>
  );
}
