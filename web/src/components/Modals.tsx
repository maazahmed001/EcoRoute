import React, { useState } from 'react';
import { Upload, X } from 'lucide-react';
import { api, type DatasetItem, type EVProfile } from '../lib/api';
import { StudioButton } from './StudioUI';

export function AddProfileModal({
  open,
  onClose,
  onCreated,
}: {
  open: boolean;
  onClose: () => void;
  onCreated: (profile: EVProfile) => void;
}) {
  const [name, setName] = useState('');
  const [capacity, setCapacity] = useState('72.0');
  const [mass, setMass] = useState('1880');
  const [cd, setCd] = useState('0.25');
  const [area, setArea] = useState('2.35');
  const [crr, setCrr] = useState('0.0090');
  const [etaD, setEtaD] = useState('0.90');
  const [etaR, setEtaR] = useState('0.64');
  const [ac, setAc] = useState('1.3');
  const [error, setError] = useState<string | null>(null);
  const [saving, setSaving] = useState(false);

  if (!open) return null;

  const handleSubmit = async (e: React.FormEvent) => {
    e.preventDefault();
    setError(null);
    setSaving(true);
    try {
      const { profile } = await api.createProfile({
        name: name.trim(),
        battery_capacity_kwh: Number(capacity),
        mass_kg: Number(mass),
        drag_coeff: Number(cd),
        frontal_area_m2: Number(area),
        rolling_resistance: Number(crr),
        drive_efficiency: Number(etaD),
        regen_efficiency: Number(etaR),
        ac_power_kw: Number(ac),
      });
      onCreated(profile);
      setName('');
      onClose();
    } catch (err) {
      setError(err instanceof Error ? err.message : 'Unable to save custom vehicle.');
    } finally {
      setSaving(false);
    }
  };

  return (
    <div
      className="fixed inset-0 z-50 bg-black/35 flex items-center justify-center p-4"
      role="dialog"
      aria-modal="true"
      aria-labelledby="add-ev-title"
      onClick={onClose}
    >
      <div
        className="w-full max-w-[480px] bg-white border border-[#E4E4E7] rounded-[6px] shadow-xl overflow-hidden"
        onClick={(e) => e.stopPropagation()}
      >
        <div className="flex items-center justify-between px-5 py-3.5 border-b border-[#E4E4E7]">
          <h2 id="add-ev-title" className="text-sm font-medium text-[#09090B]">
            Add Custom EV Profile
          </h2>
          <button
            type="button"
            onClick={onClose}
            aria-label="Close modal"
            className="text-[#63636B] hover:text-[#09090B] cursor-pointer"
          >
            <X className="w-4 h-4" />
          </button>
        </div>

        <form onSubmit={handleSubmit} className="p-5 space-y-4 text-xs">
          <div>
            <label className="block text-[#52525B] mb-1">Vehicle Name</label>
            <input
              type="text"
              required
              value={name}
              onChange={(e) => setName(e.target.value)}
              placeholder="e.g. Polestar 2 Long Range"
              className="w-full px-3 py-2 border border-[#E4E4E7] rounded-[4px] bg-white text-[#09090B] focus:border-[#09090B] outline-none"
            />
          </div>

          <div className="grid grid-cols-2 gap-3">
            {[
              ['Battery Capacity (kWh)', capacity, setCapacity, '0.1'],
              ['Curb Mass (kg)', mass, setMass, '10'],
              ['Drag Coefficient (Cd)', cd, setCd, '0.005'],
              ['Frontal Area (m²)', area, setArea, '0.01'],
              ['Rolling Resistance (Crr)', crr, setCrr, '0.0005'],
              ['Drivetrain Efficiency', etaD, setEtaD, '0.01'],
              ['Regen Efficiency', etaR, setEtaR, '0.01'],
              ['Default AC Load (kW)', ac, setAc, '0.1'],
            ].map(([label, val, setter, step]) => (
              <label key={label as string} className="block">
                <span className="block text-[#52525B] mb-1">{label as string}</span>
                <input
                  type="number"
                  required
                  step={step as string}
                  value={val as string}
                  onChange={(e) => (setter as (v: string) => void)(e.target.value)}
                  className="w-full px-2.5 py-1.5 border border-[#E4E4E7] rounded-[4px] bg-white font-mono-num text-[#09090B] focus:border-[#09090B] outline-none"
                />
              </label>
            ))}
          </div>

          {error ? (
            <div className="p-2.5 rounded-[4px] bg-[#FEF2F2] border border-[#FECACA] text-[#B91C1C]">
              {error}
            </div>
          ) : null}

          <div className="flex justify-end gap-2 pt-2 border-t border-[#E4E4E7]">
            <StudioButton variant="outline" onClick={onClose}>
              Cancel
            </StudioButton>
            <StudioButton variant="solid" type="submit" disabled={saving}>
              {saving ? 'Saving…' : 'Save Profile'}
            </StudioButton>
          </div>
        </form>
      </div>
    </div>
  );
}

export function UploadCsvModal({
  open,
  onClose,
  onUploaded,
}: {
  open: boolean;
  onClose: () => void;
  onUploaded: (dataset: DatasetItem) => void;
}) {
  const [error, setError] = useState<string | null>(null);
  const [uploading, setUploading] = useState(false);

  if (!open) return null;

  const handleFile = async (file: File | null) => {
    if (!file) return;
    setError(null);
    setUploading(true);
    try {
      const { dataset } = await api.uploadDataset(file);
      onUploaded(dataset);
      onClose();
    } catch (err) {
      setError(err instanceof Error ? err.message : 'CSV validation failed.');
    } finally {
      setUploading(false);
    }
  };

  return (
    <div
      className="fixed inset-0 z-50 bg-black/35 flex items-center justify-center p-4"
      role="dialog"
      aria-modal="true"
      aria-labelledby="upload-csv-title"
      onClick={onClose}
    >
      <div
        className="w-full max-w-[440px] bg-white border border-[#E4E4E7] rounded-[6px] shadow-xl overflow-hidden"
        onClick={(e) => e.stopPropagation()}
      >
        <div className="flex items-center justify-between px-5 py-3.5 border-b border-[#E4E4E7]">
          <h2 id="upload-csv-title" className="text-sm font-medium text-[#09090B]">
            Upload Irregular Drive-Cycle CSV
          </h2>
          <button
            type="button"
            onClick={onClose}
            aria-label="Close modal"
            className="text-[#63636B] hover:text-[#09090B] cursor-pointer"
          >
            <X className="w-4 h-4" />
          </button>
        </div>

        <div className="p-5 space-y-4 text-xs">
          <p className="text-[#52525B] leading-relaxed">
            Provide a CSV containing strictly increasing{' '}
            <code className="px-1 py-0.5 bg-[#F4F4F5] rounded">time_sec</code> and{' '}
            <code className="px-1 py-0.5 bg-[#F4F4F5] rounded">speed_kmh</code> (0–300 km/h) columns.
            Irregular sampling intervals are automatically resampled onto a uniform grid.
          </p>

          <label className="flex flex-col items-center justify-center gap-2 border border-dashed border-[#A1A1AA] hover:border-[#09090B] rounded-[4px] bg-[#FAFAFA] py-8 px-4 cursor-pointer transition-colors">
            <Upload className="w-5 h-5 text-[#52525B]" />
            <span className="font-medium text-[#09090B]">
              {uploading ? 'Validating CSV…' : 'Choose CSV file (max 5 MB)'}
            </span>
            <span className="text-[#63636B]">Minimum 4 finite rows required</span>
            <input
              type="file"
              accept=".csv,text/csv"
              disabled={uploading}
              onChange={(e) => handleFile(e.target.files?.[0] ?? null)}
              className="sr-only"
            />
          </label>

          {error ? (
            <div className="p-2.5 rounded-[4px] bg-[#FEF2F2] border border-[#FECACA] text-[#B91C1C] font-mono-num">
              {error}
            </div>
          ) : null}

          <div className="flex justify-end">
            <StudioButton variant="outline" onClick={onClose}>
              Close
            </StudioButton>
          </div>
        </div>
      </div>
    </div>
  );
}
