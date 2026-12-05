import React from 'react';
import { useQuery } from '@tanstack/react-query';
import { useNavigate } from 'react-router-dom';
import {
  Activity,
  AudioWaveform,
  Brain,
  FileText,
  FolderKanban,
  Image as ImageIcon,
  Plus,
  ShieldAlert,
  ShieldCheck,
} from 'lucide-react';
import { Bar, BarChart, Cell, Pie, PieChart, ResponsiveContainer, Tooltip, XAxis, YAxis } from 'recharts';
import { api } from '../services/api';
import { EmptyState, StatusBadge } from '../components/ForensicUI';

const PIE_COLORS = ['#22d3ee', '#f59e0b', '#fb7185', '#34d399'];

export function DashboardPage() {
  const navigate = useNavigate();
  const { data, isLoading } = useQuery({
    queryKey: ['dashboard'],
    queryFn: api.dashboard,
    refetchInterval: 6000,
  });

  if (isLoading) return <div className="p-8 text-xs text-slate-400">Loading CyberTrace AI telemetry...</div>;
  if (!data) return <div className="p-6 text-xs text-rose-300">Unable to reach CyberTrace AI backend on port 8000.</div>;

  const m = data.metrics;
  const isEmpty = m.total_cases === 0 && m.total_evidence === 0;

  const kpis = [
    { label: 'Total Cases', value: m.total_cases, sub: `${m.active_investigations} active`, icon: FolderKanban, tone: 'text-cyan-400' },
    { label: 'Evidence Files', value: m.total_evidence, sub: `${data.integrity_status.VERIFIED || 0} verified`, icon: ShieldCheck, tone: 'text-emerald-400' },
    { label: 'Audio Analyzed', value: m.audio_analyzed, sub: 'Voice & spectral', icon: AudioWaveform, tone: 'text-sky-400' },
    { label: 'APK Analyzed', value: m.apk_analyzed, sub: 'Static malware', icon: ShieldAlert, tone: 'text-orange-400' },
    { label: 'Images Analyzed', value: m.images_analyzed, sub: 'ELA & deepfake', icon: ImageIcon, tone: 'text-indigo-400' },
    { label: 'Pending Jobs', value: m.pending_jobs, sub: 'Async queue', icon: Activity, tone: 'text-amber-400' },
    { label: 'Completed Reports', value: m.completed_reports, sub: 'PDF / JSON / CSV', icon: FileText, tone: 'text-teal-400' },
    { label: 'AI Models Registered', value: data.model_indicators.length, sub: `${data.model_indicators.filter((x: any) => x.status === 'ready').length} ready`, icon: Brain, tone: 'text-purple-400' },
  ];

  return (
    <div className="space-y-6">
      <div>
        <h1 className="text-xl font-bold tracking-tight">Investigation Command Center</h1>
        <p className="text-xs text-slate-400">From Digital Evidence to Forensic Intelligence. All metrics computed live from local SQLite records.</p>
      </div>

      <div className="grid grid-cols-2 md:grid-cols-4 gap-3.5">
        {kpis.map((k) => (
          <div key={k.label} className="rounded-xl border border-slate-800 bg-[#0b1526] p-4">
            <div className="flex items-center justify-between">
              <span className="text-xs text-slate-400">{k.label}</span>
              <k.icon className={`h-4 w-4 ${k.tone}`} />
            </div>
            <div className="text-2xl font-bold font-mono mt-2">{k.value}</div>
            <div className="text-[11px] text-slate-500 mt-0.5">{k.sub}</div>
          </div>
        ))}
      </div>

      {isEmpty ? (
        <EmptyState
          title="No Investigation Cases Recorded"
          description="CyberTrace AI displays live database metrics only. Create an investigation case and upload audio, APK, or image evidence to begin forensic analysis."
          action={
            <button onClick={() => navigate('/cases?new=1')} className="inline-flex items-center gap-1.5 px-4 py-2 rounded-lg bg-cyan-600 hover:bg-cyan-500 text-white text-xs font-medium">
              <Plus className="h-4 w-4" /> Create First Investigation Case
            </button>
          }
        />
      ) : (
        <>
          <div className="grid grid-cols-1 lg:grid-cols-3 gap-4">
            <div className="rounded-xl border border-slate-800 bg-[#0b1526] p-4">
              <h3 className="text-sm font-semibold mb-3">Evidence Type Distribution</h3>
              <div className="h-52">
                <ResponsiveContainer width="100%" height="100%">
                  <BarChart data={data.evidence_distribution}>
                    <XAxis dataKey="name" tick={{ fill: '#94a3b8', fontSize: 11 }} />
                    <YAxis allowDecimals={false} tick={{ fill: '#94a3b8', fontSize: 11 }} />
                    <Tooltip contentStyle={{ backgroundColor: '#091324', borderColor: '#334155', fontSize: 12 }} />
                    <Bar dataKey="count" fill="#22d3ee" radius={[4, 4, 0, 0]} />
                  </BarChart>
                </ResponsiveContainer>
              </div>
            </div>

            <div className="rounded-xl border border-slate-800 bg-[#0b1526] p-4">
              <h3 className="text-sm font-semibold mb-3">APK Severity Distribution</h3>
              <div className="h-52">
                <ResponsiveContainer width="100%" height="100%">
                  <PieChart>
                    <Pie data={data.severity_distribution.filter((d: any) => d.count > 0)} dataKey="count" nameKey="name" cx="50%" cy="50%" innerRadius={40} outerRadius={72} paddingAngle={3}>
                      {data.severity_distribution.map((_: any, i: number) => <Cell key={i} fill={PIE_COLORS[i % PIE_COLORS.length]} />)}
                    </Pie>
                    <Tooltip contentStyle={{ backgroundColor: '#091324', borderColor: '#334155', fontSize: 12 }} />
                  </PieChart>
                </ResponsiveContainer>
              </div>
            </div>

            <div className="rounded-xl border border-slate-800 bg-[#0b1526] p-4 space-y-2">
              <h3 className="text-sm font-semibold mb-2">Evidence Integrity Status</h3>
              {(['VERIFIED', 'MODIFIED', 'MISSING', 'ERROR'] as const).map((st) => (
                <div key={st} className="flex justify-between items-center rounded-lg bg-[#060d18] border border-slate-800 px-3 py-2 text-xs">
                  <StatusBadge status={st} />
                  <span className="font-mono font-bold">{data.integrity_status[st] || 0}</span>
                </div>
              ))}
            </div>
          </div>

          <div className="grid grid-cols-1 lg:grid-cols-3 gap-4">
            <div className="rounded-xl border border-slate-800 bg-[#0b1526] p-4">
              <h3 className="text-sm font-semibold mb-3">Recent Investigation Activities</h3>
              <div className="space-y-2 max-h-72 overflow-y-auto">
                {data.recent_activities.map((a: any) => (
                  <div key={a.event_id} className="rounded-lg bg-[#060d18] border border-slate-800/80 p-2.5 text-xs">
                    <div className="flex justify-between font-mono text-[10px] text-slate-500">
                      <span>{a.case_id}{a.evidence_id ? ` / ${a.evidence_id}` : ''}</span>
                      <span>{new Date(a.timestamp).toLocaleTimeString()}</span>
                    </div>
                    <div className="text-slate-200 mt-1">{a.description}</div>
                  </div>
                ))}
              </div>
            </div>

            <div className="rounded-xl border border-slate-800 bg-[#0b1526] p-4">
              <h3 className="text-sm font-semibold mb-3">Recent Analysis Jobs</h3>
              <div className="space-y-2 max-h-72 overflow-y-auto">
                {data.recent_analyses.map((j: any) => (
                  <div key={j.job_id} className="rounded-lg bg-[#060d18] border border-slate-800/80 p-2.5 text-xs flex justify-between items-center">
                    <div>
                      <div className="font-mono text-cyan-300">{j.evidence_id}</div>
                      <div className="text-[11px] text-slate-400">{j.job_type} • {j.progress}%</div>
                    </div>
                    <StatusBadge status={j.status} />
                  </div>
                ))}
              </div>
            </div>

            <div className="rounded-xl border border-slate-800 bg-[#0b1526] p-4">
              <h3 className="text-sm font-semibold mb-3">AI Model Performance Indicators</h3>
              <div className="space-y-2 max-h-72 overflow-y-auto">
                {data.model_indicators.map((mi: any) => (
                  <div key={mi.model_id} className="rounded-lg bg-[#060d18] border border-slate-800/80 p-2.5 text-xs space-y-1">
                    <div className="flex justify-between items-center">
                      <span className="font-medium text-slate-200 truncate">{mi.model_name}</span>
                      <StatusBadge status={mi.status} />
                    </div>
                    <div className="font-mono text-[10px] text-slate-400">
                      {Object.keys(mi.metrics || {}).length ? JSON.stringify(mi.metrics) : 'Awaiting offline training dataset'}
                    </div>
                  </div>
                ))}
              </div>
            </div>
          </div>
        </>
      )}
    </div>
  );
}
