import React from 'react';
import { cn } from '../lib/utils';

export interface KPIItem {
  label: string;
  value: string;
  unit?: string;
  sub: string;
  tone?: 'default' | 'green' | 'amber' | 'danger';
}

export function KpiStrip({ items }: { items: KPIItem[] }) {
  const cols =
    items.length === 3
      ? 'grid-cols-1 sm:grid-cols-3'
      : items.length === 2
        ? 'grid-cols-1 sm:grid-cols-2'
        : 'grid-cols-2 lg:grid-cols-4';

  return (
    <div
      className={cn(
        'grid gap-px bg-[#E4E4E7] border border-[#E4E4E7] rounded-[4px] overflow-hidden',
        'max-[47.99rem]:border-x-0 max-[47.99rem]:rounded-none',
        cols,
      )}
    >
      {items.map((item) => (
        <div key={item.label} className="bg-white p-4 min-w-0">
          <div className="text-xs text-[#63636B] truncate">{item.label}</div>
          <div className="mt-1.5 text-2xl font-normal tracking-tight text-[#09090B] font-mono-num leading-none">
            {item.value}
            {item.unit ? <span className="ml-1 text-xs text-[#63636B]">{item.unit}</span> : null}
          </div>
          <div
            className={cn(
              'mt-2 text-xs font-mono-num truncate',
              item.tone === 'green' && 'text-[#15803D]',
              item.tone === 'amber' && 'text-[#B45309]',
              item.tone === 'danger' && 'text-[#B91C1C]',
              (!item.tone || item.tone === 'default') && 'text-[#63636B]',
            )}
          >
            {item.sub}
          </div>
        </div>
      ))}
    </div>
  );
}

export function PageHeader({
  title,
  subtitle,
  action,
}: {
  title: string;
  subtitle: string;
  action?: React.ReactNode;
}) {
  return (
    <div className="flex flex-wrap items-baseline justify-between gap-3 pb-4 border-b border-[#E4E4E7]">
      <div className="min-w-0">
        <h1 className="text-xl sm:text-2xl font-normal tracking-tight text-[#09090B]">{title}</h1>
        <p className="text-xs sm:text-sm text-[#63636B] mt-1">{subtitle}</p>
      </div>
      {action ? <div className="shrink-0">{action}</div> : null}
    </div>
  );
}

export function Panel({
  children,
  className,
}: {
  children: React.ReactNode;
  className?: string;
}) {
  return <section className={cn('er-panel p-4 sm:p-5 min-w-0', className)}>{children}</section>;
}

export function PanelHeader({
  title,
  subtitle,
  right,
}: {
  title: string;
  subtitle?: string;
  right?: React.ReactNode;
}) {
  return (
    <div className="flex flex-wrap items-baseline justify-between gap-2 mb-3.5">
      <div className="min-w-0">
        <h2 className="text-sm font-medium text-[#09090B]">{title}</h2>
        {subtitle ? <p className="text-xs text-[#63636B] mt-0.5">{subtitle}</p> : null}
      </div>
      {right ? <div className="text-xs shrink-0">{right}</div> : null}
    </div>
  );
}

export function SegmentedControl<T extends string>({
  value,
  onChange,
  options,
  ariaLabel,
}: {
  value: T;
  onChange: (val: T) => void;
  options: Array<{ value: T; label: string }>;
  ariaLabel?: string;
}) {
  return (
    <div
      role="group"
      aria-label={ariaLabel}
      className="inline-flex items-center gap-0.5 bg-[#F4F4F5] p-[2px] rounded-[5px]"
    >
      {options.map((opt) => {
        const active = opt.value === value;
        return (
          <button
            key={opt.value}
            type="button"
            onClick={() => onChange(opt.value)}
            aria-pressed={active}
            className={cn(
              'px-2.5 py-1 rounded-[4px] text-xs transition-colors cursor-pointer whitespace-nowrap',
              active
                ? 'bg-white text-[#09090B] font-medium shadow-[0_1px_2px_rgba(0,0,0,0.05)]'
                : 'text-[#63636B] hover:text-[#09090B]',
            )}
          >
            {opt.label}
          </button>
        );
      })}
    </div>
  );
}

export function StudioButton({
  children,
  variant = 'outline',
  size = 'sm',
  className,
  ...props
}: React.ButtonHTMLAttributes<HTMLButtonElement> & {
  variant?: 'outline' | 'solid' | 'ghost' | 'danger';
  size?: 'xs' | 'sm';
}) {
  return (
    <button
      type="button"
      className={cn(
        'inline-flex items-center justify-center gap-1.5 rounded-[5px] font-medium transition-colors cursor-pointer disabled:opacity-50 disabled:cursor-not-allowed',
        size === 'xs' ? 'px-2 py-1 text-xs' : 'px-2.5 py-1.5 text-xs',
        variant === 'outline' && 'bg-white text-[#09090B] border border-[#E4E4E7] hover:bg-[#F4F4F5]',
        variant === 'solid' && 'bg-[#09090B] text-white border border-[#09090B] hover:bg-[#27272A]',
        variant === 'ghost' && 'bg-transparent text-[#52525B] hover:bg-[#F4F4F5] hover:text-[#09090B]',
        variant === 'danger' && 'bg-white text-[#B91C1C] border border-[#FECACA] hover:bg-[#FEF2F2]',
        className,
      )}
      {...props}
    >
      {children}
    </button>
  );
}

export const CHART_TOOLTIP_STYLE: React.CSSProperties = {
  backgroundColor: '#FFFFFF',
  border: '1px solid #E4E4E7',
  borderRadius: '4px',
  fontSize: '12px',
  fontFamily: '"JetBrains Mono", ui-monospace, monospace',
  color: '#09090B',
  padding: '8px 10px',
  boxShadow: '0 4px 12px rgba(0, 0, 0, 0.06)',
};
