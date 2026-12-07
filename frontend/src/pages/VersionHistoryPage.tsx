import { useEffect, useState } from 'react';
import { GitBranch, RotateCcw } from 'lucide-react';
import { apiRequest } from '../api/client';
import { useAuthStore } from '../stores/useAuthStore';
import type { ArchitectureVersion } from '../types';

export function VersionHistoryPage() {
  const { activeProjectId } = useAuthStore();
  const [versions, setVersions] = useState<ArchitectureVersion[]>([]);
  const [tag, setTag] = useState('v1.0');
  const [summary, setSummary] = useState('');
  const [compareA, setCompareA] = useState('');
  const [compareB, setCompareB] = useState('');
  const [diff, setDiff] = useState<{
    added_components: string[];
    removed_components: string[];
    added_connections: string[];
    removed_connections: string[];
  } | null>(null);
  const [msg, setMsg] = useState('');

  async function load() {
    if (!activeProjectId) return;
    const rows = await apiRequest<ArchitectureVersion[]>(`/projects/${activeProjectId}/versions`);
    setVersions(rows);
  }

  useEffect(() => {
    load();
  }, [activeProjectId]);

  async function createSnapshot(e: React.FormEvent) {
    e.preventDefault();
    if (!activeProjectId) return;
    await apiRequest(`/projects/${activeProjectId}/versions`, {
      method: 'POST',
      body: JSON.stringify({ tag, change_summary: summary }),
    });
    setSummary('');
    setMsg('Snapshot created.');
    await load();
  }

  async function restore(id: string) {
    await apiRequest(`/versions/${id}/restore`, { method: 'POST' });
    setMsg('Architecture version restored into active diagrams.');
  }

  async function compare() {
    if (!compareA || !compareB) return;
    const res = await apiRequest<{
      added_components: string[];
      removed_components: string[];
      added_connections: string[];
      removed_connections: string[];
    }>(`/versions/compare?version_a_id=${compareA}&version_b_id=${compareB}`);
    setDiff(res);
  }

  return (
    <div className="space-y-6">
      <div>
        <h1 className="text-2xl font-bold">Architecture Version Control</h1>
        <p className="text-sm text-slate-500 dark:text-slate-400">
          Create immutable snapshots, compare structural diffs, and restore previous architectures.
        </p>
      </div>

      {msg && <div className="p-3 rounded-lg bg-emerald-500/10 border border-emerald-500/30 text-emerald-400 text-xs">{msg}</div>}

      <form onSubmit={createSnapshot} className="p-4 rounded-2xl border border-slate-800 bg-white dark:bg-slate-900 flex flex-wrap gap-3 items-end">
        <div>
          <label className="block text-xs text-slate-400 mb-1">Version Tag</label>
          <input value={tag} onChange={(e) => setTag(e.target.value)} className="w-28 rounded-lg border border-slate-700 bg-transparent px-3 py-2 text-sm" />
        </div>
        <div className="flex-1 min-w-[240px]">
          <label className="block text-xs text-slate-400 mb-1">Change Summary</label>
          <input required value={summary} onChange={(e) => setSummary(e.target.value)} placeholder="Describe architectural changes..." className="w-full rounded-lg border border-slate-700 bg-transparent px-3 py-2 text-sm" />
        </div>
        <button type="submit" disabled={!activeProjectId} className="px-4 py-2 rounded-lg bg-brand-600 text-white text-sm font-semibold flex items-center gap-2">
          <GitBranch className="w-4 h-4" /> Create Snapshot
        </button>
      </form>

      <div className="p-4 rounded-2xl border border-slate-800 bg-white dark:bg-slate-900 flex flex-wrap gap-3 items-center">
        <span className="text-xs font-semibold">Compare Versions:</span>
        <select value={compareA} onChange={(e) => setCompareA(e.target.value)} className="rounded-lg border border-slate-700 bg-slate-950 px-2.5 py-1.5 text-xs">
          <option value="">Baseline...</option>
          {versions.map((v) => <option key={v.id} value={v.id}>v{v.version_number} ({v.tag})</option>)}
        </select>
        <select value={compareB} onChange={(e) => setCompareB(e.target.value)} className="rounded-lg border border-slate-700 bg-slate-950 px-2.5 py-1.5 text-xs">
          <option value="">Target...</option>
          {versions.map((v) => <option key={v.id} value={v.id}>v{v.version_number} ({v.tag})</option>)}
        </select>
        <button onClick={compare} className="px-3 py-1.5 rounded-lg bg-slate-800 text-white text-xs">Compare Diff</button>
      </div>

      {diff && (
        <div className="p-4 rounded-xl border border-brand-500/40 bg-brand-500/5 text-xs space-y-1">
          <p className="text-emerald-400">+ Added Components: {diff.added_components.join(', ') || 'None'}</p>
          <p className="text-rose-400">- Removed Components: {diff.removed_components.join(', ') || 'None'}</p>
          <p className="text-emerald-300">+ Added Connections: {diff.added_connections.join(', ') || 'None'}</p>
          <p className="text-rose-300">- Removed Connections: {diff.removed_connections.join(', ') || 'None'}</p>
        </div>
      )}

      <div className="space-y-3">
        {versions.map((v) => (
          <div key={v.id} className="p-4 rounded-xl border border-slate-800 bg-white dark:bg-slate-900 flex items-center justify-between">
            <div>
              <p className="font-semibold text-sm">
                Version #{v.version_number} {v.tag && <span className="text-brand-400">({v.tag})</span>}
              </p>
              <p className="text-xs text-slate-400 mt-0.5">{v.change_summary}</p>
            </div>
            <button onClick={() => restore(v.id)} className="px-3 py-1.5 rounded-lg border border-slate-700 hover:bg-slate-800 text-xs flex items-center gap-1.5">
              <RotateCcw className="w-3.5 h-3.5" /> Restore
            </button>
          </div>
        ))}
      </div>
    </div>
  );
}
