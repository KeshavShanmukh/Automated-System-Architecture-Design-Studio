import { useEffect, useState } from 'react';
import { Download, FileText } from 'lucide-react';
import { apiRequest } from '../api/client';
import { useAuthStore } from '../stores/useAuthStore';
import type { DocumentationRecord } from '../types';

const DOC_TYPES = [
  { value: 'srs', label: 'Software Requirements Specification (SRS)' },
  { value: 'sdd', label: 'System Design Document (SDD)' },
  { value: 'hld', label: 'High-Level Design (HLD)' },
  { value: 'lld', label: 'Low-Level Design (LLD)' },
  { value: 'adr', label: 'Architecture Decision Records (ADR)' },
  { value: 'component', label: 'Component Descriptions' },
  { value: 'database', label: 'Database Documentation' },
  { value: 'api', label: 'API Specifications' },
  { value: 'deployment', label: 'Deployment Documentation' },
  { value: 'security', label: 'Security Documentation' },
];

export function DocumentationCenterPage() {
  const { activeProjectId } = useAuthStore();
  const [docType, setDocType] = useState('sdd');
  const [format, setFormat] = useState('markdown');
  const [docs, setDocs] = useState<DocumentationRecord[]>([]);
  const [preview, setPreview] = useState<DocumentationRecord | null>(null);

  async function loadDocs() {
    if (!activeProjectId) return;
    const rows = await apiRequest<DocumentationRecord[]>(`/projects/${activeProjectId}/docs`);
    setDocs(rows);
    if (rows.length > 0 && !preview) setPreview(rows[0]);
  }

  useEffect(() => {
    loadDocs();
  }, [activeProjectId]);

  async function handleGenerate(e: React.FormEvent) {
    e.preventDefault();
    if (!activeProjectId) return;
    const doc = await apiRequest<DocumentationRecord>(`/projects/${activeProjectId}/docs/generate`, {
      method: 'POST',
      body: JSON.stringify({ doc_type: docType, format }),
    });
    setPreview(doc);
    await loadDocs();
  }

  return (
    <div className="space-y-6">
      <div>
        <h1 className="text-2xl font-bold">Documentation Center</h1>
        <p className="text-sm text-slate-500 dark:text-slate-400">
          Synthesize SRS, SDD, HLD, LLD, ADR, API, DB, Deployment, and Security documentation locally.
        </p>
      </div>

      <form onSubmit={handleGenerate} className="p-4 rounded-2xl border border-slate-200 dark:border-slate-800 bg-white dark:bg-slate-900 flex flex-wrap gap-3 items-end">
        <div className="flex-1 min-w-[240px]">
          <label className="block text-xs text-slate-400 mb-1">Document Type</label>
          <select value={docType} onChange={(e) => setDocType(e.target.value)} className="w-full rounded-lg border border-slate-700 bg-slate-950 px-3 py-2 text-sm">
            {DOC_TYPES.map((t) => (
              <option key={t.value} value={t.value}>{t.label}</option>
            ))}
          </select>
        </div>
        <div>
          <label className="block text-xs text-slate-400 mb-1">Export Format</label>
          <select value={format} onChange={(e) => setFormat(e.target.value)} className="rounded-lg border border-slate-700 bg-slate-950 px-3 py-2 text-sm">
            <option value="markdown">Markdown (.md)</option>
            <option value="pdf">PDF (.pdf)</option>
            <option value="json">JSON (.json)</option>
          </select>
        </div>
        <button type="submit" disabled={!activeProjectId} className="px-4 py-2 rounded-lg bg-brand-600 hover:bg-brand-500 text-white text-sm font-semibold flex items-center gap-2">
          <FileText className="w-4 h-4" /> Generate Document
        </button>
      </form>

      <div className="grid lg:grid-cols-3 gap-6">
        <div className="space-y-2">
          {docs.map((d) => (
            <div
              key={d.id}
              onClick={() => setPreview(d)}
              className={`p-3.5 rounded-xl border cursor-pointer ${
                preview?.id === d.id ? 'border-brand-500 bg-brand-500/10' : 'border-slate-800 bg-white dark:bg-slate-900'
              }`}
            >
              <p className="font-semibold text-xs">{d.title}</p>
              <div className="flex items-center justify-between mt-1.5 text-[11px] text-slate-400">
                <span>{d.doc_type.toUpperCase()} • {d.format.toUpperCase()}</span>
                <a
                  href={`/api/v1/docs/${d.id}/export`}
                  onClick={(e) => e.stopPropagation()}
                  className="text-brand-400 hover:underline inline-flex items-center gap-1"
                >
                  <Download className="w-3 h-3" /> Export
                </a>
              </div>
            </div>
          ))}
        </div>

        <div className="lg:col-span-2 p-5 rounded-2xl border border-slate-200 dark:border-slate-800 bg-white dark:bg-slate-900">
          {preview ? (
            <pre className="whitespace-pre-wrap text-xs font-mono text-slate-700 dark:text-slate-200 max-h-[540px] overflow-y-auto">
              {preview.content_text}
            </pre>
          ) : (
            <p className="text-sm text-slate-500">Select or generate a document to preview.</p>
          )}
        </div>
      </div>
    </div>
  );
}
