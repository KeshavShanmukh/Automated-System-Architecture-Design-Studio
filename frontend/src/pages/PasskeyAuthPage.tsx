import { useState } from 'react';
import { Link, useNavigate } from 'react-router-dom';
import { Fingerprint } from 'lucide-react';
import { apiRequest } from '../api/client';
import { useAuthStore } from '../stores/useAuthStore';
import type { User } from '../types';
import { runPasskeyAuthenticationCeremony } from '../utils/webauthn';

export function PasskeyAuthPage() {
  const navigate = useNavigate();
  const { setUser } = useAuthStore();
  const [identifier, setIdentifier] = useState('');
  const [error, setError] = useState('');
  const [loading, setLoading] = useState(false);

  async function handlePasskeySignIn(e: React.FormEvent) {
    e.preventDefault();
    setError('');
    setLoading(true);
    try {
      if (!window.PublicKeyCredential) {
        throw new Error('WebAuthn Passkeys are not supported in this browser.');
      }
      const optsRes = await apiRequest<{ options: Record<string, unknown>; challenge: string }>(
        '/auth/passkeys/login/options',
        {
          method: 'POST',
          body: JSON.stringify({ identifier: identifier.trim() || null }),
        },
      );
      const assertion = await runPasskeyAuthenticationCeremony(optsRes.options);
      const verifyRes = await apiRequest<{ user: User; csrf_token: string }>('/auth/passkeys/login/verify', {
        method: 'POST',
        body: JSON.stringify({ challenge: optsRes.challenge, credential: assertion }),
      });
      setUser(verifyRes.user);
      navigate('/dashboard');
    } catch (err) {
      setError(err instanceof Error ? err.message : 'Passkey authentication failed.');
    } finally {
      setLoading(false);
    }
  }

  return (
    <div className="min-h-screen flex items-center justify-center bg-slate-950 text-slate-100 p-4">
      <div className="w-full max-w-md rounded-2xl border border-slate-800 bg-slate-900 p-8 shadow-2xl">
        <div className="flex items-center gap-3 mb-6">
          <div className="p-2.5 rounded-xl bg-brand-600">
            <Fingerprint className="w-6 h-6 text-white" />
          </div>
          <div>
            <h1 className="text-xl font-bold">Passkey Authentication</h1>
            <p className="text-xs text-slate-400">Standards-based FIDO2 / WebAuthn passwordless sign-in</p>
          </div>
        </div>

        {error && <div className="mb-4 p-3 rounded-lg bg-rose-500/10 border border-rose-500/30 text-rose-300 text-xs">{error}</div>}

        <form onSubmit={handlePasskeySignIn} className="space-y-4">
          <div>
            <label className="block text-xs font-medium text-slate-300 mb-1">
              Username or Email (optional for discoverable passkeys)
            </label>
            <input
              type="text"
              value={identifier}
              onChange={(e) => setIdentifier(e.target.value)}
              className="w-full rounded-lg bg-slate-950 border border-slate-700 px-3 py-2 text-sm"
              placeholder="architect@company.com"
            />
          </div>

          <button
            type="submit"
            disabled={loading}
            className="w-full py-2.5 rounded-lg bg-brand-600 hover:bg-brand-500 font-semibold text-sm disabled:opacity-50"
          >
            {loading ? 'Waiting for authenticator...' : 'Authenticate with Passkey'}
          </button>
        </form>

        <div className="mt-5 text-center text-xs text-slate-400">
          <Link to="/login" className="text-brand-400 hover:text-brand-300">
            Use password & TOTP instead
          </Link>
        </div>
      </div>
    </div>
  );
}
