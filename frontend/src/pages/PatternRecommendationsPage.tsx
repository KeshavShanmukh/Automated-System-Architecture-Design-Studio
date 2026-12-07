import { useEffect, useState } from 'react';
import { Sparkles } from 'lucide-react';
import { apiRequest } from '../api/client';
import { useAuthStore } from '../stores/useAuthStore';
import type { Recommendation } from '../types';

export function PatternRecommendationsPage() {
  const { activeProjectId } = useAuthStore();
  const [teamSize, setTeamSize] = useState(10);
  const [expectedRps, setExpectedRps] = useState(1200);
  const [complexity, setComplexity] = useState('high');
  const [consistency, setConsistency] = useState('strong');
  const [indepScale, setIndepScale] = useState(false);
  const [eventDriven, setEventDriven] = useState(true);
  const [rwAsymmetry, setRwAsymmetry] = useState(false);
  const [results, setResults] = useState<Recommendation[]>([]);

  useEffect(() => {
    if (!activeProjectId) return;
    apiRequest<Recommendation[]>(`/projects/${activeProjectId}/recommendations`)
      .then((rows) => {
        if (rows.length > 0) setResults(rows.slice(0, 14));
      })
      .catch(() => {});
  }, [activeProjectId]);

  async function handleEvaluate(e: React.FormEvent) {
    e.preventDefault();
    if (!activeProjectId) return;
    const recs = await apiRequest<Recommendation[]>('/recommendations/evaluate', {
      method: 'POST',
      body: JSON.stringify({
        project_id: activeProjectId,
        team_size: teamSize,
        expected_rps: expectedRps,
        domain_complexity: complexity,
        consistency_requirement: consistency,
        independent_scaling_needed: indepScale,
        event_driven_workflows: eventDriven,
        read_write_asymmetry: rwAsymmetry,
      }),
    });
    setResults(recs);
  }

  return (
    <div className="space-y-6">
      <div>
        <h1 className="text-2xl font-bold">Architecture Pattern Recommendation Engine</h1>
        <p className="text-sm text-slate-500 dark:text-slate-400">
          Local multi-criteria evaluation across 14 architectural patterns with trade-off analysis.
        </p>
      </div>

      <form onSubmit={handleEvaluate} className="p-5 rounded-2xl border border-slate-200 dark:border-slate-800 bg-white dark:bg-slate-900 grid sm:grid-cols-3 lg:grid-cols-4 gap-4 items-end">
        <div>
          <label className="block text-xs text-slate-400 mb-1">Team Size</label>
          <input type="number" min={1} value={teamSize} onChange={(e) => setTeamSize(Number(e.target.value))} className="w-full rounded-lg border border-slate-700 bg-slate-950 px-3 py-2 text-sm" />
        </div>
        <div>
          <label className="block text-xs text-slate-400 mb-1">Expected RPS</label>
          <input type="number" min={1} value={expectedRps} onChange={(e) => setExpectedRps(Number(e.target.value))} className="w-full rounded-lg border border-slate-700 bg-slate-950 px-3 py-2 text-sm" />
        </div>
        <div>
          <label className="block text-xs text-slate-400 mb-1">Domain Complexity</label>
          <select value={complexity} onChange={(e) => setComplexity(e.target.value)} className="w-full rounded-lg border border-slate-700 bg-slate-950 px-3 py-2 text-sm">
            <option value="low">Low</option>
            <option value="medium">Medium</option>
            <option value="high">High</option>
            <option value="very_high">Very High</option>
          </select>
        </div>
        <div>
          <label className="block text-xs text-slate-400 mb-1">Consistency</label>
          <select value={consistency} onChange={(e) => setConsistency(e.target.value)} className="w-full rounded-lg border border-slate-700 bg-slate-950 px-3 py-2 text-sm">
            <option value="strong">Strong (ACID)</option>
            <option value="mixed">Mixed</option>
            <option value="eventual">Eventual</option>
          </select>
        </div>
        <label className="flex items-center gap-2 text-xs">
          <input type="checkbox" checked={indepScale} onChange={(e) => setIndepScale(e.target.checked)} />
          Independent Service Scaling
        </label>
        <label className="flex items-center gap-2 text-xs">
          <input type="checkbox" checked={eventDriven} onChange={(e) => setEventDriven(e.target.checked)} />
          Event-Driven Workflows
        </label>
        <label className="flex items-center gap-2 text-xs">
          <input type="checkbox" checked={rwAsymmetry} onChange={(e) => setRwAsymmetry(e.target.checked)} />
          Read/Write Asymmetry
        </label>
        <button type="submit" disabled={!activeProjectId} className="py-2 px-4 rounded-lg bg-brand-600 hover:bg-brand-500 text-white text-sm font-semibold flex items-center justify-center gap-2">
          <Sparkles className="w-4 h-4" /> Evaluate Patterns
        </button>
      </form>

      <div className="grid md:grid-cols-2 gap-4">
        {results.map((r, idx) => (
          <div key={r.id || r.pattern_name} className="p-5 rounded-2xl border border-slate-200 dark:border-slate-800 bg-white dark:bg-slate-900 space-y-2.5">
            <div className="flex items-center justify-between">
              <h2 className="font-bold text-base">
                #{idx + 1} {r.pattern_name}
              </h2>
              <span className="px-2.5 py-1 rounded-full bg-brand-600/20 text-brand-400 text-xs font-bold">
                Fit {r.fit_score}/100
              </span>
            </div>
            <p className="text-xs text-slate-300">
              <strong>Why:</strong> {r.reasons.join(' ')}
            </p>
            <p className="text-xs text-emerald-400">
              <strong>Advantages:</strong> {r.advantages.join(' • ')}
            </p>
            <p className="text-xs text-amber-400">
              <strong>Disadvantages:</strong> {r.disadvantages.join(' • ')}
            </p>
            <p className="text-xs text-slate-400">
              <strong>Trade-offs:</strong> {r.tradeoffs.join(' ')}
            </p>
          </div>
        ))}
      </div>
    </div>
  );
}
