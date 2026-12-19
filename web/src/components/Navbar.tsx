import { useEffect, useMemo, useRef, useState } from 'react';
import { Bookmark, Check, ChevronDown, Download, FileSpreadsheet, FileText, Plus, Search, Trash2 } from 'lucide-react';
import type { EVProfile } from '../lib/api';
import { cn } from '../lib/utils';

export type PageId = 'overview' | 'telemetry' | 'power' | 'roots' | 'optimizer' | 'lu' | 'errors';

export const NAV_PAGES: Array<{ id: PageId; label: string }> = [
  { id: 'overview', label: 'Overview' },
  { id: 'telemetry', label: 'Telemetry' },
  { id: 'power', label: 'Power' },
  { id: 'roots', label: 'ODE & Roots' },
  { id: 'optimizer', label: 'Eco-Speed' },
  { id: 'lu', label: 'LU Pack' },
  { id: 'errors', label: 'Errors' },
];

interface NavbarProps {
  activePage: PageId;
  onSelectPage: (page: PageId) => void;
  onGoHome?: () => void;
  profiles: EVProfile[];
  selectedProfile: EVProfile | null;
  onSelectProfile: (profile: EVProfile) => void;
  onOpenAddProfile: () => void;
  onDeleteProfile: (id: number) => void;
  onExportCsv: () => void;
  onExportMarkdown: () => void;
  onSaveRun: () => void;
  busyExport?: boolean;
}

export function Navbar({
  activePage,
  onSelectPage,
  onGoHome,
  profiles,
  selectedProfile,
  onSelectProfile,
  onOpenAddProfile,
  onDeleteProfile,
  onExportCsv,
  onExportMarkdown,
  onSaveRun,
  busyExport,
}: NavbarProps) {
  const [evOpen, setEvOpen] = useState(false);
  const [exportOpen, setExportOpen] = useState(false);
  const [query, setQuery] = useState('');
  const evRef = useRef<HTMLDivElement>(null);
  const exportRef = useRef<HTMLDivElement>(null);
  const searchInputRef = useRef<HTMLInputElement>(null);

  useEffect(() => {
    const onDocClick = (e: MouseEvent) => {
      if (evRef.current && !evRef.current.contains(e.target as Node)) {
        setEvOpen(false);
      }
      if (exportRef.current && !exportRef.current.contains(e.target as Node)) {
        setExportOpen(false);
      }
    };
    const onKeyDown = (e: KeyboardEvent) => {
      if ((e.metaKey || e.ctrlKey) && e.key.toLowerCase() === 'k') {
        e.preventDefault();
        setExportOpen(false);
        setEvOpen((prev) => !prev);
      } else if (e.key === 'Escape') {
        setEvOpen(false);
        setExportOpen(false);
      }
    };
    document.addEventListener('mousedown', onDocClick);
    window.addEventListener('keydown', onKeyDown);
    return () => {
      document.removeEventListener('mousedown', onDocClick);
      window.removeEventListener('keydown', onKeyDown);
    };
  }, []);

  useEffect(() => {
    if (evOpen) {
      setQuery('');
      setTimeout(() => searchInputRef.current?.focus(), 10);
    }
  }, [evOpen]);

  const filteredProfiles = useMemo(() => {
    const q = query.trim().toLowerCase();
    if (!q) return profiles;
    return profiles.filter(
      (p) =>
        p.name.toLowerCase().includes(q) ||
        p.segment.toLowerCase().includes(q) ||
        String(p.battery_capacity_kwh).includes(q),
    );
  }, [profiles, query]);

  const renderNavButtons = () =>
    NAV_PAGES.map((p) => {
      const active = p.id === activePage;
      return (
        <button
          key={p.id}
          type="button"
          onClick={() => onSelectPage(p.id)}
          aria-current={active ? 'page' : undefined}
          className={cn(
            'px-2.5 py-1 rounded-[4px] text-xs transition-colors cursor-pointer whitespace-nowrap',
            active
              ? 'bg-white text-[#09090B] font-medium shadow-[0_1px_2px_rgba(0,0,0,0.06)]'
              : 'text-[#63636B] hover:text-[#09090B]',
          )}
        >
          {p.label}
        </button>
      );
    });

  return (
    <header className="sticky top-0 z-30 bg-white border-b border-[#E4E4E7] px-4 sm:px-6">
      <div className="max-w-[1440px] mx-auto">
        <div className="er-nav-inner">
          {/* Left: Brand Mark + Single Unified EV Selector (⌘K) */}
          <div className="flex items-center gap-2 min-w-0">
            <button
              type="button"
              onClick={() => (onGoHome ? onGoHome() : onSelectPage('overview'))}
              className="flex items-center gap-2 shrink-0 cursor-pointer rounded-[5px]"
              aria-label="EcoRoute showroom home"
            >
              <span className="w-6 h-6 rounded-[5px] bg-[#09090B] text-white flex items-center justify-center text-[11px] font-semibold tracking-tight select-none">
                ER
              </span>
              <span className="text-[13.5px] font-semibold tracking-tight text-[#09090B]">EcoRoute</span>
            </button>

            <span className="text-[#D4D4D8] select-none shrink-0" aria-hidden="true">
              /
            </span>

            <div className="relative min-w-0" ref={evRef}>
              <button
                type="button"
                onClick={() => {
                  setExportOpen(false);
                  setEvOpen((o) => !o);
                }}
                aria-haspopup="listbox"
                aria-expanded={evOpen}
                title="Switch EV profile (Ctrl/Cmd + K)"
                className={cn(
                  'inline-flex items-center gap-1.5 text-xs font-medium text-[#52525B] hover:text-[#09090B] hover:bg-[#F4F4F5] px-2 py-1 rounded-[5px] transition-colors cursor-pointer max-w-[190px] sm:max-w-[220px]',
                  evOpen && 'bg-[#F4F4F5] text-[#09090B]',
                )}
              >
                <span className="truncate">{selectedProfile?.name ?? 'Select EV'}</span>
                <ChevronDown className="w-3.5 h-3.5 shrink-0 text-[#63636B]" aria-hidden="true" />
              </button>

              {evOpen ? (
                <div
                  role="dialog"
                  aria-label="Vehicle preset selector"
                  className="absolute left-0 top-[calc(100%+6px)] w-[300px] sm:w-[340px] bg-white border border-[#E4E4E7] rounded-[6px] shadow-[0_12px_32px_rgba(0,0,0,0.09)] overflow-hidden z-40"
                >
                  <div className="flex items-center gap-2 px-3 py-2 border-b border-[#E4E4E7] bg-[#FAFAFA]">
                    <Search className="w-3.5 h-3.5 text-[#63636B] shrink-0" aria-hidden="true" />
                    <input
                      ref={searchInputRef}
                      type="text"
                      value={query}
                      onChange={(e) => setQuery(e.target.value)}
                      placeholder={`Filter ${profiles.length} EV profiles…`}
                      aria-label="Filter electric vehicle profiles"
                      className="w-full text-xs bg-transparent outline-none text-[#09090B] placeholder:text-[#63636B]"
                    />
                    <kbd className="font-mono-num text-[10px] text-[#63636B] shrink-0">⌘K</kbd>
                  </div>

                  <div className="max-h-[300px] overflow-y-auto divide-y divide-[#F4F4F5] p-1" role="listbox">
                    {filteredProfiles.length === 0 ? (
                      <div className="px-3 py-6 text-center text-xs text-[#63636B]">No matching vehicles</div>
                    ) : (
                      filteredProfiles.map((p) => {
                        const active = selectedProfile?.profile_id === p.profile_id;
                        return (
                          <div
                            key={p.profile_id}
                            className={cn(
                              'flex items-center justify-between gap-2 px-2.5 py-2 rounded-[4px] transition-colors',
                              active ? 'bg-[#F4F4F5]' : 'hover:bg-[#FAFAFA]',
                            )}
                          >
                            <button
                              type="button"
                              role="option"
                              aria-selected={active}
                              onClick={() => {
                                onSelectProfile(p);
                                setEvOpen(false);
                              }}
                              className="flex-1 min-w-0 text-left cursor-pointer"
                            >
                              <div className="text-xs font-medium text-[#09090B] truncate">{p.name}</div>
                              <div className="text-[11px] font-mono-num text-[#63636B]">
                                {p.battery_capacity_kwh.toFixed(1)} kWh · {p.mass_kg.toFixed(0)} kg · Cd{' '}
                                {p.drag_coeff.toFixed(2)} · {p.segment}
                              </div>
                            </button>
                            <div className="flex items-center gap-1 shrink-0">
                              {!p.is_preset ? (
                                <button
                                  type="button"
                                  title="Delete custom profile"
                                  onClick={(e) => {
                                    e.stopPropagation();
                                    onDeleteProfile(p.profile_id);
                                  }}
                                  className="p-1 text-[#63636B] hover:text-[#B91C1C] rounded cursor-pointer"
                                >
                                  <Trash2 className="w-3.5 h-3.5" />
                                </button>
                              ) : null}
                              {active ? <Check className="w-3.5 h-3.5 text-[#09090B]" /> : null}
                            </div>
                          </div>
                        );
                      })
                    )}
                  </div>

                  <div className="px-2.5 py-2 bg-[#FAFAFA] border-t border-[#E4E4E7] flex items-center justify-between">
                    <button
                      type="button"
                      onClick={() => {
                        setEvOpen(false);
                        onOpenAddProfile();
                      }}
                      className="inline-flex items-center gap-1.5 text-xs font-medium text-[#09090B] hover:bg-[#E4E4E7]/60 px-2 py-1 rounded-[4px] cursor-pointer"
                    >
                      <Plus className="w-3.5 h-3.5" />
                      <span>Add Custom EV</span>
                    </button>
                    <span className="text-[11px] font-mono-num text-[#63636B]">{profiles.length} models</span>
                  </div>
                </div>
              ) : null}
            </div>
          </div>

          {/* Center: Single-Row Segmented Pill (>= 1080px container width) */}
          <nav
            aria-label="Primary navigation"
            className="er-nav-inline items-center gap-0.5 bg-[#F4F4F5] p-[3px] rounded-[6px] shrink-0"
          >
            {renderNavButtons()}
          </nav>

          {/* Right: Single Understated Export & Save Menu */}
          <div className="er-nav-right flex items-center gap-2 shrink-0 relative" ref={exportRef}>
            <button
              type="button"
              onClick={() => {
                setEvOpen(false);
                setExportOpen((o) => !o);
              }}
              disabled={busyExport}
              aria-haspopup="menu"
              aria-expanded={exportOpen}
              className="inline-flex items-center gap-1.5 text-xs font-medium text-[#09090B] bg-white hover:bg-[#F4F4F5] border border-[#E4E4E7] rounded-[5px] px-2.5 py-1 transition-colors cursor-pointer"
            >
              <Download className="w-3.5 h-3.5" aria-hidden="true" />
              <span>Export</span>
            </button>

            {exportOpen ? (
              <div
                role="menu"
                className="absolute right-0 top-[calc(100%+6px)] w-[215px] bg-white border border-[#E4E4E7] rounded-[6px] shadow-[0_12px_32px_rgba(0,0,0,0.09)] p-1 z-40"
              >
                <button
                  type="button"
                  role="menuitem"
                  onClick={() => {
                    setExportOpen(false);
                    onSaveRun();
                  }}
                  className="w-full flex items-center gap-2 px-2.5 py-2 text-xs text-[#09090B] hover:bg-[#F4F4F5] rounded-[4px] cursor-pointer text-left"
                >
                  <Bookmark className="w-3.5 h-3.5 text-[#52525B]" />
                  <span>Save Run to History</span>
                </button>
                <button
                  type="button"
                  role="menuitem"
                  onClick={() => {
                    setExportOpen(false);
                    onExportCsv();
                  }}
                  className="w-full flex items-center gap-2 px-2.5 py-2 text-xs text-[#09090B] hover:bg-[#F4F4F5] rounded-[4px] cursor-pointer text-left"
                >
                  <FileSpreadsheet className="w-3.5 h-3.5 text-[#52525B]" />
                  <span>Download 1s Telemetry CSV</span>
                </button>
                <button
                  type="button"
                  role="menuitem"
                  onClick={() => {
                    setExportOpen(false);
                    onExportMarkdown();
                  }}
                  className="w-full flex items-center gap-2 px-2.5 py-2 text-xs text-[#09090B] hover:bg-[#F4F4F5] rounded-[4px] cursor-pointer text-left"
                >
                  <FileText className="w-3.5 h-3.5 text-[#52525B]" />
                  <span>Download Markdown Report</span>
                </button>
              </div>
            ) : null}
          </div>
        </div>

        {/* Full-Width Evenly Distributed Row (600px..1079px) / Scrollable Strip (< 600px) */}
        <div className="er-nav-compact-row border-t border-[#F4F4F5] py-2 overflow-x-auto no-scrollbar">
          <nav
            aria-label="Workspace navigation"
            className="er-nav-compact-track bg-[#F4F4F5] p-[3px] rounded-[6px]"
          >
            {renderNavButtons()}
          </nav>
        </div>
      </div>
    </header>
  );
}
