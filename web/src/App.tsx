import { useCallback, useEffect, useMemo, useRef, useState } from 'react';
import { api, type DatasetItem, type EVProfile, type SimulationParams, type SimulationResponse } from './lib/api';
import { Navbar, type PageId } from './components/Navbar';
import { ControlStrip } from './components/ControlStrip';
import { AddProfileModal, UploadCsvModal } from './components/Modals';
import { OverviewPage } from './pages/OverviewPage';
import { LandingPage } from './pages/LandingPage';
import { TelemetryPage } from './pages/TelemetryPage';
import { PowerPage } from './pages/PowerPage';
import { OdeRootsPage } from './pages/OdeRootsPage';
import { OptimizerPage } from './pages/OptimizerPage';
import { LuPackPage } from './pages/LuPackPage';
import { ErrorsPage } from './pages/ErrorsPage';

const DEFAULT_PARAMS: SimulationParams = {
  profile_id: null,
  dataset_id: 'mixed_karachi_commute',
  initial_soc_pct: 90,
  ac_power_kw: 1.2,
  payload_kg: 75,
  headwind_kmh: 0,
  road_grade_pct: 0,
  dt_resample: 1.0,
  interp_method: 'divided_diff',
  interp_window: 4,
  diff_order: 3,
  integration_method: 'simpson_1_3',
  ode_method: 'rk4',
  ode_step_h: 5.0,
  soc_voltage_sag_coeff: 0.0,
  root_tol: 1e-6,
  opt_v_min_kmh: 15.0,
  opt_v_max_kmh: 160.0,
  dv_kmh: 1.0,
  dV_volt: 2.5,
  dE_kwh: 0.5,
  pack_voltage_v: 350.0,
  include_runge: true,
  include_ode_truncation: false,
  include_sensitivity: false,
};

const VALID_PAGES: PageId[] = ['overview', 'telemetry', 'power', 'roots', 'optimizer', 'lu', 'errors'];

function readInitialRoute(): { view: 'landing' | 'workspace'; page: PageId } {
  if (typeof window === 'undefined') return { view: 'landing', page: 'overview' };
  const hash = window.location.hash.replace(/^#\/?/, '') as PageId;
  if (VALID_PAGES.includes(hash)) {
    return { view: 'workspace', page: hash };
  }
  return { view: 'landing', page: 'overview' };
}

export function App() {
  const initialRoute = useMemo(() => readInitialRoute(), []);
  const [view, setView] = useState<'landing' | 'workspace'>(initialRoute.view);
  const [page, setPage] = useState<PageId>(initialRoute.page);
  const [profiles, setProfiles] = useState<EVProfile[]>([]);
  const [datasets, setDatasets] = useState<DatasetItem[]>([]);
  const [params, setParams] = useState<SimulationParams>(DEFAULT_PARAMS);
  const [simData, setSimData] = useState<SimulationResponse | null>(null);
  const [loading, setLoading] = useState(true);
  const [error, setError] = useState<string | null>(null);
  const [toast, setToast] = useState<string | null>(null);
  const [addEvOpen, setAddEvOpen] = useState(false);
  const [uploadOpen, setUploadOpen] = useState(false);
  const [busyExport, setBusyExport] = useState(false);
  const [historyRefresh, setHistoryRefresh] = useState(0);
  const simReqId = useRef(0);

  const showToast = useCallback((msg: string) => {
    setToast(msg);
  }, []);

  useEffect(() => {
    if (!toast) return;
    const t = setTimeout(() => setToast(null), 4000);
    return () => clearTimeout(t);
  }, [toast]);

  // Initial bootstrap: load 22 EV profiles + 3 drive-cycle datasets
  useEffect(() => {
    Promise.all([api.getProfiles(), api.getDatasets()])
      .then(([pRes, dRes]) => {
        setProfiles(pRes.profiles);
        setDatasets(dRes.datasets);
        if (pRes.profiles.length > 0) {
          const first = pRes.profiles[0];
          setParams((prev) => ({
            ...prev,
            profile_id: first.profile_id,
            ac_power_kw: first.ac_power_kw,
          }));
        }
      })
      .catch((err) => {
        setError(err instanceof Error ? err.message : 'Unable to connect to EcoRoute API.');
        setLoading(false);
      });
  }, []);

  // Re-run simulation whenever parameters change (debounced gently for silky slider drags)
  useEffect(() => {
    if (params.profile_id === null) return;
    const reqId = ++simReqId.current;
    setLoading(true);
    setError(null);
    const timer = setTimeout(() => {
      api
        .simulate(params)
        .then((res) => {
          if (reqId === simReqId.current) {
            setSimData(res);
            setLoading(false);
          }
        })
        .catch((err) => {
          if (reqId === simReqId.current) {
            setError(err instanceof Error ? err.message : 'Simulation failed.');
            setLoading(false);
          }
        });
    }, 90);
    return () => clearTimeout(timer);
  }, [params]);

  const selectedProfile = useMemo(
    () => profiles.find((p) => p.profile_id === params.profile_id) ?? profiles[0] ?? null,
    [profiles, params.profile_id],
  );

  const patchParams = useCallback((patch: Partial<SimulationParams>) => {
    setParams((prev) => ({ ...prev, ...patch }));
  }, []);

  const handleSelectProfile = (p: EVProfile) => {
    setParams((prev) => ({
      ...prev,
      profile_id: p.profile_id,
      ac_power_kw: p.ac_power_kw,
    }));
  };

  const handleDeleteProfile = async (id: number) => {
    try {
      await api.deleteProfile(id);
      const remaining = profiles.filter((p) => p.profile_id !== id);
      setProfiles(remaining);
      if (params.profile_id === id && remaining.length > 0) {
        handleSelectProfile(remaining[0]);
      }
      showToast('Deleted custom vehicle profile.');
    } catch (err) {
      showToast(err instanceof Error ? err.message : 'Unable to delete profile.');
    }
  };

  const handleExport = async (kind: 'csv' | 'markdown') => {
    setBusyExport(true);
    try {
      const file = await api.downloadExport(kind, params);
      showToast(`Downloaded ${file}`);
    } catch (err) {
      showToast(err instanceof Error ? err.message : 'Export failed.');
    } finally {
      setBusyExport(false);
    }
  };

  const handleSaveRun = async () => {
    setBusyExport(true);
    try {
      const { run_id } = await api.saveRun(params);
      setHistoryRefresh((n) => n + 1);
      showToast(`Saved simulation run #${run_id} to SQLite history.`);
    } catch (err) {
      showToast(err instanceof Error ? err.message : 'Unable to save run.');
    } finally {
      setBusyExport(false);
    }
  };

  const handleSelectPage = useCallback((nextPage: PageId) => {
    setPage(nextPage);
    setView('workspace');
    if (typeof window !== 'undefined') {
      window.history.replaceState(null, '', `#${nextPage}`);
    }
  }, []);

  const handleEnterWorkspace = useCallback(
    (targetPage: PageId = 'overview', openCsvUpload = false) => {
      handleSelectPage(targetPage);
      if (openCsvUpload) setUploadOpen(true);
      if (typeof window !== 'undefined') {
        window.scrollTo({ top: 0, behavior: 'auto' });
      }
    },
    [handleSelectPage],
  );

  const handleGoHome = useCallback(() => {
    setView('landing');
    if (typeof window !== 'undefined') {
      window.history.replaceState(null, '', window.location.pathname);
      window.scrollTo({ top: 0, behavior: 'auto' });
    }
  }, []);

  if (view === 'landing') {
    return (
      <LandingPage
        simData={simData}
        profileCount={profiles.length}
        onEnterWorkspace={handleEnterWorkspace}
      />
    );
  }

  return (
    <div className="er-app-shell">
      <Navbar
        activePage={page}
        onSelectPage={handleSelectPage}
        onGoHome={handleGoHome}
        profiles={profiles}
        selectedProfile={selectedProfile}
        onSelectProfile={handleSelectProfile}
        onOpenAddProfile={() => setAddEvOpen(true)}
        onDeleteProfile={handleDeleteProfile}
        onExportCsv={() => handleExport('csv')}
        onExportMarkdown={() => handleExport('markdown')}
        onSaveRun={handleSaveRun}
        busyExport={busyExport}
      />

      {toast ? (
        <div
          role="status"
          className="bg-[#09090B] text-white text-xs px-4 sm:px-6 py-2 flex items-center justify-between"
        >
          <span className="max-w-[1440px] mx-auto w-full flex items-center justify-between gap-4">
            <span>{toast}</span>
            <button
              type="button"
              onClick={() => setToast(null)}
              className="text-[#A1A1AA] hover:text-white cursor-pointer"
            >
              Dismiss
            </button>
          </span>
        </div>
      ) : null}

      <main className="max-w-[1440px] mx-auto px-4 sm:px-6 pt-4 pb-10 space-y-5 min-w-0">
        {page !== 'lu' ? (
          <ControlStrip
            datasets={datasets}
            params={params}
            onPatchParams={patchParams}
            onOpenUpload={() => setUploadOpen(true)}
            rawPointCount={simData?.meta.dataset.raw_point_count}
            durationSec={simData?.meta.dataset.duration_sec}
            elapsedMs={simData?.meta.elapsed_ms}
            loading={loading}
          />
        ) : null}

        {error ? (
          <div className="p-4 rounded-[4px] bg-[#FEF2F2] border border-[#FECACA] text-xs text-[#B91C1C]">
            {error}
          </div>
        ) : null}

        {page === 'lu' ? (
          <LuPackPage activeProfileId={params.profile_id} onNotify={showToast} />
        ) : !simData ? (
          <div className="py-16 text-center text-xs text-[#63636B] font-mono-num">
            Initializing EcoRoute numerical engine…
          </div>
        ) : page === 'overview' ? (
          <OverviewPage data={simData} />
        ) : page === 'telemetry' ? (
          <TelemetryPage data={simData} params={params} onPatchParams={patchParams} />
        ) : page === 'power' ? (
          <PowerPage data={simData} params={params} onPatchParams={patchParams} />
        ) : page === 'roots' ? (
          <OdeRootsPage data={simData} params={params} onPatchParams={patchParams} />
        ) : page === 'optimizer' ? (
          <OptimizerPage data={simData} params={params} onPatchParams={patchParams} />
        ) : (
          <ErrorsPage
            data={simData}
            params={params}
            onPatchParams={patchParams}
            refreshToken={historyRefresh}
            onNotify={showToast}
          />
        )}
      </main>

      <AddProfileModal
        open={addEvOpen}
        onClose={() => setAddEvOpen(false)}
        onCreated={(p) => {
          setProfiles((prev) => [...prev, p]);
          handleSelectProfile(p);
          showToast(`Created custom profile "${p.name}".`);
        }}
      />

      <UploadCsvModal
        open={uploadOpen}
        onClose={() => setUploadOpen(false)}
        onUploaded={(ds) => {
          setDatasets((prev) => [...prev, ds]);
          patchParams({ dataset_id: ds.id });
          showToast(`Loaded "${ds.label}" (${ds.raw_point_count} irregular points).`);
        }}
      />
    </div>
  );
}

export default App;
