import { useEffect, useState } from 'react';
import { apiRequest } from '../api/client';
import { useAuthStore } from '../stores/useAuthStore';

interface SessionItem {
  id: string;
  ip_address: string;
  user_agent: string;
  created_at: string;
  is_current: boolean;
}

interface LoginAttempt {
  id: string;
  auth_method: string;
  success: boolean;
  failure_reason: string;
  ip_address: string;
  created_at: string;
}

export function UserProfilePage() {
  const { user, fetchMe } = useAuthStore();
  const [fullName, setFullName] = useState(user?.full_name || '');
  const [sessions, setSessions] = useState<SessionItem[]>([]);
  const [history, setHistory] = useState<LoginAttempt[]>([]);
  const [msg, setMsg] = useState('');

  async function load() {
    const [s, h] = await Promise.all([
      apiRequest<SessionItem[]>('/auth/sessions'),
      apiRequest<LoginAttempt[]>('/auth/login-history'),
    ]);
    setSessions(s);
    setHistory(h);
  }

  useEffect(() => {
    load();
  }, []);

  async function saveProfile(e: React.FormEvent) {
    e.preventDefault();
    await apiRequest('/auth/me/profile', { method: 'PATCH', body: JSON.stringify({ full_name: fullName }) });
    await fetchMe();
    setMsg('Profile updated.');
  }

  async function revokeSession(id: string) {
    await apiRequest(`/auth/sessions/${id}`, { method: 'DELETE' });
    await load();
  }

  return (
    <div className="space-y-6">
      <h1 className="text-2xl font-bold">User Profile & Active Sessions</h1>
      {msg && <div className="p-3 rounded-lg bg-emerald-500/10 text-emerald-400 text-xs">{msg}</div>}

      <div className="grid lg:grid-cols-2 gap-6">
        <form onSubmit={saveProfile} className="p-5 rounded-2xl border border-slate-800 bg-white dark:bg-slate-900 space-y-4">
          <h2 className="font-semibold text-sm">Identity Details</h2>
          <div>
            <label className="block text-xs text-slate-400 mb-1">Full Name</label>
            <input value={fullName} onChange={(e) => setFullName(e.target.value)} className="w-full rounded-lg border border-slate-700 bg-transparent px-3 py-2 text-sm" />
          </div>
          <p className="text-xs text-slate-400">Username: <strong>{user?.username}</strong> • Email: <strong>{user?.email}</strong></p>
          <p className="text-xs text-slate-400">Roles: {user?.roles.join(', ')}</p>
          <button type="submit" className="px-4 py-2 rounded-lg bg-brand-600 text-white text-sm font-semibold">Save Profile</button>
        </form>

        <div className="p-5 rounded-2xl border border-slate-800 bg-white dark:bg-slate-900 space-y-3">
          <h2 className="font-semibold text-sm">Active Sessions ({sessions.length})</h2>
          {sessions.map((s) => (
            <div key={s.id} className="p-3 rounded-xl bg-slate-50 dark:bg-slate-800/60 text-xs flex justify-between items-center">
              <div className="min-w-0 pr-2">
                <p className="font-medium truncate">{s.user_agent || 'Browser Session'}</p>
                <p className="text-slate-400">IP: {s.ip_address || 'local'} {s.is_current ? '• Current Session' : ''}</p>
              </div>
              {!s.is_current && (
                <button onClick={() => revokeSession(s.id)} className="px-2.5 py-1 rounded bg-rose-600/20 text-rose-400">Revoke</button>
              )}
            </div>
          ))}
        </div>
      </div>

      <div className="p-5 rounded-2xl border border-slate-800 bg-white dark:bg-slate-900">
        <h2 className="font-semibold text-sm mb-3">Recent Login History</h2>
        <div className="space-y-2">
          {history.map((h) => (
            <div key={h.id} className="flex justify-between text-xs py-1.5 border-b border-slate-800">
              <span>
                Method: <strong>{h.auth_method}</strong> — {h.success ? <span className="text-emerald-400">Success</span> : <span className="text-rose-400">Failed ({h.failure_reason})</span>}
              </span>
              <span className="text-slate-400">{new Date(h.created_at).toLocaleString()}</span>
            </div>
          ))}
        </div>
      </div>
    </div>
  );
}
