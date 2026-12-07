import { useEffect, useState } from 'react';
import { Link } from 'react-router-dom';
import { Activity, AlertTriangle, Boxes, FolderGit2, GitFork } from 'lucide-react';
import { Bar, BarChart, ResponsiveContainer, Tooltip, XAxis, YAxis } from 'recharts';
import { apiRequest } from '../api/client';
import type { DashboardSummary } from '../types';

export function DashboardPage() {
  const [data, setData] = useState<DashboardSummary | null>(null);
  const [error, setError] = useState('');

  useEffect(() => {
    apiRequest<DashboardSummary>('/dashboard/summary')
      .then(setData)
      .catch((err) => setError(err instanceof Error ? err.message : 'Failed to load dashboard.'));
  }, []);

  if (error) {
    return <div className="p-4 rounded-xl bg-rose-500/10 border border-rose-500/30 text-rose-400 text-sm">{error}</div>;
  }

  if (!data) {
    return <div className="text-sm text-slate-400">Loading real-time workspace metrics...</div>;
  }

  const kpis = [
    { label: 'Total Projects', value: data.total_projects, icon: FolderGit2, color: 'text-brand-400' },
    { label: 'Architecture Diagrams', value: data.total_diagrams, icon: Boxes, color: 'text-sky-400' },
    { label: 'Avg Health Score', value: `${data.average_health_score}/100`, icon: Activity, color: 'text-emerald-400' },
    { label: 'Open Critical/High Issues', value: data.critical_issues, icon: AlertTriangle, color: 'text-rose-400' },
  ];

  return (
    <div className="space-y-6">
      <div className="flex flex-wrap items-center justify-between gap-4">
        <div>
          <h1 className="text-2xl font-bold">Architecture Overview</h1>
          <p className="text-sm text-slate-500 dark:text-slate-400">
            Live metrics aggregated directly from database projects, diagrams, and rule analyses.
          </p>
        </div>
        <div className="flex gap-2">
          <Link to="/projects" className="px-4 py-2 rounded-lg bg-brand-600 hover:bg-brand-500 text-white text-sm font-medium">
            Manage Projects
          </Link>
          <Link to="/studio" className="px-4 py-2 rounded-lg border border-slate-300 dark:border-slate-700 text-sm font-medium">
            Open Designer
          </Link>
        </div>
      </div>

      <div className="grid sm:grid-cols-2 lg:grid-cols-4 gap-4">
        {kpis.map(({ label, value, icon: Icon, color }) => (
          <div key={label} className="p-5 rounded-2xl border border-slate-200 dark:border-slate-800 bg-white dark:bg-slate-900">
            <div className="flex items-center justify-between">
              <span className="text-xs font-medium text-slate-500 dark:text-slate-400">{label}</span>
              <Icon className={`w-4 h-4 ${color}`} />
            </div>
            <p className="text-2xl font-bold mt-2">{value}</p>
          </div>
        ))}
      </div>

      <div className="grid lg:grid-cols-2 gap-6">
        <div className="p-5 rounded-2xl border border-slate-200 dark:border-slate-800 bg-white dark:bg-slate-900">
          <h2 className="font-semibold text-sm mb-4">Architecture Pattern Distribution</h2>
          {data.pattern_distribution.length === 0 ? (
            <p className="text-xs text-slate-500 py-8 text-center">Create a project to see pattern distribution.</p>
          ) : (
            <div className="h-60">
              <ResponsiveContainer width="100%" height="100%">
                <BarChart data={data.pattern_distribution}>
                  <XAxis dataKey="pattern" stroke="#94a3b8" fontSize={11} />
                  <YAxis stroke="#94a3b8" fontSize={11} allowDecimals={false} />
                  <Tooltip />
                  <Bar dataKey="count" fill="#6366f1" radius={[6, 6, 0, 0]} />
                </BarChart>
              </ResponsiveContainer>
            </div>
          )}
        </div>

        <div className="p-5 rounded-2xl border border-slate-200 dark:border-slate-800 bg-white dark:bg-slate-900 space-y-4">
          <div className="flex items-center justify-between">
            <h2 className="font-semibold text-sm">Dependency Telemetry</h2>
            <GitFork className="w-4 h-4 text-slate-400" />
          </div>
          <div className="grid grid-cols-2 gap-4">
            <div className="p-4 rounded-xl bg-slate-50 dark:bg-slate-800/60">
              <p className="text-xs text-slate-500">Tracked Dependency Edges</p>
              <p className="text-xl font-bold mt-1">{data.dependency_stats.total_edges}</p>
            </div>
            <div className="p-4 rounded-xl bg-slate-50 dark:bg-slate-800/60">
              <p className="text-xs text-slate-500">Circular Dependency Edges</p>
              <p className="text-xl font-bold mt-1 text-rose-500">{data.dependency_stats.circular_edges}</p>
            </div>
          </div>

          <h3 className="font-semibold text-xs uppercase tracking-wider text-slate-500 pt-2">Recent Analysis Reports</h3>
          {data.recent_analyses.length === 0 ? (
            <p className="text-xs text-slate-500">No diagram analyses executed yet.</p>
          ) : (
            <div className="space-y-2">
              {data.recent_analyses.slice(0, 4).map((a) => (
                <div key={a.id} className="flex items-center justify-between text-xs p-2.5 rounded-lg bg-slate-50 dark:bg-slate-800/60">
                  <span>Health: <strong>{a.health_score}/100</strong> ({a.risk_level})</span>
                  <span className="text-slate-500">{a.issue_count} issues</span>
                </div>
              ))}
            </div>
          )}
        </div>
      </div>

      <div className="p-5 rounded-2xl border border-slate-200 dark:border-slate-800 bg-white dark:bg-slate-900">
        <h2 className="font-semibold text-sm mb-3">Recent Workspace Activity</h2>
        {data.recent_activity.length === 0 ? (
          <p className="text-xs text-slate-500">No recent activity logged.</p>
        ) : (
          <div className="divide-y divide-slate-200 dark:divide-slate-800">
            {data.recent_activity.map((act) => (
              <div key={act.id} className="py-2.5 flex items-center justify-between text-xs">
                <span>
                  <span className="font-semibold text-brand-400">{act.action}</span> on {act.resource_type}
                </span>
                <span className="text-slate-500">{new Date(act.created_at).toLocaleString()}</span>
              </div>
            ))}
          </div>
        )}
      </div>
    </div>
  );
}
