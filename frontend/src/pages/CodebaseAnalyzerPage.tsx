import { useEffect, useState } from 'react';
import { useNavigate } from 'react-router-dom';
import { FileCode2, FolderSearch, GitGraph, Github, Upload } from 'lucide-react';
import { apiRequest } from '../api/client';
import { useAuthStore } from '../stores/useAuthStore';
import type { CodebaseScan } from '../types';
import { isValidGithubRepo } from '../utils/githubRepo';

export function CodebaseAnalyzerPage() {
  const navigate = useNavigate();
  const { activeProjectId } = useAuthStore();
  const [scans, setScans] = useState<CodebaseScan[]>([]);
  const [selected, setSelected] = useState<CodebaseScan | null>(null);
  const [localPath, setLocalPath] = useState('');
  const [githubRepo, setGithubRepo] = useState('');
  const [githubRef, setGithubRef] = useState('');
  const [error, setError] = useState('');
  const [busy, setBusy] = useState(false);

  async function loadScans() {
    if (!activeProjectId) return;
    const rows = await apiRequest<CodebaseScan[]>(`/projects/${activeProjectId}/codebase/scans`);
    setScans(rows);
    if (rows.length > 0 && !selected) setSelected(rows[0]);
  }

  useEffect(() => {
    loadScans();
  }, [activeProjectId]);

  async function handleZipUpload(e: React.ChangeEvent<HTMLInputElement>) {
    const file = e.target.files?.[0];
    if (!file || !activeProjectId) return;
    setError('');
    setBusy(true);
    try {
      const form = new FormData();
      form.append('file', file);
      const scan = await apiRequest<CodebaseScan>(`/projects/${activeProjectId}/codebase/upload-zip`, {
        method: 'POST',
        body: form,
      });
      setSelected(scan);
      await loadScans();
    } catch (err) {
      setError(err instanceof Error ? err.message : 'ZIP scan failed.');
    } finally {
      setBusy(false);
    }
  }

  async function handleLocalScan(e: React.FormEvent) {
    e.preventDefault();
    if (!activeProjectId || !localPath.trim()) return;
    setError('');
    setBusy(true);
    try {
      const scan = await apiRequest<CodebaseScan>(`/projects/${activeProjectId}/codebase/scan-local`, {
        method: 'POST',
        body: JSON.stringify({ local_path: localPath }),
      });
      setSelected(scan);
      await loadScans();
    } catch (err) {
      setError(err instanceof Error ? err.message : 'Local path scan failed.');
    } finally {
      setBusy(false);
    }
  }

  async function handleGithubScan(e: React.FormEvent) {
    e.preventDefault();
    if (!activeProjectId || !isValidGithubRepo(githubRepo)) {
      setError("Enter a GitHub repository as 'owner/repo' or a github.com URL.");
      return;
    }
    setError('');
    setBusy(true);
    try {
      const scan = await apiRequest<CodebaseScan>(`/projects/${activeProjectId}/codebase/scan-github`, {
        method: 'POST',
        body: JSON.stringify({ repo: githubRepo.trim(), ref: githubRef.trim() || null }),
      });
      setSelected(scan);
      await loadScans();
    } catch (err) {
      setError(err instanceof Error ? err.message : 'GitHub scan failed.');
    } finally {
      setBusy(false);
    }
  }

  async function convertToDiagram() {
    if (!selected) return;
    await apiRequest(`/codebase/scans/${selected.id}/to-diagram`, { method: 'POST' });
    navigate('/studio');
  }

  return (
    <div className="space-y-6">
      <div>
        <h1 className="text-2xl font-bold">Codebase Architecture Analyzer</h1>
        <p className="text-sm text-slate-500 dark:text-slate-400">
          Static, non-executing analysis across Python, Java, JS, TS, C, C++, C#, Go, PHP, and Ruby.
        </p>
      </div>

      {error && <div className="p-3 rounded-lg bg-rose-500/10 border border-rose-500/30 text-rose-400 text-xs">{error}</div>}

      <div className="grid md:grid-cols-2 gap-4">
        <label className="cursor-pointer p-5 rounded-2xl border border-dashed border-slate-700 bg-white dark:bg-slate-900 flex items-center gap-4 hover:border-brand-500">
          <Upload className="w-6 h-6 text-brand-400" />
          <div>
            <p className="font-semibold text-sm">{busy ? 'Analyzing Archive...' : 'Upload Repository ZIP Archive'}</p>
            <p className="text-xs text-slate-400">Protected against zip-slip & zip-bombs • Never executes code</p>
          </div>
          <input type="file" accept=".zip" className="hidden" onChange={handleZipUpload} disabled={busy || !activeProjectId} />
        </label>

        <form onSubmit={handleLocalScan} className="p-5 rounded-2xl border border-slate-200 dark:border-slate-800 bg-white dark:bg-slate-900 flex items-center gap-2">
          <FolderSearch className="w-5 h-5 text-slate-400 shrink-0" />
          <input
            type="text"
            value={localPath}
            onChange={(e) => setLocalPath(e.target.value)}
            placeholder="Or enter local repository folder path..."
            className="flex-1 rounded-lg border border-slate-700 bg-transparent px-3 py-2 text-xs"
          />
          <button type="submit" disabled={busy || !activeProjectId} className="px-4 py-2 rounded-lg bg-brand-600 text-white text-xs font-semibold">
            Scan Path
          </button>
        </form>
      </div>

      <form onSubmit={handleGithubScan} className="p-5 rounded-2xl border border-slate-200 dark:border-slate-800 bg-white dark:bg-slate-900 flex flex-wrap items-center gap-2">
        <Github className="w-5 h-5 text-slate-400 shrink-0" />
        <input
          type="text"
          value={githubRepo}
          onChange={(e) => setGithubRepo(e.target.value)}
          placeholder="Public GitHub repo: owner/repo or URL"
          aria-label="GitHub repository"
          className="flex-1 min-w-[220px] rounded-lg border border-slate-700 bg-transparent px-3 py-2 text-xs"
        />
        <input
          type="text"
          value={githubRef}
          onChange={(e) => setGithubRef(e.target.value)}
          placeholder="Branch/tag (optional)"
          aria-label="Branch or tag"
          className="w-44 rounded-lg border border-slate-700 bg-transparent px-3 py-2 text-xs"
        />
        <button type="submit" disabled={busy || !activeProjectId} className="px-4 py-2 rounded-lg bg-brand-600 text-white text-xs font-semibold">
          Scan GitHub
        </button>
      </form>

      {selected ? (
        <div className="space-y-4">
          <div className="flex flex-wrap items-center justify-between gap-3">
            <div className="flex items-center gap-3">
              <FileCode2 className="w-5 h-5 text-brand-400" />
              <span className="font-semibold text-sm">{selected.source_label}</span>
              <span className="text-xs text-slate-400">
                {selected.total_files} files • {selected.total_loc} LOC • Avg Maintainability: {selected.report.average_maintainability_index}
              </span>
            </div>
            <div className="flex gap-2">
              <select
                value={selected.id}
                onChange={(e) => setSelected(scans.find((s) => s.id === e.target.value) || null)}
                className="rounded-lg border border-slate-700 bg-slate-900 px-2.5 py-1.5 text-xs"
              >
                {scans.map((s) => (
                  <option key={s.id} value={s.id}>
                    {s.source_label} ({s.total_files} files)
                  </option>
                ))}
              </select>
              <button onClick={convertToDiagram} className="px-3 py-1.5 rounded-lg bg-emerald-600 text-white text-xs font-semibold flex items-center gap-1.5">
                <GitGraph className="w-3.5 h-3.5" /> Generate Architecture Diagram
              </button>
            </div>
          </div>

          <div className="grid md:grid-cols-3 gap-4">
            <div className="p-4 rounded-xl border border-slate-800 bg-white dark:bg-slate-900">
              <h3 className="text-xs font-semibold uppercase text-slate-400 mb-2">Languages Detected</h3>
              {Object.entries(selected.languages).map(([lang, st]) => (
                <div key={lang} className="flex justify-between text-xs py-1">
                  <span>{lang}</span>
                  <span>{st.files} files ({st.loc} LOC)</span>
                </div>
              ))}
            </div>
            <div className="p-4 rounded-xl border border-slate-800 bg-white dark:bg-slate-900">
              <h3 className="text-xs font-semibold uppercase text-slate-400 mb-2">Circular Imports</h3>
              {selected.report.circular_imports.length === 0 ? (
                <p className="text-xs text-emerald-400">No circular imports detected.</p>
              ) : (
                selected.report.circular_imports.map((c, idx) => (
                  <p key={idx} className="text-xs text-rose-400 py-0.5">{c.join(' -> ')}</p>
                ))
              )}
            </div>
            <div className="p-4 rounded-xl border border-slate-800 bg-white dark:bg-slate-900">
              <h3 className="text-xs font-semibold uppercase text-slate-400 mb-2">Architectural Violations ({selected.report.violations.length})</h3>
              <div className="max-h-32 overflow-y-auto space-y-1">
                {selected.report.violations.map((v, i) => (
                  <p key={i} className="text-xs text-amber-300">{v.message}</p>
                ))}
              </div>
            </div>
          </div>

          <div className="rounded-2xl border border-slate-800 bg-white dark:bg-slate-900 overflow-x-auto">
            <table className="w-full text-xs text-left">
              <thead className="border-b border-slate-800 text-slate-400">
                <tr>
                  <th className="p-3">Module Path</th>
                  <th className="p-3">Language</th>
                  <th className="p-3">LOC</th>
                  <th className="p-3">Classes</th>
                  <th className="p-3">Functions</th>
                  <th className="p-3">Complexity</th>
                  <th className="p-3">Maintainability</th>
                </tr>
              </thead>
              <tbody className="divide-y divide-slate-800">
                {selected.report.modules.map((m) => (
                  <tr key={m.path}>
                    <td className="p-3 font-mono">{m.path}</td>
                    <td className="p-3">{m.language}</td>
                    <td className="p-3">{m.loc}</td>
                    <td className="p-3">{m.classes.length}</td>
                    <td className="p-3">{m.functions.length}</td>
                    <td className="p-3">{m.avg_complexity}</td>
                    <td className="p-3">{m.maintainability_index}</td>
                  </tr>
                ))}
              </tbody>
            </table>
          </div>
        </div>
      ) : null}
    </div>
  );
}
