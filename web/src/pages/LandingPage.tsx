import { useCallback, useEffect, useMemo, useRef, useState } from 'react';
import { ArrowDown, ChevronRight, Upload } from 'lucide-react';
import type { SimulationResponse } from '../lib/api';
import type { PageId } from '../components/Navbar';
import { cn, fmtNum } from '../lib/utils';

interface LandingPageProps {
  simData: SimulationResponse | null;
  profileCount: number;
  onEnterWorkspace: (targetPage?: PageId, openCsvUpload?: boolean) => void;
}

interface HotspotItem {
  id: string;
  layer: 'shell' | 'battery' | 'chassis';
  x: number;
  y: number;
  minP: number;
  code: string;
  name: string;
  stat: string;
  actionLabel: string;
  page: PageId;
}

// Sub-pixel verified vertical separation percentages matching 1280x720 layers
const SHELL_TRAVEL_Y_PCT = 32.14;
const SHELL_TRAVEL_X_PCT = 0.07;
const BATT_TRAVEL_Y_PCT = 14.29;

function detectLowEndOrReducedMotion(): boolean {
  if (typeof window === 'undefined') return false;
  if (window.matchMedia?.('(prefers-reduced-motion: reduce)').matches) return true;
  const nav = navigator as Navigator & {
    deviceMemory?: number;
    connection?: { saveData?: boolean; effectiveType?: string };
  };
  if (nav.connection?.saveData) return true;
  if (nav.connection?.effectiveType === '2g' || nav.connection?.effectiveType === 'slow-2g') {
    return true;
  }
  if (typeof nav.deviceMemory === 'number' && nav.deviceMemory <= 2) return true;
  if (typeof nav.hardwareConcurrency === 'number' && nav.hardwareConcurrency <= 2) return true;
  return false;
}

export function LandingPage({ simData, profileCount, onEnterWorkspace }: LandingPageProps) {
  const [staticFallback] = useState<boolean>(() => detectLowEndOrReducedMotion());
  const [stageBucket, setStageBucket] = useState<0 | 1 | 2>(0);
  const [hasScrolled, setHasScrolled] = useState<boolean>(false);
  const [activePinId, setActivePinId] = useState<string>('battery');

  const runwayRef = useRef<HTMLElement>(null);
  const stageRef = useRef<HTMLDivElement>(null);
  const shellRef = useRef<HTMLImageElement>(null);
  const batteryRef = useRef<HTMLImageElement>(null);
  const headingRef = useRef<HTMLHeadingElement>(null);
  const pinElsRef = useRef<Record<string, HTMLButtonElement | null>>({});

  const currentPRef = useRef<number>(0);
  const targetPRef = useRef<number>(0);
  const rafRef = useRef<number | null>(null);
  const userScrolledRef = useRef<boolean>(false);
  const autoCycleTimersRef = useRef<number[]>([]);

  const live = useMemo(() => {
    const ov = simData?.overview;
    const meta = simData?.meta;
    const unc = simData?.errors_calculus.range_uncertainty;
    return {
      vehicleName: meta?.profile.name ?? 'Tesla Model 3 RWD',
      capacityKwh: meta?.profile.battery_capacity_kwh ?? 60.0,
      dragCd: meta?.profile.drag_coeff ?? 0.23,
      areaM2: meta?.profile.frontal_area_m2 ?? 2.22,
      driveEffPct: Math.round((meta?.profile.drive_efficiency ?? 0.9) * 100),
      regenEffPct: Math.round((meta?.profile.regen_efficiency ?? 0.65) * 100),
      rangeKm: ov?.predicted_range_km ?? 419.7,
      reserve15Km: ov?.reserve_15_range_km ?? 350.0,
      whPerKm: ov?.cycle_wh_per_km ?? 128.3,
      ecoSpeedKmh: ov?.optimal_speed_kmh ?? 43.2,
      steadyMaxKm: ov?.max_steady_range_km ?? 675.0,
      errKm: unc?.delta_range_km ?? 9.0,
      errPct: unc?.relative_uncertainty_pct ?? 2.14,
    };
  }, [simData]);

  const hotspots: HotspotItem[] = useMemo(
    () => [
      {
        id: 'aero',
        layer: 'shell',
        x: 56,
        y: 26,
        minP: 34,
        code: '01',
        name: 'AERO SHELL',
        stat: `Cd ${live.dragCd.toFixed(2)} · ${live.areaM2.toFixed(2)} m² · ${fmtNum(live.whPerKm, 1)} Wh/km`,
        actionLabel: 'Inspect Power',
        page: 'power',
      },
      {
        id: 'battery',
        layer: 'battery',
        x: 50,
        y: 55,
        minP: 62,
        code: '02',
        name: 'CELL PACK',
        stat: `${live.capacityKwh.toFixed(1)} kWh · 2–8 Cell Voltage Balancing`,
        actionLabel: 'Open Cell Pack Solver',
        page: 'lu',
      },
      {
        id: 'drive',
        layer: 'chassis',
        x: 31,
        y: 74,
        minP: 34,
        code: '03',
        name: 'E-DRIVE & DRAIN',
        stat: `${live.driveEffPct}% Drive · ${live.regenEffPct}% Regen · 15% Reserve ${fmtNum(live.reserve15Km, 0)} km`,
        actionLabel: 'Open SoC & Reserve',
        page: 'roots',
      },
      {
        id: 'eco',
        layer: 'chassis',
        x: 68,
        y: 72,
        minP: 34,
        code: '04',
        name: 'ECO-SPEED v*',
        stat: `${fmtNum(live.ecoSpeedKmh, 1)} km/h Optimal · ${fmtNum(live.steadyMaxKm, 0)} km Steady`,
        actionLabel: 'Open Speed Optimizer',
        page: 'optimizer',
      },
    ],
    [live],
  );

  // Pure GPU transform update — zero React re-renders per animation frame
  const applyFrame = useCallback(
    (p: number) => {
      const t = p / 100;
      const shellY = SHELL_TRAVEL_Y_PCT * (1 - t);
      const shellX = SHELL_TRAVEL_X_PCT * (1 - t);
      const tb = Math.max(0, Math.min(1, (t - 0.24) / 0.76));
      const battY = BATT_TRAVEL_Y_PCT * (1 - tb);
      const battOp = Math.max(0, Math.min(1, (t - 0.18) / 0.14));

      if (shellRef.current) {
        shellRef.current.style.transform = `translate3d(${shellX.toFixed(3)}%, ${shellY.toFixed(3)}%, 0)`;
      }
      if (batteryRef.current) {
        batteryRef.current.style.transform = `translate3d(0, ${battY.toFixed(3)}%, 0)`;
        batteryRef.current.style.opacity = battOp.toFixed(3);
      }
      // Subtle counter-parallax on giant backdrop heading (never clips at top!)
      if (headingRef.current) {
        const headingShift = -6 * t;
        headingRef.current.style.transform = `translate3d(0, ${headingShift.toFixed(1)}px, 0)`;
      }

      const stageH = stageRef.current?.clientHeight ?? 0;
      for (const h of hotspots) {
        const pin = pinElsRef.current[h.id];
        if (!pin) continue;
        const vis = p >= h.minP;
        pin.style.opacity = vis ? '1' : '0';
        pin.style.pointerEvents = vis ? 'auto' : 'none';
        const dyPct = h.layer === 'shell' ? shellY : h.layer === 'battery' ? battY : 0;
        const dyPx = (dyPct / 100) * stageH;
        pin.style.transform = `translate3d(-50%, calc(-50% + ${dyPx.toFixed(1)}px), 0)`;
      }

      const nextBucket: 0 | 1 | 2 = p < 28 ? 0 : p < 74 ? 1 : 2;
      setStageBucket((prev) => (prev === nextBucket ? prev : nextBucket));
    },
    [hotspots],
  );

  const ensureSpringLoop = useCallback(() => {
    if (rafRef.current !== null) return;
    const tick = () => {
      const diff = targetPRef.current - currentPRef.current;
      if (Math.abs(diff) < 0.06) {
        currentPRef.current = targetPRef.current;
        applyFrame(currentPRef.current);
        rafRef.current = null;
        return;
      }
      // Gentle weighted damping (feels calm, heavy, and silky — zero jerkiness)
      currentPRef.current += diff * 0.095;
      applyFrame(currentPRef.current);
      rafRef.current = requestAnimationFrame(tick);
    };
    rafRef.current = requestAnimationFrame(tick);
  }, [applyFrame]);

  const stopAutoCycle = useCallback(() => {
    autoCycleTimersRef.current.forEach((id) => window.clearTimeout(id));
    autoCycleTimersRef.current = [];
  }, []);

  // Scroll-driven showcase listener: scrolling through the sticky 240vh runway smoothly drives 0% -> 100%
  useEffect(() => {
    if (staticFallback) return;
    applyFrame(0);

    const onScroll = () => {
      const runway = runwayRef.current;
      if (!runway) return;
      const maxScroll = Math.max(1, runway.offsetHeight - window.innerHeight);
      const y = window.scrollY;
      if (y > 8) {
        if (!userScrolledRef.current) {
          userScrolledRef.current = true;
          stopAutoCycle();
          setHasScrolled(true);
        }
        const raw = Math.max(0, Math.min(1, y / maxScroll));
        const pct = raw * 100;
        targetPRef.current = pct;
        if (pct >= 74) setActivePinId((prev) => (prev === 'aero' || prev === 'drive' ? 'battery' : prev));
        ensureSpringLoop();
      } else if (userScrolledRef.current) {
        // User scrolled all the way back to top -> smoothly reassemble to 0%
        targetPRef.current = 0;
        ensureSpringLoop();
      }
    };

    const onResize = () => applyFrame(currentPRef.current);
    window.addEventListener('scroll', onScroll, { passive: true });
    window.addEventListener('resize', onResize);

    // Automatic gentle showroom showcase while idle at top of page (stops immediately once user scrolls!)
    const scheduleAutoCycle = () => {
      stopAutoCycle();
      const seq: Array<{ delayMs: number; p: number; pin: string }> = [
        { delayMs: 1800, p: 52, pin: 'drive' },
        { delayMs: 4400, p: 100, pin: 'battery' },
        { delayMs: 8200, p: 0, pin: 'aero' },
      ];
      seq.forEach((step) => {
        const id = window.setTimeout(() => {
          if (userScrolledRef.current) return;
          targetPRef.current = step.p;
          setActivePinId(step.pin);
          ensureSpringLoop();
        }, step.delayMs);
        autoCycleTimersRef.current.push(id);
      });
      const loopId = window.setTimeout(() => {
        if (!userScrolledRef.current) scheduleAutoCycle();
      }, 11000);
      autoCycleTimersRef.current.push(loopId);
    };
    scheduleAutoCycle();

    return () => {
      stopAutoCycle();
      window.removeEventListener('scroll', onScroll);
      window.removeEventListener('resize', onResize);
      if (rafRef.current !== null) cancelAnimationFrame(rafRef.current);
    };
  }, [applyFrame, ensureSpringLoop, staticFallback, stopAutoCycle]);

  // Clicking a stage pill smoothly scrolls the sticky runway to that exact stage
  const jumpToStage = useCallback(
    (pct: number, pinId?: string) => {
      userScrolledRef.current = true;
      stopAutoCycle();
      if (pinId) setActivePinId(pinId);
      const runway = runwayRef.current;
      if (runway && !staticFallback) {
        const maxScroll = Math.max(1, runway.offsetHeight - window.innerHeight);
        const destY = (pct / 100) * maxScroll;
        window.scrollTo({ top: destY, behavior: 'smooth' });
      }
      targetPRef.current = pct;
      ensureSpringLoop();
    },
    [ensureSpringLoop, staticFallback, stopAutoCycle],
  );

  const activePin = useMemo(() => {
    const found = hotspots.find((h) => h.id === activePinId) ?? hotspots[0];
    if (!staticFallback && stageBucket === 1 && found.id === 'battery') {
      return hotspots.find((h) => h.id === 'drive') ?? hotspots[0];
    }
    return found;
  }, [hotspots, activePinId, staticFallback, stageBucket]);

  const readoutBar = useMemo(() => {
    if (staticFallback || stageBucket >= 1) {
      return {
        code: activePin.code,
        title: activePin.name,
        detail: activePin.stat,
        cta: activePin.actionLabel,
        page: activePin.page,
      };
    }
    return {
      code: '01',
      title: live.vehicleName.toUpperCase(),
      detail: `${fmtNum(live.rangeKm, 1)} km Range (±${fmtNum(live.errKm, 1)} km) · ${fmtNum(live.ecoSpeedKmh, 1)} km/h Eco-Speed`,
      cta: 'Open Overview',
      page: 'overview' as PageId,
    };
  }, [staticFallback, stageBucket, activePin, live]);

  return (
    <div className="min-h-dvh bg-[#FAFAFA] text-[#09090B] overflow-x-clip">
      {/* =================================================================
          SCREEN 1 — STICKY SCROLL-DRIVEN + AUTOMATIC SHOWROOM RUNWAY
          Sticky 100dvh showroom stays locked while scrolling smoothly
          separates the solid EV layers through the giant heading.
          ================================================================= */}
      <section
        ref={runwayRef}
        className={cn(
          'relative er-showroom-cyclorama border-b border-[#E4E4E7] select-none',
          staticFallback ? 'min-h-dvh' : 'h-[235vh]',
        )}
      >
        <div
          className={cn(
            'w-full flex flex-col justify-between overflow-hidden',
            staticFallback ? 'min-h-dvh' : 'sticky top-0 h-dvh',
          )}
        >
          {/* Balanced Top Bar */}
          <header className="relative z-30 w-full max-w-[1440px] mx-auto px-4 sm:px-8 h-[60px] flex items-center justify-between gap-4 shrink-0">
            <div className="flex items-center gap-2.5 shrink-0">
              <span className="w-6 h-6 rounded-[4px] bg-[#09090B] text-white flex items-center justify-center text-[10px] font-bold tracking-wider">
                ER
              </span>
              <span className="text-[12px] font-semibold tracking-[0.16em] uppercase text-[#09090B]">
                ECOROUTE
              </span>
            </div>

            <div className="hidden md:flex items-center gap-3 font-mono-num text-[11px] text-[#3F3F46] tracking-wide">
              <span>{live.vehicleName}</span>
              <span className="text-[#A1A1AA]">·</span>
              <span>{fmtNum(live.rangeKm, 1)} km</span>
              <span className="text-[#A1A1AA]">·</span>
              <span>v* {fmtNum(live.ecoSpeedKmh, 1)} km/h</span>
            </div>

            <button
              type="button"
              onClick={() => onEnterWorkspace('overview')}
              className="text-[11px] font-semibold tracking-[0.14em] uppercase bg-[#09090B] hover:bg-[#27272A] text-white px-4 py-2 rounded-[4px] transition-colors cursor-pointer shrink-0"
            >
              Enter Workspace
            </button>
          </header>

          {/* Centralized Showroom Stage — Giant Heading Going Across Behind the Lifting EV */}
          <div className="relative flex-1 flex items-center justify-center w-full max-w-[1440px] mx-auto px-0 sm:px-6 min-h-0">
            {/* MASSIVE Edge-to-Edge Automotive Heading Crossing Behind the Upper Car Shell */}
            <div
              className="absolute inset-x-0 top-[24%] sm:top-[15%] md:top-[17%] flex justify-center pointer-events-none px-3"
              style={{ zIndex: 2 }}
            >
              <h1
                ref={headingRef}
                className="font-display-auto text-[#09090B]/[0.92] uppercase leading-[0.9] whitespace-nowrap text-center will-change-transform text-[8.4vw] xl:text-[120px]"
              >
                BEYOND RANGE
              </h1>
            </div>

            {/* Centralized Isolated Exploding EV Artifact (z-1 shadow + chassis, z-2 giant text, z-3 battery, z-4 shell, z-5 wheels) */}
            <div
              ref={stageRef}
              className="relative w-full max-w-[1080px] aspect-[16/9] max-h-[74dvh] mx-auto"
              aria-label="Scroll-driven exploded electric vehicle showroom"
            >
              {staticFallback ? (
                <img
                  src="/showroom/static_exploded.webp"
                  alt="Exploded electric vehicle exposing body shell, battery pack, and dual drive motors"
                  className="relative z-10 w-full h-full object-contain pointer-events-none"
                />
              ) : (
                <>
                  {/* Layer 0 (z-1): Pure-Alpha Studio Floor Contact Shadow (zero background box) */}
                  <img
                    src="/showroom/shadow.webp"
                    srcSet="/showroom/shadow_sm.webp 720w, /showroom/shadow.webp 1280w"
                    sizes="(max-width: 640px) 720px, 1080px"
                    alt=""
                    aria-hidden="true"
                    draggable={false}
                    className="er-gpu-layer"
                    style={{ zIndex: 1 }}
                  />

                  {/* Layer 1 (z-1): 100% Isolated Skateboard Chassis + 4 Wheels + Dual E-Drive Motors */}
                  <img
                    src="/showroom/chassis.webp"
                    srcSet="/showroom/chassis_sm.webp 720w, /showroom/chassis.webp 1280w"
                    sizes="(max-width: 640px) 720px, 1080px"
                    alt="Electric vehicle skateboard chassis and dual drive motors"
                    draggable={false}
                    className="er-gpu-layer"
                    style={{ zIndex: 1 }}
                  />

                  {/* Layer 2 (z-3): Isolated Copper-Busbar Battery Pack — rises ABOVE giant backdrop text */}
                  <img
                    ref={batteryRef}
                    src="/showroom/battery.webp"
                    srcSet="/showroom/battery_sm.webp 720w, /showroom/battery.webp 1280w"
                    sizes="(max-width: 640px) 720px, 1080px"
                    alt="Anodized aluminum lithium-ion EV battery pack with copper busbars"
                    draggable={false}
                    className="er-gpu-layer"
                    style={{
                      zIndex: 3,
                      transform: `translate3d(0, ${BATT_TRAVEL_Y_PCT}%, 0)`,
                      opacity: 0,
                    }}
                  />

                  {/* Layer 3 (z-4): Vector-Smooth Chalk-White Body Shell — glides cleanly IN FRONT OF BEYOND RANGE */}
                  <img
                    ref={shellRef}
                    src="/showroom/shell.webp"
                    srcSet="/showroom/shell_sm.webp 720w, /showroom/shell.webp 1280w"
                    sizes="(max-width: 640px) 720px, 1080px"
                    alt="Sculpted chalk-white electric sedan aerodynamic shell"
                    draggable={false}
                    className="er-gpu-layer"
                    style={{
                      zIndex: 4,
                      transform: `translate3d(${SHELL_TRAVEL_X_PCT}%, ${SHELL_TRAVEL_Y_PCT}%, 0)`,
                    }}
                  />

                  {/* Layer 4 (z-5): Isolated Foreground Aero Wheels */}
                  <img
                    src="/showroom/wheels.webp"
                    srcSet="/showroom/wheels_sm.webp 720w, /showroom/wheels.webp 1280w"
                    sizes="(max-width: 640px) 720px, 1080px"
                    alt=""
                    aria-hidden="true"
                    draggable={false}
                    className="er-gpu-layer"
                    style={{ zIndex: 5 }}
                  />

                  {/* Deep-Linked Component Reticle Pins (z-10, pure GPU translate3d tracking) */}
                  <div className="absolute inset-0 z-10 pointer-events-none">
                    {hotspots.map((h) => {
                      const active = h.id === activePin.id;
                      return (
                        <button
                          key={h.id}
                          ref={(el) => {
                            pinElsRef.current[h.id] = el;
                          }}
                          type="button"
                          onClick={() => {
                            stopAutoCycle();
                            setActivePinId(h.id);
                          }}
                          aria-label={`Inspect ${h.name}`}
                          style={{
                            left: `${h.x}%`,
                            top: `${h.y}%`,
                            opacity: 0,
                            pointerEvents: 'none',
                            transform: 'translate3d(-50%, -50%, 0)',
                          }}
                          className="absolute group cursor-pointer transition-opacity duration-200 will-change-transform"
                        >
                          <span className="flex items-center justify-center w-6 h-6">
                            <span
                              className={cn(
                                'w-3.5 h-3.5 rounded-full border transition-colors',
                                active
                                  ? 'bg-[#D97706] border-white shadow-[0_0_0_1.5px_#D97706]'
                                  : 'bg-white/95 border-[#09090B] group-hover:bg-[#09090B]',
                              )}
                            />
                          </span>
                          <span
                            className={cn(
                              'hidden sm:inline-block absolute left-7 top-1/2 -translate-y-1/2 whitespace-nowrap px-2 py-0.5 rounded-[3px] font-mono-num text-[10px] tracking-wider uppercase border',
                              active
                                ? 'bg-[#09090B] text-white border-[#09090B]'
                                : 'bg-white/90 text-[#09090B] border-[#09090B]/15',
                            )}
                          >
                            {h.code} {h.name}
                          </span>
                        </button>
                      );
                    })}
                  </div>
                </>
              )}
            </div>
          </div>

          {/* Single Balanced Bottom Showroom Bar (Zero Slider, Zero Stacked Double Pills) */}
          <div className="relative z-30 w-full max-w-[1440px] mx-auto px-4 sm:px-8 pb-5 sm:pb-7 pt-2 shrink-0">
            <div className="border-t border-[#09090B]/12 pt-3.5 flex flex-wrap items-center justify-between gap-3 text-xs">
              {/* Left: Clean Stage Selector (Zero Slider) */}
              {staticFallback ? (
                <div className="inline-flex flex-wrap items-center gap-1 font-mono-num text-[11px]">
                  {hotspots.map((h) => (
                    <button
                      key={h.id}
                      type="button"
                      onClick={() => setActivePinId(h.id)}
                      className={cn(
                        'px-2.5 py-1 rounded-[4px] uppercase tracking-wider cursor-pointer transition-colors',
                        activePin.id === h.id
                          ? 'bg-[#09090B] text-white font-medium'
                          : 'text-[#52525B] hover:text-[#09090B]',
                      )}
                    >
                      {h.code} {h.name}
                    </button>
                  ))}
                </div>
              ) : (
                <div className="inline-flex items-center gap-0.5 bg-white/75 border border-[#09090B]/10 p-[3px] rounded-[5px] text-[11px] font-mono-num">
                  {(
                    [
                      { idx: 0, p: 0, label: '01 Range', pin: 'aero' },
                      { idx: 1, p: 52, label: '02 Drivetrain', pin: 'drive' },
                      { idx: 2, p: 100, label: '03 Cell Pack', pin: 'battery' },
                    ] as const
                  ).map((item) => {
                    const active = stageBucket === item.idx;
                    return (
                      <button
                        key={item.idx}
                        type="button"
                        onClick={() => jumpToStage(item.p, item.pin)}
                        className={cn(
                          'px-2.5 py-1 rounded-[3px] tracking-wider uppercase cursor-pointer transition-colors whitespace-nowrap',
                          active
                            ? 'bg-[#09090B] text-white font-medium'
                            : 'text-[#52525B] hover:text-[#09090B]',
                        )}
                      >
                        {item.label}
                      </button>
                    );
                  })}
                </div>
              )}

              {/* Center: Live Product Context + Direct Workspace Deep Link */}
              <div className="flex flex-wrap items-center gap-x-2.5 gap-y-1 text-[11px] sm:text-xs">
                <span className="font-mono-num font-semibold text-[#B45309]">{readoutBar.code}</span>
                <span className="font-semibold tracking-wider uppercase text-[#09090B]">{readoutBar.title}</span>
                <span className="text-[#71717A] hidden sm:inline">·</span>
                <span className="font-mono-num text-[#3F3F46] hidden sm:inline">{readoutBar.detail}</span>
                <span className="text-[#71717A]">·</span>
                <button
                  type="button"
                  onClick={() => onEnterWorkspace(readoutBar.page)}
                  className="font-semibold underline underline-offset-2 text-[#09090B] hover:text-[#B45309] cursor-pointer"
                >
                  {readoutBar.cta}
                </button>
              </div>

              {/* Right: Quiet Scroll Indicator */}
              <div
                className={cn(
                  'hidden lg:inline-flex items-center gap-1.5 font-mono-num text-[11px] uppercase tracking-wider text-[#52525B] transition-opacity duration-300',
                  hasScrolled && 'opacity-40',
                )}
              >
                <span>Scroll</span>
                <ArrowDown className="w-3.5 h-3.5" aria-hidden="true" />
              </div>
            </div>
          </div>
        </div>
      </section>

      {/* =================================================================
          SCREEN 2 — CALM SCANDINAVIAN BRIDGE INTO THE WORKSPACE
          ================================================================= */}
      <section className="max-w-[1200px] mx-auto px-4 sm:px-8 py-16 sm:py-24 space-y-10">
        <div className="flex flex-wrap items-end justify-between gap-6">
          <div className="max-w-[600px]">
            <h2 className="text-2xl sm:text-3xl font-medium tracking-tight text-[#09090B] leading-tight">
              From raw trip logs to real EV range.
            </h2>
            <p className="text-sm text-[#52525B] mt-2.5 leading-relaxed">
              Pick from {profileCount || 22} built-in electric vehicles or upload any speed-over-time CSV to
              model aerodynamic drag, battery drain, best cruising speed, and cell voltage balance.
            </p>
          </div>

          <div className="flex flex-wrap items-center gap-2.5 shrink-0">
            <button
              type="button"
              onClick={() => onEnterWorkspace('overview')}
              className="inline-flex items-center gap-1.5 text-xs font-medium bg-[#09090B] hover:bg-[#27272A] text-white px-4 py-2.5 rounded-[5px] transition-colors cursor-pointer"
            >
              <span>Open Workspace</span>
              <ChevronRight className="w-3.5 h-3.5" aria-hidden="true" />
            </button>
            <button
              type="button"
              onClick={() => onEnterWorkspace('telemetry', true)}
              className="inline-flex items-center gap-1.5 text-xs font-medium bg-white hover:bg-[#F4F4F5] text-[#09090B] border border-[#E4E4E7] px-4 py-2.5 rounded-[5px] transition-colors cursor-pointer"
            >
              <Upload className="w-3.5 h-3.5" aria-hidden="true" />
              <span>Upload Trip CSV</span>
            </button>
          </div>
        </div>

        {/* 4-Column Flush Hairline Deep-Link Grid */}
        <div className="grid grid-cols-1 sm:grid-cols-2 lg:grid-cols-4 gap-px bg-[#E4E4E7] border border-[#E4E4E7] rounded-[4px] overflow-hidden">
          {(
            [
              {
                num: '01',
                title: 'Trip Resampling',
                desc: 'Clean uneven GPS speed gaps into smooth second-by-second velocity and acceleration.',
                stat: '74 raw → 541 uniform pts',
                page: 'telemetry' as PageId,
              },
              {
                num: '02',
                title: 'Drain & Reserve',
                desc: 'Track drag, rolling load, regen capture, and exact time to 15% reserve or 0% empty.',
                stat: `${fmtNum(live.rangeKm, 1)} km · ${live.regenEffPct}% regen`,
                page: 'roots' as PageId,
              },
              {
                num: '03',
                title: 'Eco-Speed Finder',
                desc: 'Pinpoint the exact steady speed that maximizes distance for your AC load and payload.',
                stat: `v* ${fmtNum(live.ecoSpeedKmh, 1)} km/h · ${fmtNum(live.steadyMaxKm, 0)} km`,
                page: 'optimizer' as PageId,
              },
              {
                num: '04',
                title: 'Cell Pack Balance',
                desc: 'Solve 2 to 8 cell battery balancing voltages, resistor currents, and thermal losses.',
                stat: 'Residual < 1e-10 · LU solver',
                page: 'lu' as PageId,
              },
            ] as const
          ).map((card) => (
            <button
              key={card.num}
              type="button"
              onClick={() => onEnterWorkspace(card.page)}
              className="group bg-white hover:bg-[#FAFAFA] p-5 text-left flex flex-col justify-between gap-4 transition-colors cursor-pointer"
            >
              <div>
                <div className="flex items-center justify-between text-xs font-mono-num text-[#63636B]">
                  <span>{card.num}</span>
                  <ChevronRight
                    className="w-3.5 h-3.5 text-[#A1A1AA] group-hover:text-[#09090B] transition-colors"
                    aria-hidden="true"
                  />
                </div>
                <div className="mt-3 text-sm font-medium text-[#09090B]">{card.title}</div>
                <p className="mt-1.5 text-xs text-[#63636B] leading-relaxed">{card.desc}</p>
              </div>
              <div className="pt-3 border-t border-[#F4F4F5] font-mono-num text-[11px] text-[#09090B]">
                {card.stat}
              </div>
            </button>
          ))}
        </div>

        <footer className="pt-6 border-t border-[#E4E4E7] flex flex-wrap items-center justify-between gap-3 text-xs text-[#63636B]">
          <span className="font-mono-num">
            {profileCount || 22} Global &amp; Pakistan EV Presets · SQLite History · CSV &amp; Markdown Export
          </span>
          <button
            type="button"
            onClick={() => onEnterWorkspace('errors')}
            className="text-[#09090B] hover:underline underline-offset-2 cursor-pointer"
          >
            Sensor Uncertainty (±{fmtNum(live.errPct, 1)}%) &amp; Saved Runs
          </button>
        </footer>
      </section>
    </div>
  );
}
