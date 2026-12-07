import { useEffect, useState } from 'react';
import { apiRequest } from '../api/client';
import { useAuthStore } from '../stores/useAuthStore';
import type { DependencyExplorerReport } from '../types';

export function DependencyExplorerPage() {
  const { activeProjectId } = useAuthStore();
  const [diagrams, setDiagrams] = useState<{ id: string; name: string }[]>([]);
  const [selectedDiag, setSelectedDiag] = useState('');
  const [report, setReport] = useState<DependencyExplorerReport | null>(null);

  useEffect(() => {
    if (!activeProjectId) return;
    apiRequest<{ id: string; name: string }[]>(`/projects/${activeProjectId}/diagrams`).then((rows) => {
      setDiagrams(rows);
      if (rows.length > 0) setSelectedDiag(rows[0].id);
    });
  }, [activeProjectId]);

  useEffect(() => {
    if (!selectedDiag) return;
    apiRequest<DependencyExplorerReport>(`/diagrams/${selectedDiag}/dependencies`).then(setReport);
  }, [selectedDiag]);

  return (
    <div className="space-y-6">
      <div className="flex items-center justify-between gap-4">
        <div>
          <h1 className="text-2xl font-bold">Software Dependency Explorer</h1>
          <p className="text-sm text-slate-500 dark:text-slate-400">
            Graph metrics, fan-in/fan-out instability, cycles, dependency depth, and orphan detection.
          </p>
        </div>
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
      </div>

      {report && (
        <>
          <div className="grid sm:grid-cols-5 gap-4">
            <div className="p-4 rounded-xl border border-slate-800 bg-white dark:bg-slate-900">
              <p className="text-xs text-slate-400">Nodes / Edges</p>
              <p className="text-xl font-bold mt-1">{report.node_count} / {report.edge_count}</p>
            </div>
            <div className="p-4 rounded-xl border border-slate-800 bg-white dark:bg-slate-900">
              <p className="text-xs text-slate-400">Max Depth</p>
              <p className="text-xl font-bold mt-1">{report.max_depth}</p>
            </div>
            <div className="p-4 rounded-xl border border-slate-800 bg-white dark:bg-slate-900">
              <p className="text-xs text-slate-400">Cycles</p>
              <p className="text-xl font-bold mt-1 text-rose-400">{report.cycles.length}</p>
            </div>
            <div className="p-4 rounded-xl border border-slate-800 bg-white dark:bg-slate-900">
              <p className="text-xs text-slate-400">Coupling Index</p>
              <p className="text-xl font-bold mt-1">{report.overall_coupling_index}</p>
            </div>
            <div className="p-4 rounded-xl border border-slate-800 bg-white dark:bg-slate-900">
              <p className="text-xs text-slate-400">Risk Score</p>
              <p className="text-xl font-bold mt-1 text-amber-400">{report.overall_risk_score}</p>
            </div>
          </div>

          {report.cycles.length > 0 && (
            <div className="p-4 rounded-xl border border-rose-500/40 bg-rose-500/10 text-xs text-rose-300">
              <strong>Circular Dependency Paths:</strong>{' '}
              {report.cycles.map((c) => c.join(' -> ')).join(' | ')}
            </div>
          )}

          <div className="rounded-2xl border border-slate-200 dark:border-slate-800 bg-white dark:bg-slate-900 overflow-x-auto">
            <table className="w-full text-xs text-left">
              <thead className="border-b border-slate-200 dark:border-slate-800 text-slate-400">
                <tr>
                  <th className="p-3">Component</th>
                  <th className="p-3">Layer</th>
                  <th className="p-3">Fan-In</th>
                  <th className="p-3">Fan-Out</th>
                  <th className="p-3">Instability</th>
                  <th className="p-3">Depth</th>
                  <th className="p-3">Status</th>
                </tr>
              </thead>
              <tbody className="divide-y divide-slate-200 dark:divide-slate-800">
                {report.components.map((c) => (
                  <tr key={c.component_id}>
                    <td className="p-3 font-medium">{c.name}</td>
                    <td className="p-3">{c.layer}</td>
                    <td className="p-3">{c.fan_in}</td>
                    <td className="p-3">{c.fan_out}</td>
                    <td className="p-3">{c.instability}</td>
                    <td className="p-3">{c.depth}</td>
                    <td className="p-3">
                      {c.in_cycle ? (
                        <span className="text-rose-400 font-semibold">In Cycle</span>
                      ) : c.is_isolated ? (
                        <span className="text-amber-400">Unused</span>
                      ) : (
                        <span className="text-emerald-400">Connected</span>
                      )}
                    </td>
                  </tr>
                ))}
              </tbody>
            </table>
          </div>
        </>
      )}
    </div>
  );
}
