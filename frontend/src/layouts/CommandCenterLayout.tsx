import React, { useEffect, useState } from 'react';
import { NavLink, Outlet, useNavigate } from 'react-router-dom';
import {
  Activity,
  AudioWaveform,
  Brain,
  Clock,
  FileText,
  FolderKanban,
  Globe,
  Image as ImageIcon,
  Languages,
  LayoutDashboard,
  LogOut,
  Mic,
  Network,
  Plus,
  Search,
  Settings,
  Shield,
  ShieldAlert,
  Upload,
  X,
} from 'lucide-react';
import { api } from '../services/api';

const NAV_ITEMS = [
  { to: '/', label: 'Investigation Command Center', icon: LayoutDashboard },
  { to: '/cases', label: 'Case Management', icon: FolderKanban },
  { to: '/evidence', label: 'Digital Evidence Vault', icon: Shield },
  { to: '/audio-lab', label: 'WhatsApp Voice Evidence Lab', icon: AudioWaveform },
  { to: '/audio-deepfake', label: 'Audio Deepfake Detection', icon: Mic },
  { to: '/accent', label: 'Accent Classification', icon: Languages },
  { to: '/apk-analyzer', label: 'Android APK Analyzer', icon: ShieldAlert },
  { to: '/image-lab', label: 'Image Authenticity Lab', icon: ImageIcon },
  { to: '/correlation', label: 'Evidence Correlation Engine', icon: Network },
  { to: '/timeline', label: 'Forensic Timeline', icon: Clock },
  { to: '/threat-intel', label: 'Threat Intelligence', icon: Globe },
  { to: '/explainability', label: 'AI Explainability', icon: Brain },
  { to: '/reports', label: 'Forensic Report Studio', icon: FileText },
  { to: '/audit', label: 'Audit Logs', icon: Activity },
  { to: '/settings', label: 'Settings', icon: Settings },
];

export function CommandCenterLayout({ user, onLogout }: { user: any; onLogout: () => void }) {
  const [searchTerm, setSearchTerm] = useState('');
  const [results, setResults] = useState<any | null>(null);
  const navigate = useNavigate();

  useEffect(() => {
    const t = setTimeout(async () => {
      if (searchTerm.trim().length < 2) {
        setResults(null);
        return;
      }
      try {
        setResults(await api.search(searchTerm.trim()));
      } catch {
        setResults(null);
      }
    }, 250);
    return () => clearTimeout(t);
  }, [searchTerm]);

  return (
    <div className="min-h-screen flex bg-[#060d18] text-slate-100">
      <aside className="w-64 shrink-0 border-r border-slate-800/80 bg-[#091324] flex flex-col">
        <div className="px-4 py-4 border-b border-slate-800/80">
          <div className="text-sm font-bold tracking-wider text-white">CYBERTRACE AI</div>
          <div className="text-[10px] text-cyan-400 font-medium">Intelligent Digital Forensics Suite</div>
        </div>
        <nav className="flex-1 px-2.5 py-3 space-y-0.5 overflow-y-auto">
          {NAV_ITEMS.map(({ to, label, icon: Icon }) => (
            <NavLink
              key={to}
              to={to}
              end={to === '/'}
              className={({ isActive }) =>
                `flex items-center gap-2.5 px-3 py-2 rounded-lg text-xs font-medium transition ${
                  isActive
                    ? 'bg-cyan-500/15 text-cyan-300 border border-cyan-500/30'
                    : 'text-slate-400 hover:text-slate-100 hover:bg-slate-800/50 border border-transparent'
                }`
              }
            >
              <Icon className="h-4 w-4 shrink-0" />
              <span className="truncate">{label}</span>
            </NavLink>
          ))}
        </nav>
        <div className="p-3 border-t border-slate-800/80 flex items-center justify-between text-[11px]">
          <div>
            <div className="font-medium text-slate-200">{user?.username || 'investigator'}</div>
            <div className="text-slate-500 uppercase text-[10px]">{user?.role || 'admin'}</div>
          </div>
          <button onClick={onLogout} title="Sign Out" className="p-1.5 rounded-lg border border-slate-800 text-slate-400 hover:text-rose-300">
            <LogOut className="h-3.5 w-3.5" />
          </button>
        </div>
      </aside>

      <div className="flex-1 flex flex-col min-w-0">
        <header className="h-14 border-b border-slate-800/80 bg-[#060d18]/90 backdrop-blur px-5 flex items-center justify-between gap-4 sticky top-0 z-30">
          <div className="relative flex-1 max-w-xl">
            <Search className="h-4 w-4 text-slate-400 absolute left-3 top-1/2 -translate-y-1/2" />
            <input
              value={searchTerm}
              onChange={(e) => setSearchTerm(e.target.value)}
              placeholder="Search Case IDs, Evidence IDs, filenames, SHA-256 hashes, reports..."
              className="w-full pl-9 pr-8 py-1.5 rounded-lg bg-[#0b1526] border border-slate-800 text-xs text-slate-200 focus:outline-none focus:border-cyan-500"
            />
            {searchTerm && (
              <button onClick={() => { setSearchTerm(''); setResults(null); }} className="absolute right-2.5 top-1/2 -translate-y-1/2 text-slate-400">
                <X className="h-3.5 w-3.5" />
              </button>
            )}
            {results && (
              <div className="absolute left-0 right-0 top-11 rounded-xl border border-slate-700 bg-[#0b1526] shadow-2xl p-3 max-h-80 overflow-y-auto z-50 space-y-2 text-xs">
                {results.cases?.map((c: any) => (
                  <button key={c.case_id} onClick={() => { navigate(`/cases?case=${c.case_id}`); setResults(null); }} className="w-full text-left px-2.5 py-1.5 rounded hover:bg-slate-800 flex justify-between">
                    <span><strong className="font-mono text-cyan-300">{c.case_id}</strong> — {c.title}</span>
                    <span className="text-slate-400">{c.status}</span>
                  </button>
                ))}
                {results.evidence?.map((e: any) => (
                  <button key={e.evidence_id} onClick={() => { navigate(`/evidence?id=${e.evidence_id}`); setResults(null); }} className="w-full text-left px-2.5 py-1.5 rounded hover:bg-slate-800 flex justify-between">
                    <span><strong className="font-mono text-emerald-300">{e.evidence_id}</strong> — {e.filename}</span>
                    <span className="font-mono text-slate-400">{e.sha256.slice(0, 14)}...</span>
                  </button>
                ))}
                {!results.cases?.length && !results.evidence?.length && !results.reports?.length && (
                  <div className="text-slate-400">No matches found.</div>
                )}
              </div>
            )}
          </div>
          <div className="flex items-center gap-2 shrink-0">
            <button onClick={() => navigate('/cases?new=1')} className="inline-flex items-center gap-1.5 px-3 py-1.5 rounded-lg bg-cyan-600 hover:bg-cyan-500 text-white text-xs font-medium">
              <Plus className="h-3.5 w-3.5" /> New Investigation
            </button>
            <button onClick={() => navigate('/evidence?upload=1')} className="inline-flex items-center gap-1.5 px-3 py-1.5 rounded-lg border border-slate-700 bg-[#0b1526] hover:bg-slate-800 text-xs">
              <Upload className="h-3.5 w-3.5 text-cyan-400" /> Upload Evidence
            </button>
          </div>
        </header>

        <main className="flex-1 p-5 lg:p-6 max-w-[1600px] w-full mx-auto">
          <Outlet />
        </main>
      </div>
    </div>
  );
}
