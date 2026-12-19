import { clsx, type ClassValue } from 'clsx';
import { twMerge } from 'tailwind-merge';

export function cn(...inputs: ClassValue[]) {
  return twMerge(clsx(inputs));
}

export function fmtNum(val: number | null | undefined, digits = 2, fallback = '—'): string {
  if (val === null || val === undefined || !Number.isFinite(val)) return fallback;
  return val.toFixed(digits);
}

export function fmtSci(val: number | null | undefined, digits = 2, fallback = '—'): string {
  if (val === null || val === undefined || !Number.isFinite(val)) return fallback;
  if (val === 0) return '0.00e+00';
  return val.toExponential(digits);
}
