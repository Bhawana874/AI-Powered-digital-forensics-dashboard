import React, { useState } from 'react';
import { Lock, ShieldCheck } from 'lucide-react';
import { api, TOKEN_KEY, USER_KEY } from '../services/api';

export function LoginPage({ onAuthenticated }: { onAuthenticated: (user: any) => void }) {
  const [mode, setMode] = useState<'login' | 'register'>('login');
  const [username, setUsername] = useState('investigator');
  const [password, setPassword] = useState('CyberTrace2026!');
  const [fullName, setFullName] = useState('');
  const [error, setError] = useState('');
  const [loading, setLoading] = useState(false);

  async function handleSubmit(e: React.FormEvent) {
    e.preventDefault();
    setError('');
    setLoading(true);
    try {
      if (mode === 'register') {
        await api.register({ username, password, full_name: fullName || username, role: 'investigator' });
      }
      const res = await api.login({ username, password });
      localStorage.setItem(TOKEN_KEY, res.access_token);
      localStorage.setItem(USER_KEY, JSON.stringify({ username: res.username, full_name: res.full_name, role: res.role }));
      onAuthenticated({ username: res.username, full_name: res.full_name, role: res.role });
    } catch (err: any) {
      setError(err?.response?.data?.detail || err.message || 'Authentication failed');
    } finally {
      setLoading(false);
    }
  }

  return (
    <div className="min-h-screen bg-[#060d18] text-slate-100 flex items-center justify-center p-4">
      <div className="w-full max-w-md rounded-2xl border border-slate-800 bg-[#0b1526] p-7 space-y-5 shadow-2xl">
        <div className="flex items-center gap-3">
          <div className="h-11 w-11 rounded-xl bg-gradient-to-br from-cyan-500/25 to-blue-600/25 border border-cyan-500/40 flex items-center justify-center">
            <ShieldCheck className="h-6 w-6 text-cyan-400" />
          </div>
          <div>
            <h1 className="text-lg font-bold tracking-wide text-white">CYBERTRACE AI</h1>
            <p className="text-[11px] text-cyan-400">Intelligent Digital Forensics & Investigation Suite</p>
          </div>
        </div>
        <p className="text-xs text-slate-400 border-l-2 border-cyan-500/50 pl-3">
          From Digital Evidence to Forensic Intelligence. Local-only deployment with immutable chain-of-custody tracking.
        </p>

        <form onSubmit={handleSubmit} className="space-y-3 text-xs">
          {mode === 'register' && (
            <div>
              <label className="block text-slate-400 mb-1">Full Name</label>
              <input required value={fullName} onChange={(e) => setFullName(e.target.value)} className="w-full rounded-lg bg-slate-950 border border-slate-800 px-3 py-2 text-slate-100" />
            </div>
          )}
          <div>
            <label className="block text-slate-400 mb-1">Investigator Username</label>
            <input required value={username} onChange={(e) => setUsername(e.target.value)} className="w-full rounded-lg bg-slate-950 border border-slate-800 px-3 py-2 text-slate-100" />
          </div>
          <div>
            <label className="block text-slate-400 mb-1">Password</label>
            <input required type="password" value={password} onChange={(e) => setPassword(e.target.value)} className="w-full rounded-lg bg-slate-950 border border-slate-800 px-3 py-2 text-slate-100" />
          </div>
          {error && <div className="text-rose-400 text-xs">{error}</div>}
          <button type="submit" disabled={loading} className="w-full py-2.5 rounded-lg bg-cyan-600 hover:bg-cyan-500 text-white font-semibold flex items-center justify-center gap-2 transition">
            <Lock className="h-3.5 w-3.5" />
            {loading ? 'Authenticating...' : mode === 'login' ? 'Sign In to Investigation Console' : 'Create Investigator Account'}
          </button>
        </form>

        <div className="flex items-center justify-between text-[11px] text-slate-400 pt-2 border-t border-slate-800">
          <span>Default: <code className="text-cyan-300">investigator</code> / <code className="text-cyan-300">CyberTrace2026!</code></span>
          <button onClick={() => setMode(mode === 'login' ? 'register' : 'login')} className="text-cyan-400 hover:underline">
            {mode === 'login' ? 'Register Investigator' : 'Back to Login'}
          </button>
        </div>
      </div>
    </div>
  );
}
