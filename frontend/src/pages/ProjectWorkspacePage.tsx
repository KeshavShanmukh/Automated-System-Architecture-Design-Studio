import { useEffect, useState } from 'react';
import { useNavigate } from 'react-router-dom';
import { Archive, Copy, Download, FolderPlus, Search, Trash2, Upload, Users } from 'lucide-react';
import { apiRequest } from '../api/client';
import { useAuthStore } from '../stores/useAuthStore';
import type { Project } from '../types';

export function ProjectWorkspacePage() {
  const navigate = useNavigate();
  const { activeProjectId, setActiveProjectId } = useAuthStore();
  const [projects, setProjects] = useState<Project[]>([]);
  const [search, setSearch] = useState('');
  const [name, setName] = useState('');
  const [description, setDescription] = useState('');
  const [pattern, setPattern] = useState('Modular Monolith');
  const [memberEmail, setMemberEmail] = useState('');
  const [memberRole, setMemberRole] = useState('developer');
  const [selectedProj, setSelectedProj] = useState<string>('');
  const [error, setError] = useState('');
  const [notice, setNotice] = useState('');

  async function loadProjects() {
    try {
      const q = search ? `?search=${encodeURIComponent(search)}` : '';
      const rows = await apiRequest<Project[]>(`/projects${q}`);
      setProjects(rows);
      if (!activeProjectId && rows.length > 0) {
        setActiveProjectId(rows[0].id);
      }
    } catch (err) {
      setError(err instanceof Error ? err.message : 'Failed to load projects.');
    }
  }

  useEffect(() => {
    loadProjects();
  }, [search]);

  async function handleCreate(e: React.FormEvent) {
    e.preventDefault();
    setError('');
    try {
      const created = await apiRequest<Project>('/projects', {
        method: 'POST',
        body: JSON.stringify({ name, description, architecture_pattern: pattern, visibility: 'private' }),
      });
      setName('');
      setDescription('');
      setActiveProjectId(created.id);
      setNotice(`Project "${created.name}" created.`);
      await loadProjects();
    } catch (err) {
      setError(err instanceof Error ? err.message : 'Failed to create project.');
    }
  }

  async function handleDuplicate(id: string) {
    await apiRequest(`/projects/${id}/duplicate`, { method: 'POST' });
    setNotice('Project duplicated.');
    await loadProjects();
  }

  async function handleArchive(proj: Project) {
    const nextStatus = proj.status === 'archived' ? 'active' : 'archived';
    await apiRequest(`/projects/${proj.id}`, {
      method: 'PATCH',
      body: JSON.stringify({ status: nextStatus }),
    });
    await loadProjects();
  }

  async function handleDelete(id: string) {
    await apiRequest(`/projects/${id}`, { method: 'DELETE' });
    if (activeProjectId === id) setActiveProjectId('');
    await loadProjects();
  }

  async function handleExport(proj: Project) {
    const bundle = await apiRequest<Record<string, unknown>>(`/projects/${proj.id}/export`);
    const blob = new Blob([JSON.stringify(bundle, null, 2)], { type: 'application/json' });
    const url = URL.createObjectURL(blob);
    const a = document.createElement('a');
    a.href = url;
    a.download = `${proj.slug}.asads.json`;
    a.click();
    URL.revokeObjectURL(url);
  }

  async function handleImport(e: React.ChangeEvent<HTMLInputElement>) {
    const file = e.target.files?.[0];
    if (!file) return;
    try {
      const text = await file.text();
      const bundle = JSON.parse(text);
      await apiRequest('/projects/import', {
        method: 'POST',
        body: JSON.stringify({ bundle }),
      });
      setNotice('Project bundle imported successfully.');
      await loadProjects();
    } catch (err) {
      setError(err instanceof Error ? err.message : 'Invalid project bundle JSON.');
    }
  }

  async function handleAddMember(e: React.FormEvent) {
    e.preventDefault();
    if (!selectedProj) return;
    setError('');
    try {
      await apiRequest(`/projects/${selectedProj}/members`, {
        method: 'POST',
        body: JSON.stringify({ identifier: memberEmail, role_name: memberRole }),
      });
      setMemberEmail('');
      setNotice('Collaborator added.');
    } catch (err) {
      setError(err instanceof Error ? err.message : 'Could not add collaborator.');
    }
  }

  return (
    <div className="space-y-6">
      <div className="flex flex-wrap items-center justify-between gap-4">
        <div>
          <h1 className="text-2xl font-bold">Project Workspace</h1>
          <p className="text-sm text-slate-500 dark:text-slate-400">
            Organize architecture projects, teams, templates, and JSON workspace bundles.
          </p>
        </div>
        <label className="cursor-pointer inline-flex items-center gap-2 px-4 py-2 rounded-lg border border-slate-300 dark:border-slate-700 text-sm font-medium hover:bg-slate-100 dark:hover:bg-slate-800">
          <Upload className="w-4 h-4" />
          Import Project JSON
          <input type="file" accept=".json" className="hidden" onChange={handleImport} />
        </label>
      </div>

      {error && <div className="p-3 rounded-lg bg-rose-500/10 border border-rose-500/30 text-rose-400 text-xs">{error}</div>}
      {notice && <div className="p-3 rounded-lg bg-emerald-500/10 border border-emerald-500/30 text-emerald-400 text-xs">{notice}</div>}

      <div className="grid lg:grid-cols-3 gap-6">
        <form onSubmit={handleCreate} className="p-5 rounded-2xl border border-slate-200 dark:border-slate-800 bg-white dark:bg-slate-900 space-y-3">
          <h2 className="font-semibold text-sm flex items-center gap-2">
            <FolderPlus className="w-4 h-4 text-brand-400" />
            New Architecture Project
          </h2>
          <input
            type="text"
            required
            value={name}
            onChange={(e) => setName(e.target.value)}
            placeholder="Project Name"
            className="w-full rounded-lg border border-slate-300 dark:border-slate-700 bg-transparent px-3 py-2 text-sm"
          />
          <textarea
            rows={2}
            value={description}
            onChange={(e) => setDescription(e.target.value)}
            placeholder="System scope and goals..."
            className="w-full rounded-lg border border-slate-300 dark:border-slate-700 bg-transparent px-3 py-2 text-sm"
          />
          <select
            value={pattern}
            onChange={(e) => setPattern(e.target.value)}
            className="w-full rounded-lg border border-slate-300 dark:border-slate-700 bg-white dark:bg-slate-950 px-3 py-2 text-sm"
          >
            <option>Modular Monolith</option>
            <option>Clean Architecture</option>
            <option>Hexagonal Architecture</option>
            <option>Microservices Architecture</option>
            <option>Event-Driven Architecture</option>
            <option>Layered Architecture</option>
          </select>
          <button type="submit" className="w-full py-2 rounded-lg bg-brand-600 hover:bg-brand-500 text-white text-sm font-semibold">
            Create Project
          </button>

          {selectedProj && (
            <div className="pt-4 mt-4 border-t border-slate-200 dark:border-slate-800 space-y-2">
              <h3 className="text-xs font-semibold flex items-center gap-1.5">
                <Users className="w-3.5 h-3.5" /> Add Collaborator
              </h3>
              <input
                type="text"
                value={memberEmail}
                onChange={(e) => setMemberEmail(e.target.value)}
                placeholder="Username or email"
                className="w-full rounded-lg border border-slate-300 dark:border-slate-700 bg-transparent px-3 py-1.5 text-xs"
              />
              <div className="flex gap-2">
                <select
                  value={memberRole}
                  onChange={(e) => setMemberRole(e.target.value)}
                  className="flex-1 rounded-lg border border-slate-300 dark:border-slate-700 bg-white dark:bg-slate-950 px-2 py-1.5 text-xs"
                >
                  <option value="software_architect">Software Architect</option>
                  <option value="developer">Developer</option>
                  <option value="project_manager">Project Manager</option>
                  <option value="viewer">Viewer</option>
                </select>
                <button
                  type="button"
                  onClick={handleAddMember}
                  className="px-3 py-1.5 rounded-lg bg-slate-800 text-white text-xs"
                >
                  Invite
                </button>
              </div>
            </div>
          )}
        </form>

        <div className="lg:col-span-2 space-y-4">
          <div className="relative">
            <Search className="w-4 h-4 absolute left-3 top-2.5 text-slate-400" />
            <input
              type="text"
              value={search}
              onChange={(e) => setSearch(e.target.value)}
              placeholder="Search projects..."
              className="w-full pl-9 pr-4 py-2 rounded-xl border border-slate-200 dark:border-slate-800 bg-white dark:bg-slate-900 text-sm"
            />
          </div>

          <div className="grid sm:grid-cols-2 gap-4">
            {projects.map((p) => (
              <div
                key={p.id}
                className={`p-5 rounded-2xl border bg-white dark:bg-slate-900 flex flex-col justify-between ${
                  activeProjectId === p.id ? 'border-brand-500 ring-1 ring-brand-500' : 'border-slate-200 dark:border-slate-800'
                }`}
              >
                <div>
                  <div className="flex items-start justify-between gap-2">
                    <h3 className="font-semibold text-base">{p.name}</h3>
                    <span className="text-[11px] px-2 py-0.5 rounded-full bg-slate-100 dark:bg-slate-800">
                      {p.status}
                    </span>
                  </div>
                  <p className="text-xs text-slate-500 dark:text-slate-400 mt-1 line-clamp-2">{p.description || 'No description'}</p>
                  <p className="text-[11px] text-brand-400 mt-2">{p.architecture_pattern}</p>
                </div>

                <div className="mt-4 pt-3 border-t border-slate-200 dark:border-slate-800 flex flex-wrap items-center justify-between gap-2">
                  <button
                    onClick={() => {
                      setActiveProjectId(p.id);
                      navigate('/studio');
                    }}
                    className="px-3 py-1.5 rounded-lg bg-brand-600 hover:bg-brand-500 text-white text-xs font-medium"
                  >
                    Open Studio
                  </button>
                  <div className="flex items-center gap-1">
                    <button onClick={() => setSelectedProj(p.id)} title="Add collaborator" className="p-1.5 rounded hover:bg-slate-100 dark:hover:bg-slate-800">
                      <Users className="w-3.5 h-3.5" />
                    </button>
                    <button onClick={() => handleDuplicate(p.id)} title="Duplicate" className="p-1.5 rounded hover:bg-slate-100 dark:hover:bg-slate-800">
                      <Copy className="w-3.5 h-3.5" />
                    </button>
                    <button onClick={() => handleExport(p)} title="Export JSON" className="p-1.5 rounded hover:bg-slate-100 dark:hover:bg-slate-800">
                      <Download className="w-3.5 h-3.5" />
                    </button>
                    <button onClick={() => handleArchive(p)} title="Archive/Unarchive" className="p-1.5 rounded hover:bg-slate-100 dark:hover:bg-slate-800">
                      <Archive className="w-3.5 h-3.5" />
                    </button>
                    <button onClick={() => handleDelete(p.id)} title="Delete" className="p-1.5 rounded text-rose-500 hover:bg-rose-500/10">
                      <Trash2 className="w-3.5 h-3.5" />
                    </button>
                  </div>
                </div>
              </div>
            ))}
          </div>
        </div>
      </div>
    </div>
  );
}
