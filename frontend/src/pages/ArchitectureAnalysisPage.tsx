import { useEffect, useState } from 'react';
import { Activity, CheckCircle2, Play } from 'lucide-react';
import { apiRequest } from '../api/client';
import { useAuthStore } from '../stores/useAuthStore';
import type { AnalysisResult } from '../types';

const SEVERITY_BADGE: Record<string, string> = {
  critical: 'bg-rose-500/15 text-rose-400 border-rose-500/30',
  high: 'bg-orange-500/15 text-orange-400 border-orange-500/30',
  medium: 'bg-amber-500/15 text-amber-400 border-amber-500/30',
  low: 'bg-sky-500/15 text-sky-400 border-sky-500/30',
  info: 'bg-slate-500/15 text-slate-400 border-slate-500/30',
};

export function ArchitectureAnalysisPage() {
  const { activeProjectId } = useAuthStore();
  const [diagrams, setDiagrams] = useState<{ id: string; name: string }[]>([]);
  const [selectedDiag, setSelectedDiag] = useState('');
  const [analyses, setAnalyses] = useState<AnalysisResult[]>([]);
  const [selected, setSelected] = useState<AnalysisResult | null>(null);
  const [compareTarget, setCompareTarget] = useState('');
  const [diff, setDiff] = useState<{ health_score_delta: number; resolved_issues: string[]; new_issues: string[] } | null>(null);

  async function refresh() {
    if (!activeProjectId) return;
    const [diags, hist] = await Promise.all([
      apiRequest<{ id: string; name: string }[]>(`/projects/${activeProjectId}/diagrams`),
      apiRequest<AnalysisResult[]>(`/projects/${activeProjectId}/analyses`),
    ]);
    setDiagrams(diags);
    if (!selectedDiag && diags.length > 0) setSelectedDiag(diags[0].id);
    setAnalyses(hist);
    if (hist.length > 0) setSelected(hist[0]);
  }

  useEffect(() => {
    refresh();
  }, [activeProjectId]);

  async function runAnalysis() {
    if (!selectedDiag) return;
    const res = await apiRequest<AnalysisResult>(`/diagrams/${selectedDiag}/analyze`, { method: 'POST' });
    setSelected(res);
    await refresh();
  }

  async function updateIssueStatus(issueId: string, status: 'open' | 'acknowledged' | 'resolved') {
    await apiRequest(`/issues/${issueId}`, { method: 'PATCH', body: JSON.stringify({ status }) });
    await refresh();
  }

  async function handleCompare() {
    if (!selected || !compareTarget) return;
    const res = await apiRequest<{ health_score_delta: number; resolved_issues: string[]; new_issues: string[] }>(
      `/analyses/compare?before_id=${compareTarget}&after_id=${selected.id}`,
    );
    setDiff(res);
  }

  return (
    <div className="space-y-6">
      <div className="flex flex-wrap items-center justify-between gap-4">
        <div>
          <h1 className="text-2xl font-bold">Automated Architecture Analysis</h1>
          <p className="text-sm text-slate-500 dark:text-slate-400">
            Deterministic rule-based inspection of cycles, coupling, SPOFs, security boundaries, and bottlenecks.
          </p>
        </div>
        <div className="flex items-center gap-2">
          <select
            value={selectedDiag}
            onChange={(e) => setSelectedDiag(e.target.value)}
            className="rounded-lg border border-slate-300 dark:border-slate-700 bg-white dark:bg-slate-900 px-3 py-2 text-sm"
          >
            {diagrams.map((d) => (
              <option key={d.id} value={d.id}>
                {d.name}
              </option>
            ))}
          </select>
          <button
            onClick={runAnalysis}
            disabled={!selectedDiag}
            className="px-4 py-2 rounded-lg bg-brand-600 hover:bg-brand-500 text-white text-sm font-semibold flex items-center gap-2 disabled:opacity-50"
          >
            <Play className="w-4 h-4" /> Run Analysis
          </button>
        </div>
      </div>

      {selected ? (
        <>
          <div className="grid sm:grid-cols-4 gap-4">
            <div className="p-5 rounded-2xl border border-slate-200 dark:border-slate-800 bg-white dark:bg-slate-900">
              <p className="text-xs text-slate-500">Health Score</p>
              <p className="text-3xl font-bold mt-1 text-brand-400">{selected.health_score}/100</p>
            </div>
            <div className="p-5 rounded-2xl border border-slate-200 dark:border-slate-800 bg-white dark:bg-slate-900">
              <p className="text-xs text-slate-500">Risk Classification</p>
              <p className="text-2xl font-bold mt-1 uppercase">{selected.risk_level}</p>
            </div>
            <div className="p-5 rounded-2xl border border-slate-200 dark:border-slate-800 bg-white dark:bg-slate-900">
              <p className="text-xs text-slate-500">Findings</p>
              <p className="text-3xl font-bold mt-1">{selected.issues.length}</p>
            </div>
            <div className="p-5 rounded-2xl border border-slate-200 dark:border-slate-800 bg-white dark:bg-slate-900">
              <p className="text-xs text-slate-500">Compare With Baseline</p>
              <div className="flex gap-1 mt-2">
                <select
                  value={compareTarget}
                  onChange={(e) => setCompareTarget(e.target.value)}
                  className="flex-1 rounded border border-slate-700 bg-slate-950 px-2 py-1 text-xs"
                >
                  <option value="">Select run...</option>
                  {analyses
                    .filter((a) => a.id !== selected.id)
                    .map((a) => (
                      <option key={a.id} value={a.id}>
                        {a.health_score}/100 ({new Date(a.created_at).toLocaleTimeString()})
                      </option>
                    ))}
                </select>
                <button onClick={handleCompare} className="px-2 py-1 rounded bg-slate-800 text-xs">
                  Diff
                </button>
              </div>
            </div>
          </div>

          {diff && (
            <div className="p-4 rounded-xl border border-brand-500/40 bg-brand-500/5 text-xs space-y-1">
              <p className="font-semibold">
                Before-and-After Comparison: Health Score Delta {diff.health_score_delta >= 0 ? '+' : ''}
                {diff.health_score_delta}
              </p>
              <p className="text-emerald-400">Resolved: {diff.resolved_issues.join(', ') || 'None'}</p>
              <p className="text-rose-400">New: {diff.new_issues.join(', ') || 'None'}</p>
            </div>
          )}

          <div className="space-y-3">
            {selected.issues.map((issue) => (
              <div key={issue.id} className="p-5 rounded-2xl border border-slate-200 dark:border-slate-800 bg-white dark:bg-slate-900">
                <div className="flex flex-wrap items-center justify-between gap-2">
                  <div className="flex items-center gap-2">
                    <span className={`text-[11px] uppercase font-bold px-2.5 py-0.5 rounded-full border ${SEVERITY_BADGE[issue.severity]}`}>
                      {issue.severity}
                    </span>
                    <span className="text-xs font-mono text-slate-400">{issue.rule_code}</span>
                    <h3 className="font-semibold text-sm">{issue.title}</h3>
                  </div>
                  <select
                    value={issue.status}
                    onChange={(e) => updateIssueStatus(issue.id, e.target.value as 'open' | 'acknowledged' | 'resolved')}
                    className="rounded-lg border border-slate-700 bg-slate-950 px-2 py-1 text-xs"
                  >
                    <option value="open">Open</option>
                    <option value="acknowledged">Acknowledged</option>
                    <option value="resolved">Resolved</option>
                  </select>
                </div>
                <p className="text-sm text-slate-600 dark:text-slate-300 mt-2">{issue.description}</p>
                {issue.affected_components.length > 0 && (
                  <p className="text-xs text-slate-400 mt-1">
                    Affected: {issue.affected_components.join(', ')}
                  </p>
                )}
                <div className="mt-3 p-3 rounded-xl bg-emerald-500/5 border border-emerald-500/20 text-xs text-emerald-300 flex items-start gap-2">
                  <CheckCircle2 className="w-4 h-4 shrink-0 mt-0.5" />
                  <span>
                    <strong>Suggested Improvement:</strong> {issue.remediation}
                  </span>
                </div>
              </div>
            ))}
          </div>
        </>
      ) : (
        <div className="p-8 rounded-2xl border border-dashed border-slate-700 text-center text-sm text-slate-400">
          <Activity className="w-8 h-8 mx-auto mb-2 opacity-50" />
          Select a diagram above and click "Run Analysis" to inspect architectural health.
        </div>
      )}
    </div>
  );
}
