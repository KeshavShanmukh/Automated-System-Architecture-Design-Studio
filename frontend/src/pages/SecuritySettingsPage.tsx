import { useEffect, useState } from 'react';
import { Fingerprint, KeyRound, ShieldCheck, Trash2 } from 'lucide-react';
import { apiRequest } from '../api/client';
import { useAuthStore } from '../stores/useAuthStore';
import type { PasskeyRecord } from '../types';
import { runPasskeyRegistrationCeremony } from '../utils/webauthn';

export function SecuritySettingsPage() {
  const { user, fetchMe } = useAuthStore();
  const [passkeys, setPasskeys] = useState<PasskeyRecord[]>([]);
  const [passkeyName, setPasskeyName] = useState('Work Laptop Passkey');
  const [curPw, setCurPw] = useState('');
  const [newPw, setNewPw] = useState('');
  const [totpSetup, setTotpSetup] = useState<{ secret: string; qr_data_url: string; backup_codes: string[] } | null>(null);
  const [totpCode, setTotpCode] = useState('');
  const [msg, setMsg] = useState('');
  const [error, setError] = useState('');

  async function loadPasskeys() {
    const rows = await apiRequest<PasskeyRecord[]>('/auth/passkeys');
    setPasskeys(rows);
  }

  useEffect(() => {
    loadPasskeys();
  }, []);

  async function handleChangePassword(e: React.FormEvent) {
    e.preventDefault();
    setError('');
    try {
      await apiRequest('/auth/password/change', {
        method: 'POST',
        body: JSON.stringify({ current_password: curPw, new_password: newPw }),
      });
      setCurPw('');
      setNewPw('');
      setMsg('Password updated successfully.');
    } catch (err) {
      setError(err instanceof Error ? err.message : 'Failed to update password.');
    }
  }

  async function handleInitTotp() {
    const data = await apiRequest<{ secret: string; qr_data_url: string; backup_codes: string[] }>('/auth/totp/setup', {
      method: 'POST',
    });
    setTotpSetup(data);
  }

  async function handleEnableTotp(e: React.FormEvent) {
    e.preventDefault();
    setError('');
    try {
      await apiRequest('/auth/totp/verify', { method: 'POST', body: JSON.stringify({ code: totpCode }) });
      setTotpSetup(null);
      setTotpCode('');
      await fetchMe();
      setMsg('TOTP multi-factor authentication enabled.');
    } catch (err) {
      setError(err instanceof Error ? err.message : 'Invalid TOTP code.');
    }
  }

  async function handleDisableTotp(e: React.FormEvent) {
    e.preventDefault();
    setError('');
    try {
      await apiRequest('/auth/totp/disable', { method: 'POST', body: JSON.stringify({ code: totpCode }) });
      setTotpCode('');
      await fetchMe();
      setMsg('TOTP disabled.');
    } catch (err) {
      setError(err instanceof Error ? err.message : 'Invalid TOTP code.');
    }
  }

  async function handleAddPasskey(e: React.FormEvent) {
    e.preventDefault();
    setError('');
    try {
      if (!window.PublicKeyCredential) {
        throw new Error('WebAuthn Passkeys are not supported in this browser.');
      }
      const optsRes = await apiRequest<{ options: Record<string, unknown>; challenge: string }>(
        '/auth/passkeys/register/options',
        { method: 'POST', body: JSON.stringify({ name: passkeyName }) },
      );
      const cred = await runPasskeyRegistrationCeremony(optsRes.options);
      await apiRequest('/auth/passkeys/register/verify', {
        method: 'POST',
        body: JSON.stringify({ name: passkeyName, challenge: optsRes.challenge, credential: cred }),
      });
      setMsg(`Passkey "${passkeyName}" registered.`);
      await loadPasskeys();
    } catch (err) {
      setError(err instanceof Error ? err.message : 'Passkey registration failed.');
    }
  }

  async function handleRevokePasskey(id: string) {
    await apiRequest(`/auth/passkeys/${id}`, { method: 'DELETE' });
    await loadPasskeys();
  }

  return (
    <div className="space-y-6">
      <h1 className="text-2xl font-bold">Account Security, TOTP & Passkeys</h1>
      {msg && <div className="p-3 rounded-lg bg-emerald-500/10 text-emerald-400 text-xs">{msg}</div>}
      {error && <div className="p-3 rounded-lg bg-rose-500/10 text-rose-400 text-xs">{error}</div>}

      <div className="grid lg:grid-cols-2 gap-6">
        <form onSubmit={handleChangePassword} className="p-5 rounded-2xl border border-slate-800 bg-white dark:bg-slate-900 space-y-3">
          <h2 className="font-semibold text-sm flex items-center gap-2"><KeyRound className="w-4 h-4 text-brand-400" /> Change Password (Argon2id)</h2>
          <input type="password" required value={curPw} onChange={(e) => setCurPw(e.target.value)} placeholder="Current password" className="w-full rounded-lg border border-slate-700 bg-transparent px-3 py-2 text-sm" />
          <input type="password" required value={newPw} onChange={(e) => setNewPw(e.target.value)} placeholder="New password (12+ chars)" className="w-full rounded-lg border border-slate-700 bg-transparent px-3 py-2 text-sm" />
          <button type="submit" className="px-4 py-2 rounded-lg bg-brand-600 text-white text-sm font-semibold">Update Password</button>
        </form>

        <div className="p-5 rounded-2xl border border-slate-800 bg-white dark:bg-slate-900 space-y-3">
          <h2 className="font-semibold text-sm flex items-center gap-2"><ShieldCheck className="w-4 h-4 text-emerald-400" /> TOTP Multi-Factor Authentication</h2>
          {!user?.totp_enabled ? (
            <>
              {!totpSetup ? (
                <button onClick={handleInitTotp} className="px-4 py-2 rounded-lg bg-emerald-600 text-white text-sm font-semibold">Configure TOTP Authenticator</button>
              ) : (
                <form onSubmit={handleEnableTotp} className="space-y-3">
                  <img src={totpSetup.qr_data_url} alt="TOTP QR Code" className="w-36 h-36 rounded-lg bg-white p-1" />
                  <p className="text-xs font-mono">Secret: {totpSetup.secret}</p>
                  <p className="text-[11px] text-amber-300">Backup Codes: {totpSetup.backup_codes.join(', ')}</p>
                  <div className="flex gap-2">
                    <input value={totpCode} onChange={(e) => setTotpCode(e.target.value)} placeholder="6-digit code" className="rounded-lg border border-slate-700 bg-transparent px-3 py-1.5 text-sm" />
                    <button type="submit" className="px-3 py-1.5 rounded-lg bg-brand-600 text-white text-xs font-semibold">Verify & Enable</button>
                  </div>
                </form>
              )}
            </>
          ) : (
            <form onSubmit={handleDisableTotp} className="space-y-2">
              <p className="text-xs text-emerald-400">TOTP MFA is currently active on your account.</p>
              <div className="flex gap-2">
                <input value={totpCode} onChange={(e) => setTotpCode(e.target.value)} placeholder="Enter TOTP to disable" className="rounded-lg border border-slate-700 bg-transparent px-3 py-1.5 text-xs" />
                <button type="submit" className="px-3 py-1.5 rounded-lg bg-rose-600/20 text-rose-400 text-xs">Disable TOTP</button>
              </div>
            </form>
          )}
        </div>
      </div>

      <div className="p-5 rounded-2xl border border-slate-800 bg-white dark:bg-slate-900 space-y-4">
        <div className="flex flex-wrap items-center justify-between gap-3">
          <h2 className="font-semibold text-sm flex items-center gap-2"><Fingerprint className="w-4 h-4 text-brand-400" /> WebAuthn Passkeys ({passkeys.filter((p) => !p.revoked_at).length} active)</h2>
          <form onSubmit={handleAddPasskey} className="flex gap-2">
            <input value={passkeyName} onChange={(e) => setPasskeyName(e.target.value)} placeholder="Passkey label" className="rounded-lg border border-slate-700 bg-transparent px-3 py-1.5 text-xs" />
            <button type="submit" className="px-3 py-1.5 rounded-lg bg-brand-600 text-white text-xs font-semibold">Register New Passkey</button>
          </form>
        </div>
        <div className="divide-y divide-slate-800">
          {passkeys.map((pk) => (
            <div key={pk.id} className="py-3 flex items-center justify-between text-xs">
              <div>
                <p className="font-semibold">{pk.name} {pk.revoked_at && <span className="text-rose-400">(Revoked)</span>}</p>
                <p className="text-slate-400">Sign count: {pk.sign_count} • Transports: {pk.transports.join(', ') || 'standard'}</p>
              </div>
              {!pk.revoked_at && (
                <button onClick={() => handleRevokePasskey(pk.id)} className="px-2.5 py-1 rounded bg-rose-500/15 text-rose-400 flex items-center gap-1">
                  <Trash2 className="w-3 h-3" /> Revoke
                </button>
              )}
            </div>
          ))}
        </div>
      </div>
    </div>
  );
}
