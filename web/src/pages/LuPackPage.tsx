import { useEffect, useState } from 'react';
import { Bookmark } from 'lucide-react';
import { api, type CustomLUResponse, type LUPackResponse, type LUPackScenario } from '../lib/api';
import { cn, fmtNum, fmtSci } from '../lib/utils';
import {
  KpiStrip,
  PageHeader,
  Panel,
  PanelHeader,
  SegmentedControl,
  StudioButton,
} from '../components/StudioUI';

const DEFAULT_OCV = [4.18, 4.06, 3.94, 4.10, 4.15, 4.01, 4.12, 4.19];
const DEFAULT_RINT = [0.032, 0.04, 0.055, 0.036, 0.034, 0.042, 0.035, 0.031];

function MatrixTable({ matrix, label }: { matrix: number[][]; label: string }) {
  return (
    <div className="overflow-x-auto">
      <div className="text-xs text-[#63636B] mb-2">{label}</div>
      <table className="w-full text-xs font-mono-num border-collapse border border-[#E4E4E7]">
        <tbody>
          {matrix.map((row, r) => (
            <tr key={r} className="divide-x divide-[#F4F4F5] border-b border-[#F4F4F5]">
              {row.map((val, c) => (
                <td
                  key={c}
                  className={cn(
                    'py-1.5 px-2.5 text-right',
                    r === c ? 'bg-[#FAFAFA] font-medium text-[#09090B]' : 'text-[#52525B]',
                  )}
                >
                  {Math.abs(val) < 1e-12 ? '0.0000' : val.toFixed(4)}
                </td>
              ))}
            </tr>
          ))}
        </tbody>
      </table>
    </div>
  );
}

export function LuPackPage({
  activeProfileId,
  onNotify,
}: {
  activeProfileId: number | null;
  onNotify: (msg: string) => void;
}) {
  const [mode, setMode] = useState<'pack' | 'custom'>('pack');
  const [scenarios, setScenarios] = useState<LUPackScenario[]>([]);
  const [numCells, setNumCells] = useState(4);
  const [method, setMethod] = useState<'doolittle' | 'crout'>('doolittle');
  const [voltages, setVoltages] = useState<number[]>(DEFAULT_OCV.slice(0, 4));
  const [rInt, setRInt] = useState<number[]>(DEFAULT_RINT.slice(0, 4));
  const [rBal, setRBal] = useState<number[]>([2.0, 2.0, 2.0]);
  const [packLabel, setPackLabel] = useState('4-Cell Imbalanced Aging Pack');
  const [matrixTab, setMatrixTab] = useState<'G' | 'L' | 'U' | 'inv'>('G');
  const [packResult, setPackResult] = useState<LUPackResponse | null>(null);
  const [packError, setPackError] = useState<string | null>(null);

  // Custom n x n matrix solver state
  const [customMethod, setCustomMethod] = useState<
    'doolittle' | 'crout' | 'doolittle_pivoted' | 'crout_pivoted'
  >('doolittle_pivoted');
  const [customMatrixText, setCustomMatrixText] = useState('0, 2, 1\n1, -2, -3\n-1, 1, 2');
  const [customBText, setCustomBText] = useState('-8, 0, 3');
  const [customResult, setCustomResult] = useState<CustomLUResponse | null>(null);
  const [customError, setCustomError] = useState<string | null>(null);

  useEffect(() => {
    api
      .getLUScenarios()
      .then((res) => setScenarios(res.scenarios))
      .catch(() => {});
  }, []);

  useEffect(() => {
    setPackError(null);
    api
      .solveLUPack({
        cell_voltages_v: voltages,
        internal_resistances_ohm: rInt,
        balancing_resistances_ohm: rBal,
        method,
        label: packLabel,
      })
      .then(setPackResult)
      .catch((err) => setPackError(err instanceof Error ? err.message : 'LU solve failed.'));
  }, [voltages, rInt, rBal, method, packLabel]);

  const changeCellCount = (n: number) => {
    setNumCells(n);
    setVoltages((prev) => Array.from({ length: n }, (_, i) => prev[i] ?? DEFAULT_OCV[i] ?? 4.05));
    setRInt((prev) => Array.from({ length: n }, (_, i) => prev[i] ?? DEFAULT_RINT[i] ?? 0.035));
    setRBal((prev) => Array.from({ length: n - 1 }, (_, i) => prev[i] ?? 2.0));
    setPackLabel(`${n}-Cell EV Balancing Module`);
  };

  const applyScenario = (sc: LUPackScenario) => {
    setNumCells(sc.cell_voltages_v.length);
    setVoltages([...sc.cell_voltages_v]);
    setRInt([...sc.internal_resistances_ohm]);
    setRBal([...sc.balancing_resistances_ohm]);
    setPackLabel(sc.label);
  };

  const handleSavePack = async () => {
    try {
      await api.savePack({
        profile_id: activeProfileId,
        pack_name: packLabel,
        cell_voltages_v: voltages,
        internal_resistances_ohm: rInt,
        balancing_resistances_ohm: rBal,
        lu_method: method,
      });
      onNotify(`Saved "${packLabel}" to battery pack history.`);
    } catch (err) {
      onNotify(err instanceof Error ? err.message : 'Unable to save battery pack.');
    }
  };

  const solveCustom = async () => {
    setCustomError(null);
    try {
      const mat = customMatrixText
        .trim()
        .split('\n')
        .map((line) => line.split(/[,\s]+/).filter(Boolean).map(Number));
      const vec = customBText
        .trim()
        .split(/[,\s]+/)
        .filter(Boolean)
        .map(Number);
      const res = await api.solveLUCustom({
        matrix_a: mat,
        vector_b: vec,
        method: customMethod,
      });
      setCustomResult(res);
    } catch (err) {
      setCustomResult(null);
      setCustomError(err instanceof Error ? err.message : 'Custom LU solve failed.');
    }
  };

  useEffect(() => {
    if (mode === 'custom' && !customResult && !customError) {
      solveCustom();
    }
  }, [mode]);

  return (
    <div className="space-y-6">
      <PageHeader
        title="Multi-Cell Battery Pack Balancing Solver"
        subtitle="Kirchhoff nodal conductance network G·V = I solved via from-scratch Doolittle and Crout LU factorization."
        action={
          <SegmentedControl
            ariaLabel="LU solver mode"
            value={mode}
            onChange={setMode}
            options={[
              { value: 'pack', label: 'EV Balancing Pack' },
              { value: 'custom', label: 'Custom Ax = b' },
            ]}
          />
        }
      />

      {mode === 'pack' ? (
        <>
          <Panel className="py-3.5 space-y-3">
            <div className="flex flex-wrap items-center justify-between gap-3 text-xs">
              <div className="flex flex-wrap items-center gap-4">
                <label className="flex items-center gap-2 text-[#63636B]">
                  <span>Pack Cells</span>
                  <input
                    type="range"
                    min={2}
                    max={8}
                    step={1}
                    value={numCells}
                    onChange={(e) => changeCellCount(Number(e.target.value))}
                    className="studio-range w-24"
                  />
                  <span className="font-mono-num font-semibold text-[#09090B] w-14">{numCells} cells</span>
                </label>

                <SegmentedControl
                  ariaLabel="LU factorization method"
                  value={method}
                  onChange={setMethod}
                  options={[
                    { value: 'doolittle', label: 'Doolittle (L_ii = 1)' },
                    { value: 'crout', label: 'Crout (U_ii = 1)' },
                  ]}
                />
              </div>

              <StudioButton variant="outline" onClick={handleSavePack}>
                <Bookmark className="w-3.5 h-3.5" />
                <span>Save Pack</span>
              </StudioButton>
            </div>

            {scenarios.length > 0 ? (
              <div className="flex flex-wrap items-center gap-1.5 pt-2 border-t border-[#F4F4F5]">
                <span className="text-[11px] text-[#63636B] mr-1">Presets:</span>
                {scenarios.map((sc) => (
                  <button
                    key={sc.id}
                    type="button"
                    onClick={() => applyScenario(sc)}
                    className="px-2 py-1 rounded-[4px] border border-[#E4E4E7] bg-[#FAFAFA] hover:bg-[#F4F4F5] text-[11px] text-[#09090B] cursor-pointer transition-colors"
                  >
                    {sc.label}
                  </button>
                ))}
              </div>
            ) : null}
          </Panel>

          {packError ? (
            <div className="p-3 rounded-[4px] bg-[#FEF2F2] border border-[#FECACA] text-xs text-[#B91C1C]">
              {packError}
            </div>
          ) : null}

          {packResult ? (
            <>
              <KpiStrip
                items={[
                  {
                    label: 'Residual ||G·V − I||∞',
                    value: fmtSci(packResult.lu.residual_norm, 2),
                    sub: 'Target tolerance < 1e-10',
                    tone: 'green',
                  },
                  {
                    label: 'Matrix Conditioning',
                    value: packResult.is_diagonally_dominant ? 'SDD' : 'Check',
                    sub: `det(G) = ${fmtSci(packResult.lu.determinant, 2)}`,
                    tone: packResult.is_diagonally_dominant ? 'green' : 'amber',
                  },
                  {
                    label: 'Total Thermal Loss',
                    value: fmtNum(packResult.total_thermal_loss_w * 1000, 1),
                    unit: 'mW',
                    sub: `OCV spread ${(packResult.ocv_spread_v * 1000).toFixed(0)} mV`,
                    tone: 'amber',
                  },
                  {
                    label: 'Doolittle vs Crout Δ',
                    value: fmtSci(packResult.cross_method_max_diff_v, 2),
                    unit: 'V',
                    sub: `KCL ΣI = ${fmtSci(packResult.kcl_sum_cell_currents_a, 1)} A`,
                    tone: 'green',
                  },
                ]}
              />

              {/* Solved Cell Grid + Inline OCV Controls */}
              <div className="grid grid-cols-2 sm:grid-cols-4 gap-3">
                {packResult.node_voltages_v.map((vn, i) => {
                  const ocv = voltages[i];
                  const pct = Math.max(5, Math.min(100, ((ocv - 3.5) / 0.75) * 100));
                  const isLow = ocv < 4.0;
                  return (
                    <div key={i} className="bg-white border border-[#E4E4E7] rounded-[4px] p-3.5">
                      <div className="flex items-center justify-between text-xs">
                        <span className="text-[#63636B]">Cell {i + 1}</span>
                        <span className={cn('font-mono-num', isLow ? 'text-[#B45309]' : 'text-[#15803D]')}>
                          {isLow ? 'LOW' : 'NOM'}
                        </span>
                      </div>
                      <div className="text-xl font-mono-num text-[#09090B] mt-1">
                        {vn.toFixed(4)} <span className="text-xs text-[#63636B]">V</span>
                      </div>
                      <div className="text-[11px] font-mono-num text-[#63636B] mt-0.5">
                        I_cell {(packResult.cell_currents_a[i] * 1000).toFixed(1)} mA · R_i {rInt[i].toFixed(3)} Ω
                      </div>
                      <div className="h-1.5 bg-[#F4F4F5] mt-2.5 overflow-hidden">
                        <div
                          className={cn('h-full', isLow ? 'bg-[#D97706]' : 'bg-[#18181B]')}
                          style={{ width: `${pct.toFixed(0)}%` }}
                        />
                      </div>
                      <label className="mt-2.5 flex items-center justify-between gap-2 text-[11px] text-[#63636B]">
                        <span>OCV</span>
                        <input
                          type="range"
                          min={3.5}
                          max={4.25}
                          step={0.01}
                          value={ocv}
                          onChange={(e) => {
                            const next = [...voltages];
                            next[i] = Number(e.target.value);
                            setVoltages(next);
                          }}
                          className="studio-range flex-1"
                        />
                        <span className="font-mono-num text-[#09090B] w-10 text-right">{ocv.toFixed(2)}V</span>
                      </label>
                    </div>
                  );
                })}
              </div>

              {/* Inter-Cell Balancing Currents + Matrix Inspector */}
              <div className="grid grid-cols-1 lg:grid-cols-12 gap-5">
                <Panel className="lg:col-span-5">
                  <PanelHeader
                    title="Inter-Cell Balancing Links"
                    subtitle="Current flowing through passive balancing resistors R_b"
                  />
                  <div className="overflow-x-auto">
                    <table className="w-full text-xs font-mono-num border-collapse">
                      <thead>
                        <tr className="border-b border-[#E4E4E7] text-[#63636B]">
                          <th className="py-2 px-2 text-left font-medium">Link</th>
                          <th className="py-2 px-2 text-right font-medium">R_b (Ω)</th>
                          <th className="py-2 px-2 text-right font-medium">Current (mA)</th>
                          <th className="py-2 px-2 text-right font-medium">Loss (mW)</th>
                        </tr>
                      </thead>
                      <tbody className="divide-y divide-[#F4F4F5]">
                        {packResult.balancing_currents_a.map((ib, idx) => (
                          <tr key={idx} className="hover:bg-[#FAFAFA]">
                            <td className="py-2 px-2 font-sans font-medium text-[#09090B]">
                              Cell {idx + 1} ↔ {idx + 2}
                            </td>
                            <td className="py-2 px-2 text-right">
                              <input
                                type="number"
                                min={0.2}
                                max={50}
                                step={0.5}
                                value={rBal[idx]}
                                onChange={(e) => {
                                  const next = [...rBal];
                                  next[idx] = Math.max(0.2, Number(e.target.value) || 2.0);
                                  setRBal(next);
                                }}
                                aria-label={`Balancing resistor link ${idx + 1}`}
                                className="w-16 px-1.5 py-0.5 text-right border border-[#E4E4E7] rounded-[3px] bg-white text-[#09090B]"
                              />
                            </td>
                            <td className="py-2 px-2 text-right text-[#09090B]">{(ib * 1000).toFixed(2)}</td>
                            <td className="py-2 px-2 text-right text-[#B45309]">
                              {(packResult.balancing_power_w[idx] * 1000).toFixed(2)}
                            </td>
                          </tr>
                        ))}
                      </tbody>
                    </table>
                  </div>
                </Panel>

                <Panel className="lg:col-span-7">
                  <PanelHeader
                    title="LU Factorization Matrix Inspector"
                    subtitle={`||A − L·U||∞ = ${fmtSci(packResult.lu.lu_error_norm, 2)} · ||A·A⁻¹ − I||∞ = ${fmtSci(packResult.lu.inverse_error_norm, 2)}`}
                    right={
                      <SegmentedControl
                        ariaLabel="Matrix view"
                        value={matrixTab}
                        onChange={setMatrixTab}
                        options={[
                          { value: 'G', label: 'G' },
                          { value: 'L', label: 'L' },
                          { value: 'U', label: 'U' },
                          { value: 'inv', label: 'G⁻¹' },
                        ]}
                      />
                    }
                  />
                  {matrixTab === 'G' ? <MatrixTable matrix={packResult.conductance_matrix_g} label="Conductance Matrix G (Siemens)" /> : null}
                  {matrixTab === 'L' ? <MatrixTable matrix={packResult.lu.L} label="Lower Triangular Factor L" /> : null}
                  {matrixTab === 'U' ? <MatrixTable matrix={packResult.lu.U} label="Upper Triangular Factor U" /> : null}
                  {matrixTab === 'inv' && packResult.lu.A_inv ? (
                    <MatrixTable matrix={packResult.lu.A_inv} label="Inverse Matrix G⁻¹ (Resistance Sensitivity)" />
                  ) : null}
                </Panel>
              </div>
            </>
          ) : null}
        </>
      ) : (
        <div className="grid grid-cols-1 lg:grid-cols-12 gap-5">
          <Panel className="lg:col-span-5 space-y-4 text-xs">
            <PanelHeader title="Custom Linear System Input" subtitle="Enter comma-separated rows for square A (2×2 to 8×8) and vector b" />

            <div className="flex flex-wrap gap-1.5">
              <button
                type="button"
                onClick={() => {
                  setCustomMatrixText('0, 2, 1\n1, -2, -3\n-1, 1, 2');
                  setCustomBText('-8, 0, 3');
                  setCustomMethod('doolittle_pivoted');
                }}
                className="px-2 py-1 rounded-[4px] border border-[#E4E4E7] bg-[#FAFAFA] hover:bg-[#F4F4F5] cursor-pointer"
              >
                Zero-Pivot Demo (PA = LU)
              </button>
              <button
                type="button"
                onClick={() => {
                  setCustomMatrixText('1, 2, 3\n2, 4, 6\n1, 1, 1');
                  setCustomBText('6, 12, 3');
                }}
                className="px-2 py-1 rounded-[4px] border border-[#E4E4E7] bg-[#FAFAFA] hover:bg-[#F4F4F5] cursor-pointer"
              >
                Singular Matrix Demo
              </button>
            </div>

            <label className="block">
              <span className="block text-[#52525B] mb-1">Matrix A (one row per line)</span>
              <textarea
                rows={4}
                value={customMatrixText}
                onChange={(e) => setCustomMatrixText(e.target.value)}
                className="w-full p-2.5 border border-[#E4E4E7] rounded-[4px] font-mono-num text-[#09090B] bg-white focus:border-[#09090B] outline-none"
              />
            </label>

            <label className="block">
              <span className="block text-[#52525B] mb-1">Right-Hand Side Vector b</span>
              <input
                type="text"
                value={customBText}
                onChange={(e) => setCustomBText(e.target.value)}
                className="w-full px-2.5 py-2 border border-[#E4E4E7] rounded-[4px] font-mono-num text-[#09090B] bg-white focus:border-[#09090B] outline-none"
              />
            </label>

            <div>
              <span className="block text-[#52525B] mb-1.5">Solver Variant</span>
              <SegmentedControl
                ariaLabel="Custom LU variant"
                value={customMethod}
                onChange={setCustomMethod}
                options={[
                  { value: 'doolittle_pivoted', label: 'PA = LU' },
                  { value: 'doolittle', label: 'Doolittle' },
                  { value: 'crout', label: 'Crout' },
                ]}
              />
            </div>

            <StudioButton variant="solid" onClick={solveCustom} className="w-full">
              Solve Linear System
            </StudioButton>
          </Panel>

          <Panel className="lg:col-span-7 space-y-4">
            <PanelHeader title="Factorization & Solution Output" subtitle="Exact solution vector x, determinant, inverse, and residual verification" />
            {customError ? (
              <div className="p-3 rounded-[4px] bg-[#FEF2F2] border border-[#FECACA] text-xs text-[#B91C1C] font-mono-num">
                {customError}
              </div>
            ) : customResult ? (
              <div className="space-y-4">
                <KpiStrip
                  items={[
                    {
                      label: 'Solution Vector x',
                      value: `[${customResult.x.map((v) => v.toFixed(3)).join(', ')}]`,
                      sub: customResult.method,
                    },
                    {
                      label: 'Determinant det(A)',
                      value: fmtNum(customResult.determinant, 4),
                      sub: customResult.permutation ? `P = [${customResult.permutation.join(', ')}]` : 'No pivoting',
                    },
                    {
                      label: 'Residual ||Ax − b||∞',
                      value: fmtSci(customResult.residual_norm, 2),
                      sub: 'Verified exact',
                      tone: 'green',
                    },
                  ]}
                />
                <div className="grid grid-cols-1 md:grid-cols-2 gap-4">
                  <MatrixTable matrix={customResult.L} label="L Factor" />
                  <MatrixTable matrix={customResult.U} label="U Factor" />
                </div>
              </div>
            ) : null}
          </Panel>
        </div>
      )}
    </div>
  );
}
