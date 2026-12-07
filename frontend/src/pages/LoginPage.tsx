import { useState } from 'react';
import { Link, useNavigate } from 'react-router-dom';
import { KeyRound, Lock } from 'lucide-react';
import { apiRequest, ApiError } from '../api/client';
import { useAuthStore } from '../stores/useAuthStore';
import type { User } from '../types';

export function LoginPage() {
  const navigate = useNavigate();
  const { setUser } = useAuthStore();
  const [identifier, setIdentifier] = useState('');
  const [password, setPassword] = useState('');
  const [totpCode, setTotpCode] = useState('');
  const [needsTotp, setNeedsTotp] = useState(false);
  const [resetMode, setResetMode] = useState(false);
  const [resetToken, setResetToken] = useState('');
  const [newPassword, setNewPassword] = useState('');
  const [message, setMessage] = useState('');
  const [error, setError] = useState('');
  const [submitting, setSubmitting] = useState(false);

  async function handleLogin(e: React.FormEvent) {
    e.preventDefault();
    setError('');
    setSubmitting(true);
    try {
      const res = await apiRequest<{ user: User; csrf_token: string }>('/auth/login', {
        method: 'POST',
        body: JSON.stringify({
          identifier,
          password,
          totp_code: totpCode.trim() || undefined,
        }),
      });
      setUser(res.user);
      navigate('/dashboard');
    } catch (err) {
      if (err instanceof ApiError && err.code === 'TOTP_REQUIRED') {
        setNeedsTotp(true);
        setError('Enter your 6-digit TOTP authenticator or backup code.');
      } else {
        setError(err instanceof Error ? err.message : 'Login failed.');
      }
    } finally {
      setSubmitting(false);
    }
  }

  async function handleRequestReset() {
    setError('');
    setMessage('');
    try {
      const res = await apiRequest<{ status: string; message?: string }>('/auth/password/reset-request', {
        method: 'POST',
        body: JSON.stringify({ identifier }),
      });
      setMessage(res.message || `Reset request status: ${res.status}`);
    } catch (err) {
      setError(err instanceof Error ? err.message : 'Reset request failed.');
    }
  }

  async function handleConfirmReset(e: React.FormEvent) {
    e.preventDefault();
    setError('');
    try {
      await apiRequest('/auth/password/reset-confirm', {
        method: 'POST',
        body: JSON.stringify({ token: resetToken, new_password: newPassword }),
      });
      setMessage('Password reset complete. You may now sign in.');
      setResetMode(false);
    } catch (err) {
      setError(err instanceof Error ? err.message : 'Failed to reset password.');
    }
  }

  return (
    <div className="min-h-screen flex items-center justify-center bg-slate-950 text-slate-100 p-4">
      <div className="w-full max-w-md rounded-2xl border border-slate-800 bg-slate-900 p-8 shadow-2xl">
        <div className="flex items-center gap-2.5 mb-6">
          <div className="p-2 rounded-xl bg-brand-600">
            <Lock className="w-5 h-5 text-white" />
          </div>
          <div>
            <h1 className="text-xl font-bold">Sign In to ASADS</h1>
            <p className="text-xs text-slate-400">Local Argon2id, TOTP MFA & WebAuthn Passkeys</p>
          </div>
        </div>

        {error && <div className="mb-4 p-3 rounded-lg bg-rose-500/10 border border-rose-500/30 text-rose-300 text-xs">{error}</div>}
        {message && <div className="mb-4 p-3 rounded-lg bg-emerald-500/10 border border-emerald-500/30 text-emerald-300 text-xs">{message}</div>}

        {!resetMode ? (
          <form onSubmit={handleLogin} className="space-y-4">
            <div>
              <label className="block text-xs font-medium text-slate-300 mb-1">Email or Username</label>
              <input
                type="text"
                required
                value={identifier}
                onChange={(e) => setIdentifier(e.target.value)}
                className="w-full rounded-lg bg-slate-950 border border-slate-700 px-3 py-2 text-sm focus:outline-none focus:border-brand-500"
                placeholder="architect@company.com"
              />
            </div>
            <div>
              <label className="block text-xs font-medium text-slate-300 mb-1">Password</label>
              <input
                type="password"
                required
                value={password}
                onChange={(e) => setPassword(e.target.value)}
                className="w-full rounded-lg bg-slate-950 border border-slate-700 px-3 py-2 text-sm focus:outline-none focus:border-brand-500"
              />
            </div>

            {needsTotp && (
              <div>
                <label className="block text-xs font-medium text-slate-300 mb-1">TOTP Code / Backup Code</label>
                <input
                  type="text"
                  value={totpCode}
                  onChange={(e) => setTotpCode(e.target.value)}
                  className="w-full rounded-lg bg-slate-950 border border-slate-700 px-3 py-2 text-sm"
                  placeholder="123456"
                />
              </div>
            )}

            <button
              type="submit"
              disabled={submitting}
              className="w-full py-2.5 rounded-lg bg-brand-600 hover:bg-brand-500 font-semibold text-sm disabled:opacity-50"
            >
              {submitting ? 'Signing in...' : 'Sign In'}
            </button>
          </form>
        ) : (
          <form onSubmit={handleConfirmReset} className="space-y-4">
            <div>
              <label className="block text-xs font-medium text-slate-300 mb-1">Email or Username</label>
              <div className="flex gap-2">
                <input
                  type="text"
                  value={identifier}
                  onChange={(e) => setIdentifier(e.target.value)}
                  className="flex-1 rounded-lg bg-slate-950 border border-slate-700 px-3 py-2 text-sm"
                />
                <button
                  type="button"
                  onClick={handleRequestReset}
                  className="px-3 py-2 rounded-lg bg-slate-800 hover:bg-slate-700 text-xs font-medium"
                >
                  Request
                </button>
              </div>
            </div>
            <div>
              <label className="block text-xs font-medium text-slate-300 mb-1">Reset Token</label>
              <input
                type="text"
                required
                value={resetToken}
                onChange={(e) => setResetToken(e.target.value)}
                className="w-full rounded-lg bg-slate-950 border border-slate-700 px-3 py-2 text-sm"
              />
            </div>
            <div>
              <label className="block text-xs font-medium text-slate-300 mb-1">New Password</label>
              <input
                type="password"
                required
                value={newPassword}
                onChange={(e) => setNewPassword(e.target.value)}
                className="w-full rounded-lg bg-slate-950 border border-slate-700 px-3 py-2 text-sm"
              />
            </div>
            <button type="submit" className="w-full py-2.5 rounded-lg bg-brand-600 hover:bg-brand-500 font-semibold text-sm">
              Confirm Password Reset
            </button>
          </form>
        )}

        <div className="mt-5 pt-5 border-t border-slate-800 space-y-2.5">
          <Link
            to="/passkey-login"
            className="w-full flex items-center justify-center gap-2 py-2.5 rounded-lg border border-slate-700 hover:bg-slate-800 text-sm font-medium"
          >
            <KeyRound className="w-4 h-4 text-brand-400" />
            Sign In with Passkey (WebAuthn)
          </Link>
          <div className="flex justify-between text-xs text-slate-400">
            <button type="button" onClick={() => setResetMode((v) => !v)} className="hover:text-slate-200">
              {resetMode ? 'Back to Login' : 'Forgot password?'}
            </button>
            <Link to="/register" className="text-brand-400 hover:text-brand-300">
              Create account
            </Link>
          </div>
        </div>
      </div>
    </div>
  );
}
