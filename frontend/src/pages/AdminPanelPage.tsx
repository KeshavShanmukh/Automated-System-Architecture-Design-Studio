import { useEffect, useState } from 'react';
import { ShieldAlert, Unlock } from 'lucide-react';
import { apiRequest } from '../api/client';

interface AdminUser {
  id: string;
  username: string;
  email: string;
  full_name: string;
  is_active: boolean;
  failed_attempts: number;
  roles: string[];
}

interface AuditEntry {
  id: string;
  action: string;
  resource_type: string;
  ip_address: string;
  created_at: string;
}

interface LocReport {
  production_file_count: number;
  production_physical_loc: number;
  production_executable_loc: number;
  test_executable_loc: number;
  target_production_loc: number;
  target_completion_pct: number;
  duplication_ratio_pct: number;
}

export function AdminPanelPage() {
  const [users, setUsers] = useState<AdminUser[]>([]);
  const [roles, setRoles] = useState<{ name: string; display_name: string }[]>([]);
  const [auditLogs, setAuditLogs] = useState<AuditEntry[]>([]);
  const [loc, setLoc] = useState<LocReport | null>(null);
  const [msg, setMsg] = useState('');

  async function load() {
    const [u, r, a, l] = await Promise.all([
      apiRequest<AdminUser[]>('/admin/users'),
      apiRequest<{ name: string; display_name: string }[]>('/admin/roles'),
      apiRequest<AuditEntry[]>('/admin/audit-logs?limit=30'),
      apiRequest<LocReport>('/admin/loc-report'),
    ]);
    setUsers(u);
    setRoles(r);
    setAuditLogs(a);
    setLoc(l);
  }

  useEffect(() => {
    load();
  }, []);

  async function assignRole(userId: string, roleName: string) {
    await apiRequest(`/admin/users/${userId}/roles`, {
      method: 'POST',
      body: JSON.stringify({ role_name: roleName }),
    });
    setMsg('User role updated.');
    await load();
  }

  async function unlockUser(userId: string) {
    await apiRequest(`/admin/users/${userId}/unlock`, { method: 'POST' });
    setMsg('Account unlocked.');
    await load();
  }

  return (
    <div className="space-y-6">
      <div className="flex items-center gap-2.5">
        <ShieldAlert className="w-6 h-6 text-rose-500" />
        <div>
          <h1 className="text-2xl font-bold">Enterprise Administration & LOC Auditor</h1>
          <p className="text-sm text-slate-400">RBAC management, account unlock, audit trails, and genuine production LOC metrics.</p>
        </div>
      </div>

      {msg && <div className="p-3 rounded-lg bg-emerald-500/10 text-emerald-400 text-xs">{msg}</div>}

      {loc && (
        <div className="grid sm:grid-cols-4 gap-4">
          <div className="p-4 rounded-xl border border-slate-800 bg-white dark:bg-slate-900">
            <p className="text-xs text-slate-400">Production Executable LOC</p>
            <p className="text-2xl font-bold mt-1 text-brand-400">{loc.production_executable_loc.toLocaleString()}</p>
          </div>
          <div className="p-4 rounded-xl border border-slate-800 bg-white dark:bg-slate-900">
            <p className="text-xs text-slate-400">Production Files</p>
            <p className="text-2xl font-bold mt-1">{loc.production_file_count}</p>
          </div>
          <div className="p-4 rounded-xl border border-slate-800 bg-white dark:bg-slate-900">
            <p className="text-xs text-slate-400">500K Scale Progress</p>
            <p className="text-2xl font-bold mt-1">{loc.target_completion_pct}%</p>
          </div>
          <div className="p-4 rounded-xl border border-slate-800 bg-white dark:bg-slate-900">
            <p className="text-xs text-slate-400">Duplication Ratio</p>
            <p className="text-2xl font-bold mt-1 text-emerald-400">{loc.duplication_ratio_pct}%</p>
          </div>
        </div>
      )}

      <div className="p-5 rounded-2xl border border-slate-800 bg-white dark:bg-slate-900 overflow-x-auto">
        <h2 className="font-semibold text-sm mb-3">User & Role Governance</h2>
        <table className="w-full text-xs text-left">
          <thead className="border-b border-slate-800 text-slate-400">
            <tr>
              <th className="p-2.5">User</th>
              <th className="p-2.5">Email</th>
              <th className="p-2.5">Role</th>
              <th className="p-2.5">Failed Logins</th>
              <th className="p-2.5">Actions</th>
            </tr>
          </thead>
          <tbody className="divide-y divide-slate-800">
            {users.map((u) => (
              <tr key={u.id}>
                <td className="p-2.5 font-medium">{u.username}</td>
                <td className="p-2.5">{u.email}</td>
                <td className="p-2.5">
                  <select
                    value={u.roles[0] || 'viewer'}
                    onChange={(e) => assignRole(u.id, e.target.value)}
                    className="rounded border border-slate-700 bg-slate-950 px-2 py-1"
                  >
                    {roles.map((r) => (
                      <option key={r.name} value={r.name}>{r.display_name}</option>
                    ))}
                  </select>
                </td>
                <td className="p-2.5">{u.failed_attempts}</td>
                <td className="p-2.5">
                  <button onClick={() => unlockUser(u.id)} className="px-2.5 py-1 rounded bg-slate-800 text-white inline-flex items-center gap-1">
                    <Unlock className="w-3 h-3" /> Unlock
                  </button>
                </td>
              </tr>
            ))}
          </tbody>
        </table>
      </div>

      <div className="p-5 rounded-2xl border border-slate-800 bg-white dark:bg-slate-900">
        <h2 className="font-semibold text-sm mb-3">Security & Platform Audit Trail</h2>
        <div className="space-y-1.5 max-h-64 overflow-y-auto text-xs">
          {auditLogs.map((a) => (
            <div key={a.id} className="flex justify-between py-1 border-b border-slate-800/60">
              <span><strong className="text-brand-400">{a.action}</strong> ({a.resource_type})</span>
              <span className="text-slate-400">{new Date(a.created_at).toLocaleString()}</span>
            </div>
          ))}
        </div>
      </div>
    </div>
  );
}
