import { useMemo } from 'react';
import {
  Area,
  AreaChart,
  CartesianGrid,
  ReferenceLine,
  ResponsiveContainer,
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

export function PowerPage({
  data,
  params,
  onPatchParams,
}: {
  data: SimulationResponse;
  params: SimulationParams;
  onPatchParams: (patch: Partial<SimulationParams>) => void;
}) {
  const { overview, power } = data;
  const primary = power.primary_integration;

  const seriesData = useMemo(() => {
    const n = power.t.length;
    const step = Math.max(1, Math.floor(n / 180));
    const rows = [];
    for (let i = 0; i < n; i += step) {
      rows.push({
        t: Number(power.t[i].toFixed(1)),
        aero: Number(power.p_aero_kw[i].toFixed(2)),
        roll: Number(power.p_roll_kw[i].toFixed(2)),
        inertia: Number(power.p_inertia_kw[i].toFixed(2)),
        regen: Number(power.p_regen_kw[i].toFixed(2)),
        net: Number(power.p_batt_kw[i].toFixed(2)),
      });
    }
    return rows;
  }, [power]);

  return (
    <div className="space-y-6">
      <PageHeader
        title="Powertrain Forces & Energy Integration"
        subtitle="Aerodynamic, rolling, inertial, regenerative, and auxiliary power integrated across four numerical quadrature rules."
      />

      <Panel className="py-3">
        <div className="flex flex-wrap items-center justify-between gap-4 text-xs">
          <div className="flex items-center gap-2">
            <span className="text-[#63636B]">Primary Quadrature</span>
            <SegmentedControl
              ariaLabel="Numerical integration rule"
              value={params.integration_method}
              onChange={(v) => onPatchParams({ integration_method: v })}
              options={[
                { value: 'trapezoidal', label: 'Trapezoidal' },
                { value: 'simpson_1_3', label: 'Simpson 1/3' },
                { value: 'simpson_3_8', label: 'Simpson 3/8' },
              ]}
            />
          </div>

          <div className="flex flex-wrap items-center gap-5">
            <label className="flex items-center gap-2 text-[#63636B]">
              <span>Headwind</span>
              <input
                type="range"
                min={-20}
                max={40}
                step={2}
                value={params.headwind_kmh}
                onChange={(e) => onPatchParams({ headwind_kmh: Number(e.target.value) })}
                className="studio-range w-20"
              />
              <span className="font-mono-num font-medium text-[#09090B] w-14">
                {params.headwind_kmh > 0 ? `+${params.headwind_kmh}` : params.headwind_kmh} km/h
              </span>
            </label>

            <label className="flex items-center gap-2 text-[#63636B]">
              <span>Grade</span>
              <input
                type="range"
                min={-8}
                max={8}
                step={0.5}
                value={params.road_grade_pct}
                onChange={(e) => onPatchParams({ road_grade_pct: Number(e.target.value) })}
                className="studio-range w-20"
              />
              <span className="font-mono-num font-medium text-[#09090B] w-11">
                {params.road_grade_pct > 0 ? `+${params.road_grade_pct.toFixed(1)}` : params.road_grade_pct.toFixed(1)}%
              </span>
            </label>
          </div>
        </div>
      </Panel>

      <KpiStrip
        items={[
          {
            label: 'Integrated Distance',
            value: fmtNum(primary.distance_km, 3),
            unit: 'km',
            sub: primary.label,
          },
          {
            label: 'Net Battery Energy',
            value: fmtNum(primary.net_energy_kwh, 4),
            unit: 'kWh',
            sub: `${fmtNum(primary.wh_per_km, 1)} Wh/km average`,
          },
          {
            label: 'Regenerative Energy',
            value: `+${fmtNum(primary.regen_energy_kwh, 4)}`,
            unit: 'kWh',
            sub: `${fmtNum(overview.braking_recovery_pct, 1)}% braking energy recovered`,
            tone: 'green',
          },
          {
            label: 'Peak Traction / Regen',
            value: fmtNum(overview.peak_power_kw, 1),
            unit: 'kW',
            sub: `Peak regen −${fmtNum(overview.peak_regen_kw, 1)} kW`,
            tone: 'amber',
          },
        ]}
      />

      <Panel>
        <PanelHeader
          title="Component Electrical & Mechanical Power (kW)"
          subtitle="Instantaneous drag, rolling resistance, regenerative charging, and net battery draw"
          right={
            <div className="flex flex-wrap items-center gap-3 font-mono-num">
              <span className="text-[#09090B]">— Net Battery</span>
              <span className="text-[#B45309]">— Aero Drag</span>
              <span className="text-[#63636B]">— Rolling</span>
              <span className="text-[#15803D]">— Regen</span>
            </div>
          }
        />
        <div className="h-[270px] w-full">
          <ResponsiveContainer width="100%" height="100%">
            <AreaChart data={seriesData} margin={{ top: 8, right: 8, left: -12, bottom: 0 }}>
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
              <Area
                type="monotone"
                dataKey="net"
                name="Net Battery (kW)"
                stroke="#18181B"
                fill="#18181B"
                fillOpacity={0.07}
                strokeWidth={1.8}
                isAnimationActive={false}
              />
              <Area
                type="monotone"
                dataKey="aero"
                name="Aero Drag (kW)"
                stroke="#D97706"
                fill="none"
                strokeWidth={1.4}
                isAnimationActive={false}
              />
              <Area
                type="monotone"
                dataKey="roll"
                name="Rolling Res. (kW)"
                stroke="#71717A"
                fill="none"
                strokeWidth={1.3}
                isAnimationActive={false}
              />
              <Area
                type="monotone"
                dataKey="regen"
                name="Regen Charging (kW)"
                stroke="#15803D"
                fill="#15803D"
                fillOpacity={0.12}
                strokeWidth={1.5}
                isAnimationActive={false}
              />
            </AreaChart>
          </ResponsiveContainer>
        </div>
      </Panel>

      <Panel>
        <PanelHeader
          title="Numerical Integration Benchmark"
          subtitle="Cross-verification of distance and battery energy across uniform and unequal-segment quadrature rules"
        />
        <div className="overflow-x-auto">
          <table className="w-full text-xs border-collapse">
            <thead>
              <tr className="border-b border-[#E4E4E7] text-[#63636B]">
                <th className="py-2.5 px-3 text-left font-medium">Method</th>
                <th className="py-2.5 px-3 text-right font-medium">Intervals</th>
                <th className="py-2.5 px-3 text-right font-medium">Distance (km)</th>
                <th className="py-2.5 px-3 text-right font-medium">Net Energy (kWh)</th>
                <th className="py-2.5 px-3 text-right font-medium">Regen (kWh)</th>
                <th className="py-2.5 px-3 text-right font-medium">Wh/km</th>
                <th className="py-2.5 px-3 text-right font-medium">Fallback</th>
              </tr>
            </thead>
            <tbody className="divide-y divide-[#F4F4F5] font-mono-num">
              {power.integration_comparison.map((row) => {
                const isPrimary = row.method === params.integration_method;
                return (
                  <tr key={row.method} className={isPrimary ? 'bg-[#FAFAFA]' : 'hover:bg-[#FAFAFA]'}>
                    <td className="py-2.5 px-3 font-sans font-medium text-[#09090B]">
                      {row.label}
                      {isPrimary ? <span className="ml-2 text-[11px] font-mono-num text-[#15803D]">Active</span> : null}
                    </td>
                    <td className="py-2.5 px-3 text-right text-[#52525B]">{row.num_intervals}</td>
                    <td className="py-2.5 px-3 text-right text-[#09090B]">{fmtNum(row.distance_km, 5)}</td>
                    <td className="py-2.5 px-3 text-right text-[#09090B]">{fmtNum(row.net_energy_kwh, 5)}</td>
                    <td className="py-2.5 px-3 text-right text-[#15803D]">{fmtNum(row.regen_energy_kwh, 5)}</td>
                    <td className="py-2.5 px-3 text-right text-[#09090B]">{fmtNum(row.wh_per_km, 2)}</td>
                    <td className="py-2.5 px-3 text-right text-[#63636B]">{row.fallback_used ? 'Composite' : 'Exact'}</td>
                  </tr>
                );
              })}
            </tbody>
          </table>
        </div>
      </Panel>
    </div>
  );
}
