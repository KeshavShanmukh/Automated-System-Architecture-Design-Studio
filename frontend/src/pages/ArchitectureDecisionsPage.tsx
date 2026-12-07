import { useCallback, useEffect, useState } from 'react';
import { Download, FilePlus2, Trash2 } from 'lucide-react';
import { ApiError, apiRequest } from '../api/client';
import { useAuthStore } from '../stores/useAuthStore';
import type { ArchitectureDecision, DecisionStatus } from '../types';
import { NEXT_STATUSES, STATUS_STYLES, formatAdrNumber, parseTags } from '../utils/decisionRules';

const STATUSES: DecisionStatus[] = ['proposed', 'accepted', 'rejected', 'deprecated', 'superseded'];

export function ArchitectureDecisionsPage() {
  const { activeProjectId } = useAuthStore();
  const [items, setItems] = useState<ArchitectureDecision[]>([]);
  const [statusFilter, setStatusFilter] = useState('');
  const [search, setSearch] = useState('');
  const [title, setTitle] = useState('');
  const [context, setContext] = useState('');
  const [decision, setDecision] = useState('');
  const [consequences, setConsequences] = useState('');
  const [tags, setTags] = useState('');
  const [supersedes, setSupersedes] = useState('');
  const [msg, setMsg] = useState('');
  const [error, setError] = useState('');

  const load = useCallback(async () => {
    if (!activeProjectId) return;
    const q = new URLSearchParams();
    if (statusFilter) q.set('status_filter', statusFilter);
    if (search) q.set('search', search);
    setItems(await apiRequest<ArchitectureDecision[]>(`/projects/${activeProjectId}/decisions?${q.toString()}`));
  }, [activeProjectId, statusFilter, search]);

  useEffect(() => {
    load().catch((e) => setError(e instanceof Error ? e.message : 'Failed to load decisions'));
  }, [load]);

  async function guarded(action: () => Promise<void>, ok: string) {
    setError('');
    try {
      await action();
      setMsg(ok);
      await load();
    } catch (e) {
      setMsg('');
      setError(e instanceof ApiError ? e.message : 'Request failed');
    }
  }

  function create(e: React.FormEvent) {
    e.preventDefault();
    if (!activeProjectId) return;
    guarded(async () => {
      await apiRequest(`/projects/${activeProjectId}/decisions`, {
        method: 'POST',
        body: JSON.stringify({
          title,
          context,
          decision,
          consequences,
          tags: parseTags(tags),
          supersedes_id: supersedes || null,
        }),
      });
      setTitle('');
      setContext('');
      setDecision('');
      setConsequences('');
      setTags('');
      setSupersedes('');
    }, 'Decision recorded.');
  }

  const base = `/projects/${activeProjectId}/decisions`;
  const accepted = items.filter((d) => d.status === 'accepted');

  async function downloadLog() {
    const res = await fetch(`/api/v1${base}/export`, { credentials: 'include' });
    const blob = await res.blob();
    const a = document.createElement('a');
    a.href = URL.createObjectURL(blob);
    a.download = 'architecture-decision-log.md';
    a.click();
    URL.revokeObjectURL(a.href);
  }

  return (
    <div className="space-y-6">
      <div className="flex items-start justify-between gap-4">
        <div>
          <h1 className="text-2xl font-bold">Architecture Decision Records</h1>
          <p className="text-sm text-slate-500 dark:text-slate-400">
            Capture why decisions were made, track their lifecycle, and export the log as Markdown.
          </p>
        </div>
        <button
          onClick={downloadLog}
          disabled={!activeProjectId}
          className="px-3 py-2 rounded-lg border border-slate-700 text-xs flex items-center gap-2 hover:bg-slate-800"
        >
          <Download className="w-4 h-4" /> Export log
        </button>
      </div>

      {msg && <div className="p-3 rounded-lg bg-emerald-500/10 border border-emerald-500/30 text-emerald-400 text-xs">{msg}</div>}
      {error && <div role="alert" className="p-3 rounded-lg bg-rose-500/10 border border-rose-500/30 text-rose-400 text-xs">{error}</div>}
      {!activeProjectId && <p className="text-sm text-slate-400">Select a project in the Workspace first.</p>}

      <form onSubmit={create} className="p-4 rounded-2xl border border-slate-800 bg-white dark:bg-slate-900 grid gap-3 md:grid-cols-2">
        <input required minLength={3} value={title} onChange={(e) => setTitle(e.target.value)} placeholder="Decision title" className="md:col-span-2 rounded-lg border border-slate-700 bg-transparent px-3 py-2 text-sm" />
        <textarea value={context} onChange={(e) => setContext(e.target.value)} placeholder="Context: what forces are at play?" rows={3} className="rounded-lg border border-slate-700 bg-transparent px-3 py-2 text-sm" />
        <textarea value={decision} onChange={(e) => setDecision(e.target.value)} placeholder="Decision: what did we choose?" rows={3} className="rounded-lg border border-slate-700 bg-transparent px-3 py-2 text-sm" />
        <textarea value={consequences} onChange={(e) => setConsequences(e.target.value)} placeholder="Consequences: trade-offs and follow-ups" rows={3} className="rounded-lg border border-slate-700 bg-transparent px-3 py-2 text-sm" />
        <div className="space-y-3">
          <input value={tags} onChange={(e) => setTags(e.target.value)} placeholder="Tags (comma separated)" className="w-full rounded-lg border border-slate-700 bg-transparent px-3 py-2 text-sm" />
          <select value={supersedes} onChange={(e) => setSupersedes(e.target.value)} className="w-full rounded-lg border border-slate-700 bg-slate-950 px-3 py-2 text-sm">
            <option value="">Does not supersede anything</option>
            {accepted.map((d) => (
              <option key={d.id} value={d.id}>Supersedes {formatAdrNumber(d.number)}: {d.title}</option>
            ))}
          </select>
        </div>
        <button type="submit" disabled={!activeProjectId} className="md:col-span-2 px-4 py-2 rounded-lg bg-brand-600 text-white text-sm font-semibold flex items-center justify-center gap-2">
          <FilePlus2 className="w-4 h-4" /> Record decision
        </button>
      </form>

      <div className="flex flex-wrap gap-3">
        <input value={search} onChange={(e) => setSearch(e.target.value)} placeholder="Search decisions..." className="rounded-lg border border-slate-700 bg-transparent px-3 py-1.5 text-xs" />
        <select value={statusFilter} onChange={(e) => setStatusFilter(e.target.value)} className="rounded-lg border border-slate-700 bg-slate-950 px-2.5 py-1.5 text-xs">
          <option value="">All statuses</option>
          {STATUSES.map((s) => <option key={s} value={s}>{s}</option>)}
        </select>
      </div>

      <div className="space-y-3">
        {items.length === 0 && <p className="text-sm text-slate-400">No decisions yet.</p>}
        {items.map((d) => (
          <article key={d.id} className="p-4 rounded-xl border border-slate-800 bg-white dark:bg-slate-900 space-y-2">
            <div className="flex items-center justify-between gap-3">
              <h2 className="font-semibold text-sm">
                <span className="text-slate-400 mr-2">{formatAdrNumber(d.number)}</span>
                {d.title}
              </h2>
              <span className={`px-2 py-0.5 rounded-full border text-[11px] ${STATUS_STYLES[d.status]}`}>{d.status}</span>
            </div>
            {d.decision && <p className="text-xs text-slate-300">{d.decision}</p>}
            {d.tags.length > 0 && (
              <div className="flex gap-1.5 flex-wrap">
                {d.tags.map((t) => <span key={t} className="text-[11px] px-1.5 py-0.5 rounded bg-slate-800 text-slate-300">#{t}</span>)}
              </div>
            )}
            <div className="flex gap-2 pt-1">
              {NEXT_STATUSES[d.status].map((next) => (
                <button
                  key={next}
                  onClick={() => guarded(() => apiRequest(`${base}/${d.id}/status`, { method: 'POST', body: JSON.stringify({ status: next }) }).then(() => undefined), `Marked ${next}.`)}
                  className="px-2.5 py-1 rounded-lg border border-slate-700 text-xs hover:bg-slate-800"
                >
                  Mark {next}
                </button>
              ))}
              {d.status === 'proposed' && (
                <button
                  onClick={() => guarded(() => apiRequest(`${base}/${d.id}`, { method: 'DELETE' }), 'Decision deleted.')}
                  className="px-2.5 py-1 rounded-lg border border-rose-500/40 text-rose-400 text-xs flex items-center gap-1 hover:bg-rose-500/10"
                >
                  <Trash2 className="w-3 h-3" /> Delete
                </button>
              )}
            </div>
          </article>
        ))}
      </div>
    </div>
  );
}
