import type { DecisionStatus } from '../types';

/** Mirrors backend ALLOWED_TRANSITIONS; 'superseded' is only reachable by creating a superseding ADR. */
export const NEXT_STATUSES: Record<DecisionStatus, DecisionStatus[]> = {
  proposed: ['accepted', 'rejected'],
  accepted: ['deprecated'],
  rejected: [],
  deprecated: [],
  superseded: [],
};

export const STATUS_STYLES: Record<DecisionStatus, string> = {
  proposed: 'bg-amber-500/10 text-amber-400 border-amber-500/30',
  accepted: 'bg-emerald-500/10 text-emerald-400 border-emerald-500/30',
  rejected: 'bg-rose-500/10 text-rose-400 border-rose-500/30',
  deprecated: 'bg-slate-500/10 text-slate-400 border-slate-500/30',
  superseded: 'bg-violet-500/10 text-violet-400 border-violet-500/30',
};

export function formatAdrNumber(n: number): string {
  return `ADR-${String(n).padStart(4, '0')}`;
}

export function parseTags(raw: string): string[] {
  const out: string[] = [];
  for (const part of raw.split(',')) {
    const t = part.trim().toLowerCase();
    if (t && !out.includes(t)) out.push(t);
  }
  return out.slice(0, 20);
}

export function canEditCore(status: DecisionStatus): boolean {
  return status === 'proposed';
}
