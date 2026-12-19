import { Upload } from 'lucide-react';
import type { DatasetItem, SimulationParams } from '../lib/api';
import { cn } from '../lib/utils';

interface ControlStripProps {
  datasets: DatasetItem[];
  params: SimulationParams;
  onPatchParams: (patch: Partial<SimulationParams>) => void;
  onOpenUpload: () => void;
  rawPointCount?: number;
  durationSec?: number;
  elapsedMs?: number;
  loading?: boolean;
}

export function ControlStrip({
  datasets,
  params,
  onPatchParams,
  onOpenUpload,
  rawPointCount,
  durationSec,
  elapsedMs,
  loading,
}: ControlStripProps) {
  return (
    <div className="flex flex-wrap items-center justify-between gap-x-4 gap-y-2.5 pb-3.5 border-b border-[#E4E4E7] text-xs">
      <div className="flex flex-wrap items-center gap-x-4 gap-y-2">
        {/* Drive Cycle Selector + CSV Upload */}
        <div className="flex items-center gap-2">
          <span className="text-[#63636B]">Cycle</span>
          <div className="inline-flex items-center gap-0.5 bg-[#F4F4F5] p-[2px] rounded-[5px] max-w-full overflow-x-auto no-scrollbar">
            {datasets.map((ds) => {
              const active = ds.id === params.dataset_id;
              return (
                <button
                  key={ds.id}
                  type="button"
                  onClick={() => onPatchParams({ dataset_id: ds.id })}
                  className={cn(
                    'px-2 py-0.5 rounded-[4px] text-xs transition-colors cursor-pointer whitespace-nowrap',
                    active
                      ? 'bg-white text-[#09090B] font-medium shadow-[0_1px_2px_rgba(0,0,0,0.05)]'
                      : 'text-[#63636B] hover:text-[#09090B]',
                  )}
                >
                  {ds.short_label}
                </button>
              );
            })}
          </div>
          <button
            type="button"
            onClick={onOpenUpload}
            title="Upload custom irregular drive-cycle CSV"
            className="inline-flex items-center gap-1 px-2 py-1 rounded-[5px] border border-[#E4E4E7] bg-white hover:bg-[#F4F4F5] text-[#52525B] hover:text-[#09090B] transition-colors cursor-pointer"
          >
            <Upload className="w-3 h-3" aria-hidden="true" />
            <span className="hidden sm:inline">CSV</span>
          </button>
        </div>

        {/* Initial SoC */}
        <label className="flex items-center gap-2 text-[#63636B]">
          <span>SoC</span>
          <input
            type="range"
            min={20}
            max={100}
            step={1}
            value={params.initial_soc_pct}
            onChange={(e) => onPatchParams({ initial_soc_pct: Number(e.target.value) })}
            className="studio-range w-16"
          />
          <span className="font-mono-num font-medium text-[#09090B] w-8">{params.initial_soc_pct}%</span>
        </label>

        {/* AC Load */}
        <label className="flex items-center gap-2 text-[#63636B]">
          <span>AC</span>
          <input
            type="range"
            min={0}
            max={4}
            step={0.1}
            value={params.ac_power_kw}
            onChange={(e) => onPatchParams({ ac_power_kw: Number(e.target.value) })}
            className="studio-range w-16"
          />
          <span className="font-mono-num font-medium text-[#09090B] w-11">
            {params.ac_power_kw.toFixed(1)} kW
          </span>
        </label>

        {/* Payload */}
        <label className="hidden md:flex items-center gap-2 text-[#63636B]">
          <span>Payload</span>
          <input
            type="range"
            min={0}
            max={400}
            step={25}
            value={params.payload_kg}
            onChange={(e) => onPatchParams({ payload_kg: Number(e.target.value) })}
            className="studio-range w-16"
          />
          <span className="font-mono-num font-medium text-[#09090B] w-12">+{params.payload_kg} kg</span>
        </label>
      </div>

      {/* Telemetry Metadata */}
      <div className="flex items-center gap-2 font-mono-num text-[#63636B]">
        {rawPointCount !== undefined && durationSec !== undefined ? (
          <>
            <span>
              {rawPointCount} pts · {durationSec.toFixed(0)}s
            </span>
            <span className="text-[#D4D4D8]">·</span>
          </>
        ) : null}
        <span className={loading ? 'text-[#B45309]' : 'text-[#15803D]'}>
          {loading ? 'Solving…' : elapsedMs !== undefined ? `${elapsedMs.toFixed(0)} ms` : 'Ready'}
        </span>
      </div>
    </div>
  );
}
