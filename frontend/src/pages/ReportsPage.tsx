import { useEffect, useState } from 'react';
import { Download } from 'lucide-react';
import { apiRequest } from '../api/client';
import { useAuthStore } from '../stores/useAuthStore';
import type { AnalysisResult, DocumentationRecord } from '../types';

export function ReportsPage() {
  const { activeProjectId } = useAuthStore();
  const [analyses, setAnalyses] = useState<AnalysisResult[]>([]);
  const [docs, setDocs] = useState<DocumentationRecord[]>([]);

  useEffect(() => {
    if (!activeProjectId) return;
    apiRequest<AnalysisResult[]>(`/projects/${activeProjectId}/analyses`).then(setAnalyses).catch(() => {});
    apiRequest<DocumentationRecord[]>(`/projects/${activeProjectId}/docs`).then(setDocs).catch(() => {});
  }, [activeProjectId]);

  return (
    <div className="space-y-6">
      <div>
        <h1 className="text-2xl font-bold">Architecture Reports</h1>
        <p className="text-sm text-slate-500 dark:text-slate-400">
          Consolidated analysis reports and downloadable technical artifacts.
        </p>
      </div>

      <div className="grid lg:grid-cols-2 gap-6">
        <div className="p-5 rounded-2xl border border-slate-200 dark:border-slate-800 bg-white dark:bg-slate-900 space-y-3">
          <h2 className="font-semibold text-sm">Analysis Reports ({analyses.length})</h2>
          {analyses.map((a) => (
            <div key={a.id} className="p-3 rounded-xl bg-slate-50 dark:bg-slate-800/60 text-xs flex justify-between items-center">
              <div>
                <p className="font-semibold">Health Score: {a.health_score}/100 ({a.risk_level})</p>
                <p className="text-slate-400 mt-0.5">{a.summary}</p>
              </div>
              <span className="text-slate-400">{new Date(a.created_at).toLocaleDateString()}</span>
            </div>
          ))}
        </div>

        <div className="p-5 rounded-2xl border border-slate-200 dark:border-slate-800 bg-white dark:bg-slate-900 space-y-3">
          <h2 className="font-semibold text-sm">Exportable Documents ({docs.length})</h2>
          {docs.map((d) => (
            <div key={d.id} className="p-3 rounded-xl bg-slate-50 dark:bg-slate-800/60 text-xs flex justify-between items-center">
              <div>
                <p className="font-semibold">{d.title}</p>
                <p className="text-slate-400">{d.doc_type.toUpperCase()} • {d.format.toUpperCase()}</p>
              </div>
              <a href={`/api/v1/docs/${d.id}/export`} className="px-3 py-1.5 rounded-lg bg-brand-600 text-white inline-flex items-center gap-1">
                <Download className="w-3 h-3" /> Download
              </a>
            </div>
          ))}
        </div>
      </div>
    </div>
  );
}
