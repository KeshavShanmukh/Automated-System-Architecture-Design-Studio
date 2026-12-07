import { useEffect, useState } from 'react';
import { Link, NavLink, Outlet, useNavigate } from 'react-router-dom';
import {
  Activity,
  Bell,
  Boxes,
  Compass,
  FileCode2,
  FileText,
  FolderGit2,
  GitBranch,
  ScrollText,
  KeyRound,
  LayoutDashboard,
  LogOut,
  Moon,
  Network,
  ShieldAlert,
  ShieldCheck,
  Sparkles,
  Sun,
  UserCircle,
  BarChart3,
} from 'lucide-react';
import { apiRequest } from '../api/client';
import { useAuthStore } from '../stores/useAuthStore';

interface NotifItem {
  id: string;
  title: string;
  message: string;
  read_at: string | null;
}

const NAV_ITEMS = [
  { to: '/dashboard', label: 'Dashboard', icon: LayoutDashboard },
  { to: '/projects', label: 'Workspace', icon: FolderGit2 },
  { to: '/studio', label: 'Architecture Designer', icon: Boxes },
  { to: '/analysis', label: 'Architecture Analysis', icon: Activity },
  { to: '/recommendations', label: 'Pattern Advisor', icon: Sparkles },
  { to: '/dependencies', label: 'Dependency Explorer', icon: Network },
  { to: '/codebase', label: 'Codebase Analyzer', icon: FileCode2 },
  { to: '/docs', label: 'Documentation Center', icon: FileText },
  { to: '/versions', label: 'Version History', icon: GitBranch },
  { to: '/decisions', label: 'Decision Records', icon: ScrollText },
  { to: '/reports', label: 'Reports', icon: BarChart3 },
  { to: '/profile', label: 'User Profile', icon: UserCircle },
  { to: '/security', label: 'Security & Passkeys', icon: KeyRound },
];

export function Layout() {
  const { user, theme, toggleTheme, logout } = useAuthStore();
  const navigate = useNavigate();
  const [notifs, setNotifs] = useState<NotifItem[]>([]);
  const [showNotifs, setShowNotifs] = useState(false);

  const isAdmin = user?.roles.includes('super_admin') || user?.roles.includes('admin');

  useEffect(() => {
    apiRequest<NotifItem[]>('/notifications')
      .then(setNotifs)
      .catch(() => {});
  }, []);

  const unreadCount = notifs.filter((n) => !n.read_at).length;

  async function handleLogout() {
    await logout();
    navigate('/login');
  }

  return (
    <div className="min-h-screen flex bg-slate-50 dark:bg-slate-950 text-slate-900 dark:text-slate-100">
      <aside className="w-64 shrink-0 border-r border-slate-200 dark:border-slate-800 bg-white dark:bg-slate-900 flex flex-col">
        <div className="p-4 border-b border-slate-200 dark:border-slate-800 flex items-center gap-2.5">
          <div className="p-2 rounded-xl bg-brand-600 text-white">
            <Compass className="w-5 h-5" />
          </div>
          <div>
            <Link to="/dashboard" className="font-bold text-sm tracking-tight block">
              ASADS Studio
            </Link>
            <span className="text-[11px] text-slate-500 dark:text-slate-400">Local-First Architecture</span>
          </div>
        </div>

        <nav className="flex-1 p-3 space-y-1 overflow-y-auto" aria-label="Main Navigation">
          {NAV_ITEMS.map(({ to, label, icon: Icon }) => (
            <NavLink
              key={to}
              to={to}
              className={({ isActive }) =>
                `flex items-center gap-2.5 px-3 py-2 rounded-lg text-sm font-medium transition ${
                  isActive
                    ? 'bg-brand-600 text-white shadow-sm'
                    : 'text-slate-600 dark:text-slate-300 hover:bg-slate-100 dark:hover:bg-slate-800'
                }`
              }
            >
              <Icon className="w-4 h-4 shrink-0" />
              <span className="truncate">{label}</span>
            </NavLink>
          ))}

          {isAdmin && (
            <NavLink
              to="/admin"
              className={({ isActive }) =>
                `flex items-center gap-2.5 px-3 py-2 rounded-lg text-sm font-medium transition ${
                  isActive
                    ? 'bg-rose-600 text-white shadow-sm'
                    : 'text-rose-600 dark:text-rose-400 hover:bg-rose-50 dark:hover:bg-rose-950/40'
                }`
              }
            >
              <ShieldAlert className="w-4 h-4 shrink-0" />
              <span>Admin Panel</span>
            </NavLink>
          )}
        </nav>

        <div className="p-3 border-t border-slate-200 dark:border-slate-800 space-y-2">
          <div className="flex items-center gap-2 px-2 py-1.5 rounded-lg bg-slate-100 dark:bg-slate-800/70">
            <ShieldCheck className="w-4 h-4 text-emerald-500 shrink-0" />
            <div className="min-w-0">
              <p className="text-xs font-semibold truncate">{user?.full_name}</p>
              <p className="text-[11px] text-slate-500 dark:text-slate-400 truncate">
                {user?.roles.join(', ')}
              </p>
            </div>
          </div>
          <button
            onClick={handleLogout}
            className="w-full flex items-center justify-center gap-2 px-3 py-2 rounded-lg text-xs font-medium text-slate-600 dark:text-slate-300 hover:bg-slate-100 dark:hover:bg-slate-800 border border-slate-200 dark:border-slate-700"
          >
            <LogOut className="w-3.5 h-3.5" />
            Sign Out
          </button>
        </div>
      </aside>

      <div className="flex-1 flex flex-col min-w-0">
        <header className="h-14 border-b border-slate-200 dark:border-slate-800 bg-white/80 dark:bg-slate-900/80 backdrop-blur px-6 flex items-center justify-between">
          <div className="text-xs font-medium text-slate-500 dark:text-slate-400">
            Zero External AI Keys • Deterministic Rule, AST & Graph Analysis
          </div>
          <div className="flex items-center gap-3 relative">
            <button
              onClick={toggleTheme}
              aria-label="Toggle theme"
              className="p-2 rounded-lg border border-slate-200 dark:border-slate-700 hover:bg-slate-100 dark:hover:bg-slate-800"
            >
              {theme === 'dark' ? <Sun className="w-4 h-4 text-amber-400" /> : <Moon className="w-4 h-4" />}
            </button>
            <button
              onClick={() => setShowNotifs((v) => !v)}
              aria-label="Notifications"
              className="relative p-2 rounded-lg border border-slate-200 dark:border-slate-700 hover:bg-slate-100 dark:hover:bg-slate-800"
            >
              <Bell className="w-4 h-4" />
              {unreadCount > 0 && (
                <span className="absolute -top-1 -right-1 w-4 h-4 rounded-full bg-brand-600 text-white text-[10px] flex items-center justify-center">
                  {unreadCount}
                </span>
              )}
            </button>
            {showNotifs && (
              <div className="absolute right-0 top-12 w-80 rounded-xl border border-slate-200 dark:border-slate-700 bg-white dark:bg-slate-900 shadow-xl p-3 z-50">
                <p className="text-xs font-semibold mb-2">Notifications</p>
                {notifs.length === 0 ? (
                  <p className="text-xs text-slate-500">No notifications yet.</p>
                ) : (
                  <div className="space-y-2 max-h-60 overflow-y-auto">
                    {notifs.map((n) => (
                      <div key={n.id} className="p-2 rounded-lg bg-slate-50 dark:bg-slate-800 text-xs">
                        <p className="font-semibold">{n.title}</p>
                        <p className="text-slate-500 dark:text-slate-400 mt-0.5">{n.message}</p>
                      </div>
                    ))}
                  </div>
                )}
              </div>
            )}
          </div>
        </header>

        <main className="flex-1 p-6 overflow-y-auto">
          <Outlet />
        </main>
      </div>
    </div>
  );
}
