import {
  Area,
  AreaChart,
  CartesianGrid,
  Line,
  LineChart,
  ReferenceLine,
  ResponsiveContainer,
  Tooltip,
  XAxis,
  YAxis,
} from 'recharts';
import type { SimulationParams, SimulationResponse } from '../lib/api';
import { fmtNum, fmtSci } from '../lib/utils';
import { CHART_TOOLTIP_STYLE, KpiStrip, PageHeader, Panel, PanelHeader } from '../components/StudioUI';

export function OptimizerPage({
  data,
  params,
  onPatchParams,
}: {
  data: SimulationResponse;
  params: SimulationParams;
  onPatchParams: (patch: Partial<SimulationParams>) => void;
}) {
  const { meta, optimization } = data;

  return (
    <div className="space-y-6">
      <PageHeader
        title="Eco-Cruising Speed Optimization"
        subtitle="Derivative-free Golden Section Search minimizing steady-state Wh/km, cross-verified analytically via SymPy Extreme Value Theorem."
      />

      <Panel className="py-3">
        <div className="flex flex-wrap items-center justify-between gap-4 text-xs">
          <div className="flex flex-wrap items-center gap-5">
            <label className="flex items-center gap-2 text-[#63636B]">
              <span>Min Speed</span>
              <input
                type="range"
                min={10}
                max={60}
                step={5}
                value={params.opt_v_min_kmh}
                onChange={(e) => onPatchParams({ opt_v_min_kmh: Number(e.target.value) })}
                className="studio-range w-20"
              />
              <span className="font-mono-num font-medium text-[#09090B] w-14">{params.opt_v_min_kmh} km/h</span>
            </label>

            <label className="flex items-center gap-2 text-[#63636B]">
              <span>Max Speed</span>
              <input
                type="range"
                min={90}
                max={200}
                step={10}
                value={params.opt_v_max_kmh}
                onChange={(e) => onPatchParams({ opt_v_max_kmh: Number(e.target.value) })}
                className="studio-range w-20"
              />
              <span className="font-mono-num font-medium text-[#09090B] w-16">{params.opt_v_max_kmh} km/h</span>
            </label>
          </div>

          <label className="inline-flex items-center gap-2 cursor-pointer select-none text-[#09090B]">
            <input
              type="checkbox"
              checked={params.include_sensitivity}
              onChange={(e) => onPatchParams({ include_sensitivity: e.target.checked })}
              className="accent-[#09090B] cursor-pointer"
            />
            <span>Run AC / Headwind / Payload Sensitivity Sweeps</span>
          </label>
        </div>
      </Panel>

      <KpiStrip
        items={[
          {
            label: 'Optimal Cruising Speed v*',
            value: fmtNum(optimization.optimal_speed_kmh, 2),
            unit: 'km/h',
            sub: `${optimization.iterations} Golden Section steps`,
            tone: 'amber',
          },
          {
            label: 'Minimum Consumption',
            value: fmtNum(optimization.min_wh_per_km, 2),
            unit: 'Wh/km',
            sub: `at AC = ${meta.effective_ac_kw.toFixed(1)} kW`,
          },
          {
            label: 'Max Steady-State Range',
            value: fmtNum(optimization.max_range_km, 1),
            unit: 'km',
            sub: `100% of ${meta.profile.battery_capacity_kwh.toFixed(1)} kWh pack`,
            tone: 'green',
          },
          {
            label: 'Analytical EVT Δv*',
            value: fmtSci(optimization.abs_diff_vs_evt_kmh, 2),
            unit: 'km/h',
            sub: 'SymPy exact derivative check',
            tone: 'green',
          },
        ]}
      />

      <div className="grid grid-cols-1 lg:grid-cols-12 gap-5">
        <Panel className="lg:col-span-7">
          <PanelHeader
            title="Steady-State Consumption Curve E(v)"
            subtitle="Balances auxiliary cabin baseline (dominant at low speed) against cubic aerodynamic drag (dominant at high speed)"
            right={
              <span className="font-mono-num text-[#B45309]">
                v* = {optimization.optimal_speed_kmh.toFixed(1)} km/h
              </span>
            }
          />
          <div className="h-[250px] w-full">
            <ResponsiveContainer width="100%" height="100%">
              <AreaChart data={optimization.curve} margin={{ top: 8, right: 12, left: -8, bottom: 0 }}>
                <defs>
                  <linearGradient id="optWhGrad" x1="0" y1="0" x2="0" y2="1">
                    <stop offset="0%" stopColor="#18181B" stopOpacity={0.14} />
                    <stop offset="100%" stopColor="#18181B" stopOpacity={0.01} />
                  </linearGradient>
                </defs>
                <CartesianGrid stroke="#F4F4F5" vertical={false} />
                <XAxis
                  dataKey="speed_kmh"
                  type="number"
                  domain={[params.opt_v_min_kmh, params.opt_v_max_kmh]}
                  tick={{ fontSize: 11, fill: '#63636B', fontFamily: 'JetBrains Mono, monospace' }}
                  tickFormatter={(v) => `${Math.round(v)}`}
                  axisLine={{ stroke: '#E4E4E7' }}
                  tickLine={false}
                />
                <YAxis
                  tick={{ fontSize: 11, fill: '#63636B', fontFamily: 'JetBrains Mono, monospace' }}
                  axisLine={false}
                  tickLine={false}
                />
                <Tooltip
                  contentStyle={CHART_TOOLTIP_STYLE}
                  formatter={(val: number) => `${val.toFixed(2)} Wh/km`}
                  labelFormatter={(l) => `${Number(l).toFixed(1)} km/h`}
                />
                <ReferenceLine x={optimization.optimal_speed_kmh} stroke="#D97706" strokeDasharray="3 3" strokeWidth={1.5} />
                <Area
                  type="monotone"
                  dataKey="wh_per_km"
                  name="Consumption"
                  stroke="#18181B"
                  strokeWidth={2}
                  fill="url(#optWhGrad)"
                  isAnimationActive={false}
                />
              </AreaChart>
            </ResponsiveContainer>
          </div>
        </Panel>

        <Panel className="lg:col-span-5">
          <PanelHeader
            title="Full-Charge Cruising Range R(v)"
            subtitle="Maximum constant-speed range as a function of cruising velocity"
            right={
              <span className="font-mono-num text-[#15803D]">
                Peak {optimization.max_range_km.toFixed(0)} km
              </span>
            }
          />
          <div className="h-[250px] w-full">
            <ResponsiveContainer width="100%" height="100%">
              <LineChart data={optimization.curve} margin={{ top: 8, right: 12, left: -8, bottom: 0 }}>
                <CartesianGrid stroke="#F4F4F5" vertical={false} />
                <XAxis
                  dataKey="speed_kmh"
                  type="number"
                  domain={[params.opt_v_min_kmh, params.opt_v_max_kmh]}
                  tick={{ fontSize: 11, fill: '#63636B', fontFamily: 'JetBrains Mono, monospace' }}
                  tickFormatter={(v) => `${Math.round(v)}`}
                  axisLine={{ stroke: '#E4E4E7' }}
                  tickLine={false}
                />
                <YAxis
                  tick={{ fontSize: 11, fill: '#63636B', fontFamily: 'JetBrains Mono, monospace' }}
                  axisLine={false}
                  tickLine={false}
                />
                <Tooltip
                  contentStyle={CHART_TOOLTIP_STYLE}
                  formatter={(val: number) => `${val.toFixed(1)} km`}
                  labelFormatter={(l) => `${Number(l).toFixed(1)} km/h`}
                />
                <ReferenceLine x={optimization.optimal_speed_kmh} stroke="#D97706" strokeDasharray="3 3" strokeWidth={1.5} />
                <Line
                  type="monotone"
                  dataKey="range_km"
                  name="Range"
                  stroke="#15803D"
                  strokeWidth={2}
                  dot={false}
                  isAnimationActive={false}
                />
              </LineChart>
            </ResponsiveContainer>
          </div>
        </Panel>
      </div>

      {/* Multi-Parameter Sensitivity Sweeps */}
      {optimization.sensitivity ? (
        <div className="grid grid-cols-1 lg:grid-cols-3 gap-5">
          <Panel>
            <PanelHeader title="AC Load Sensitivity" subtitle="0.0 to 4.0 kW auxiliary power" />
            <div className="h-[180px]">
              <ResponsiveContainer width="100%" height="100%">
                <LineChart data={optimization.sensitivity.ac} margin={{ top: 6, right: 8, left: -16, bottom: 0 }}>
                  <CartesianGrid stroke="#F4F4F5" vertical={false} />
                  <XAxis dataKey="ac_power_kw" tick={{ fontSize: 11, fill: '#63636B', fontFamily: 'JetBrains Mono' }} tickFormatter={(v) => `${v}kW`} />
                  <YAxis tick={{ fontSize: 11, fill: '#63636B', fontFamily: 'JetBrains Mono' }} />
                  <Tooltip contentStyle={CHART_TOOLTIP_STYLE} />
                  <Line type="monotone" dataKey="optimal_speed_kmh" name="v* (km/h)" stroke="#D97706" strokeWidth={2} dot={{ r: 2.5 }} isAnimationActive={false} />
                </LineChart>
              </ResponsiveContainer>
            </div>
          </Panel>

          <Panel>
            <PanelHeader title="Headwind Sensitivity" subtitle="0 to 40 km/h opposing wind" />
            <div className="h-[180px]">
              <ResponsiveContainer width="100%" height="100%">
                <LineChart data={optimization.sensitivity.headwind} margin={{ top: 6, right: 8, left: -16, bottom: 0 }}>
                  <CartesianGrid stroke="#F4F4F5" vertical={false} />
                  <XAxis dataKey="headwind_kmh" tick={{ fontSize: 11, fill: '#63636B', fontFamily: 'JetBrains Mono' }} tickFormatter={(v) => `${v}`} />
                  <YAxis tick={{ fontSize: 11, fill: '#63636B', fontFamily: 'JetBrains Mono' }} />
                  <Tooltip contentStyle={CHART_TOOLTIP_STYLE} />
                  <Line type="monotone" dataKey="max_range_km" name="Max Range (km)" stroke="#18181B" strokeWidth={2} dot={{ r: 2.5 }} isAnimationActive={false} />
                </LineChart>
              </ResponsiveContainer>
            </div>
          </Panel>

          <Panel>
            <PanelHeader title="Payload Mass Sensitivity" subtitle="+0 to +400 kg cabin/cargo" />
            <div className="h-[180px]">
              <ResponsiveContainer width="100%" height="100%">
                <LineChart data={optimization.sensitivity.payload} margin={{ top: 6, right: 8, left: -16, bottom: 0 }}>
                  <CartesianGrid stroke="#F4F4F5" vertical={false} />
                  <XAxis dataKey="payload_kg" tick={{ fontSize: 11, fill: '#63636B', fontFamily: 'JetBrains Mono' }} tickFormatter={(v) => `+${v}`} />
                  <YAxis tick={{ fontSize: 11, fill: '#63636B', fontFamily: 'JetBrains Mono' }} />
                  <Tooltip contentStyle={CHART_TOOLTIP_STYLE} />
                  <Line type="monotone" dataKey="max_range_km" name="Max Range (km)" stroke="#15803D" strokeWidth={2} dot={{ r: 2.5 }} isAnimationActive={false} />
                </LineChart>
              </ResponsiveContainer>
            </div>
          </Panel>
        </div>
      ) : null}

      {/* Golden Section Iteration Log */}
      <Panel>
        <PanelHeader
          title="Golden Section Bracket-Shrinking Log"
          subtitle="Interval reduction ratio 1/φ ≈ 0.618034 per iteration until bracket width ≤ 1e-5 km/h"
        />
        <div className="max-h-[260px] overflow-y-auto overflow-x-auto">
          <table className="w-full text-xs font-mono-num border-collapse">
            <thead className="sticky top-0 bg-white border-b border-[#E4E4E7] text-[#63636B]">
              <tr>
                <th className="py-2 px-3 text-left font-medium">k</th>
                <th className="py-2 px-3 text-right font-medium">a (km/h)</th>
                <th className="py-2 px-3 text-right font-medium">b (km/h)</th>
                <th className="py-2 px-3 text-right font-medium">x₁</th>
                <th className="py-2 px-3 text-right font-medium">x₂</th>
                <th className="py-2 px-3 text-right font-medium">E(x₁)</th>
                <th className="py-2 px-3 text-right font-medium">E(x₂)</th>
                <th className="py-2 px-3 text-right font-medium">Width</th>
              </tr>
            </thead>
            <tbody className="divide-y divide-[#F4F4F5]">
              {optimization.history.slice(0, 25).map((h, i) => (
                <tr key={i} className="hover:bg-[#FAFAFA]">
                  <td className="py-1.5 px-3 text-[#63636B]">{h.k}</td>
                  <td className="py-1.5 px-3 text-right text-[#09090B]">{fmtNum(h.a, 4)}</td>
                  <td className="py-1.5 px-3 text-right text-[#09090B]">{fmtNum(h.b, 4)}</td>
                  <td className="py-1.5 px-3 text-right text-[#52525B]">{fmtNum(h.x1, 4)}</td>
                  <td className="py-1.5 px-3 text-right text-[#52525B]">{fmtNum(h.x2, 4)}</td>
                  <td className="py-1.5 px-3 text-right text-[#09090B]">{fmtNum(h.f1, 3)}</td>
                  <td className="py-1.5 px-3 text-right text-[#09090B]">{fmtNum(h.f2, 3)}</td>
                  <td className="py-1.5 px-3 text-right text-[#15803D]">{fmtSci(h.width, 2)}</td>
                </tr>
              ))}
            </tbody>
          </table>
        </div>
      </Panel>
    </div>
  );
}
