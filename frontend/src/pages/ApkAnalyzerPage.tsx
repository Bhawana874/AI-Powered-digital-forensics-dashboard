import React, { useEffect, useState } from 'react';
import { useQuery, useQueryClient } from '@tanstack/react-query';
import { useSearchParams } from 'react-router-dom';
import { Download, Lock, Play, RefreshCw, ShieldAlert } from 'lucide-react';
import { api, withToken } from '../services/api';
import { EmptyState, StatusBadge, formatBytes } from '../components/ForensicUI';

const TABS = [
  'Overview',
  'Manifest',
  'Permissions',
  'Components',
  'API Indicators',
  'URLs and Domains',
  'YARA Results',
  'Risk Assessment',
  'Findings',
  'Report',
] as const;

export function ApkAnalyzerPage() {
  const [sp] = useSearchParams();
  const qc = useQueryClient();
  const [selectedId, setSelectedId] = useState(sp.get('id') || '');
  const [tab, setTab] = useState<(typeof TABS)[number]>('Overview');
  const [running, setRunning] = useState(false);

  const { data: apkItems = [] } = useQuery({
    queryKey: ['apk-evidence'],
    queryFn: () => api.listEvidence({ file_type: 'apk' }),
  });

  useEffect(() => {
    const qid = sp.get('id');
    if (qid) setSelectedId(qid);
    else if (!selectedId && apkItems.length > 0) setSelectedId(apkItems[0].evidence_id);
  }, [sp, apkItems, selectedId]);

  const ev = apkItems.find((e: any) => e.evidence_id === selectedId);
  const { data: apkData, refetch } = useQuery({
    queryKey: ['apk-res', selectedId],
    queryFn: () => (selectedId ? api.getApk(selectedId) : Promise.resolve(null)),
    enabled: Boolean(selectedId),
  });

  async function handleRun() {
    if (!selectedId) return;
    setRunning(true);
    try {
      await api.analyzeApk(selectedId);
      await refetch();
      qc.invalidateQueries();
    } finally {
      setRunning(false);
    }
  }

  const an = apkData?.analysis;

  return (
    <div className="space-y-5">
      <div className="flex flex-wrap justify-between items-center gap-3">
        <div>
          <h1 className="text-xl font-bold">Android APK Analyzer</h1>
          <p className="text-xs text-slate-400">Static manifest, permission taxonomy, component, API/URL indicator, YARA rule, and transparent 0–100 risk assessment.</p>
        </div>
        <div className="flex items-center gap-2">
          <select value={selectedId} onChange={(e) => setSelectedId(e.target.value)} className="rounded-lg bg-[#0b1526] border border-slate-800 px-3 py-2 text-xs min-w-[240px]">
            {apkItems.length === 0 && <option value="">No APK evidence uploaded</option>}
            {apkItems.map((e: any) => <option key={e.evidence_id} value={e.evidence_id}>{e.evidence_id} — {e.original_filename}</option>)}
          </select>
          <button onClick={handleRun} disabled={!selectedId || running} className="inline-flex items-center gap-1.5 px-3.5 py-2 rounded-lg bg-cyan-600 hover:bg-cyan-500 disabled:opacity-50 text-white text-xs font-medium">
            {running ? <RefreshCw className="h-3.5 w-3.5 animate-spin" /> : <Play className="h-3.5 w-3.5" />} Analyze APK Statically
          </button>
        </div>
      </div>

      <div className="rounded-lg border border-emerald-500/30 bg-emerald-950/25 px-3.5 py-2 text-xs text-emerald-200 flex items-center gap-2">
        <Lock className="h-4 w-4 text-emerald-400 shrink-0" />
        <span><strong>STATIC-ONLY POLICY:</strong> Uploaded APK packages are never executed or installed on the host.</span>
      </div>

      {!ev ? (
        <EmptyState icon={ShieldAlert} title="No APK Evidence Available" description="Upload an .apk file in the Digital Evidence Vault to inspect it statically." />
      ) : (
        <>
          <div className="flex flex-wrap gap-1.5 border-b border-slate-800 pb-2">
            {TABS.map((t) => (
              <button key={t} onClick={() => setTab(t)} className={`px-3 py-1.5 rounded-lg text-xs font-medium ${tab === t ? 'bg-cyan-500/20 text-cyan-300 border border-cyan-500/40' : 'text-slate-400 hover:text-slate-200'}`}>
                {t}
              </button>
            ))}
          </div>

          {!an ? (
            <EmptyState icon={ShieldAlert} title="APK Not Yet Analyzed" description={`Click 'Analyze APK Statically' to examine ${ev.original_filename} (${formatBytes(ev.file_size)}).`} />
          ) : (
            <div className="rounded-xl border border-slate-800 bg-[#0b1526] p-5 text-xs space-y-4">
              {tab === 'Overview' && (
                <div className="space-y-3">
                  <div className="flex flex-wrap justify-between items-center gap-3">
                    <div>
                      <div className="text-slate-400">Package Identifier</div>
                      <div className="text-lg font-mono font-bold text-cyan-300">{an.package_name || 'N/A'}</div>
                    </div>
                    <div className="flex items-center gap-2">
                      <StatusBadge status={an.risk_category} />
                      <span className="font-mono font-bold text-sm">{an.risk_score}/100 — {an.classification}</span>
                    </div>
                  </div>
                  <div className="grid grid-cols-2 md:grid-cols-4 gap-3">
                    <div className="rounded bg-[#060d18] p-3 border border-slate-800">Version: {an.version_name || 'N/A'}</div>
                    <div className="rounded bg-[#060d18] p-3 border border-slate-800">Min/Target SDK: {an.min_sdk || '-'} / {an.target_sdk || '-'}</div>
                    <div className="rounded bg-[#060d18] p-3 border border-slate-800">Permissions: {an.permissions?.total || 0}</div>
                    <div className="rounded bg-[#060d18] p-3 border border-slate-800">YARA Matches: {an.yara_matches?.length || 0}</div>
                  </div>
                </div>
              )}

              {tab === 'Manifest' && (
                <div className="space-y-2">
                  <div>Parser: {an.manifest.parser_used} | Debuggable: {String(an.manifest.debuggable)}</div>
                  <div>DEX Files: <pre className="mt-1 bg-[#060d18] p-2 rounded border border-slate-800 font-mono">{JSON.stringify(an.manifest.dex_files, null, 2)}</pre></div>
                  <div>Certificates: <pre className="mt-1 bg-[#060d18] p-2 rounded border border-slate-800 font-mono">{JSON.stringify(an.manifest.certificates, null, 2)}</pre></div>
                </div>
              )}

              {tab === 'Permissions' && (
                <div className="space-y-2">
                  <div className="text-amber-300">{an.permissions.disclaimer}</div>
                  <div className="space-y-1.5 max-h-80 overflow-y-auto">
                    {(an.permissions.items || []).map((p: any, i: number) => (
                      <div key={i} className="rounded bg-[#060d18] border border-slate-800 px-3 py-2 flex justify-between items-center">
                        <div>
                          <div className="font-mono text-slate-200">{p.permission}</div>
                          <div className="text-slate-400">{p.capability} — {p.explanation}</div>
                        </div>
                        <StatusBadge status={p.category === 'special_sensitive' ? 'high' : p.category === 'dangerous' ? 'medium' : 'low'} />
                      </div>
                    ))}
                  </div>
                </div>
              )}

              {tab === 'Components' && (
                <div className="grid grid-cols-1 md:grid-cols-2 gap-3">
                  <div><strong>Activities ({an.manifest.activities.length}):</strong><pre className="mt-1 bg-[#060d18] p-2 rounded border border-slate-800 max-h-48 overflow-y-auto">{an.manifest.activities.join('\n') || 'None'}</pre></div>
                  <div><strong>Services ({an.manifest.services.length}):</strong><pre className="mt-1 bg-[#060d18] p-2 rounded border border-slate-800 max-h-48 overflow-y-auto">{an.manifest.services.join('\n') || 'None'}</pre></div>
                  <div><strong>Receivers ({an.manifest.receivers.length}):</strong><pre className="mt-1 bg-[#060d18] p-2 rounded border border-slate-800 max-h-48 overflow-y-auto">{an.manifest.receivers.join('\n') || 'None'}</pre></div>
                  <div><strong>Native Libraries ({an.manifest.native_libraries.length}):</strong><pre className="mt-1 bg-[#060d18] p-2 rounded border border-slate-800 max-h-48 overflow-y-auto">{an.manifest.native_libraries.join('\n') || 'None'}</pre></div>
                </div>
              )}

              {tab === 'API Indicators' && (
                <div className="space-y-1.5 max-h-80 overflow-y-auto">
                  {(an.indicators?.api_findings || []).map((a: any, i: number) => (
                    <div key={i} className="rounded bg-[#060d18] border border-slate-800 px-3 py-2 flex justify-between">
                      <div>
                        <div className="font-semibold text-slate-200">{a.indicator}</div>
                        <div className="text-slate-400">{a.why} • Location: <span className="font-mono">{a.location}</span></div>
                      </div>
                      <StatusBadge status={a.severity} />
                    </div>
                  ))}
                  {!(an.indicators?.api_findings || []).length && <div className="text-slate-400">No suspicious static API patterns detected.</div>}
                </div>
              )}

              {tab === 'URLs and Domains' && (
                <div className="grid grid-cols-1 md:grid-cols-3 gap-3 font-mono">
                  <div><strong className="font-sans">URLs:</strong><pre className="mt-1 bg-[#060d18] p-2 rounded border border-slate-800 max-h-60 overflow-y-auto">{(an.indicators?.urls || []).join('\n') || 'None'}</pre></div>
                  <div><strong className="font-sans">Domains:</strong><pre className="mt-1 bg-[#060d18] p-2 rounded border border-slate-800 max-h-60 overflow-y-auto">{(an.indicators?.domains || []).join('\n') || 'None'}</pre></div>
                  <div><strong className="font-sans">IPv4 Addresses:</strong><pre className="mt-1 bg-[#060d18] p-2 rounded border border-slate-800 max-h-60 overflow-y-auto">{(an.indicators?.ip_addresses || []).join('\n') || 'None'}</pre></div>
                </div>
              )}

              {tab === 'YARA Results' && (
                <div className="space-y-2">
                  {(an.yara_matches || []).map((y: any, i: number) => (
                    <div key={i} className="rounded bg-[#060d18] border border-slate-800 p-3">
                      <div className="flex justify-between"><strong className="font-mono text-amber-300">{y.rule_name}</strong><StatusBadge status={y.severity} /></div>
                      <div className="text-slate-300 mt-1">{y.description}</div>
                      <div className="text-slate-500 text-[11px] mt-0.5">Location: {y.location} • False-positive note: {y.false_positive_note}</div>
                    </div>
                  ))}
                  {!(an.yara_matches || []).length && <div className="text-slate-400">No YARA rules matched.</div>}
                </div>
              )}

              {tab === 'Risk Assessment' && (
                <div className="space-y-3">
                  <div className="text-amber-300">{an.limitations}</div>
                  {(an.risk_breakdown || []).map((b: any, i: number) => (
                    <div key={i} className="rounded bg-[#060d18] border border-slate-800 px-3 py-2 flex justify-between">
                      <div><strong>{b.rule}</strong> — <span className="text-slate-400">{b.detail}</span></div>
                      <span className="font-mono text-cyan-300">+{b.points} / {b.max}</span>
                    </div>
                  ))}
                </div>
              )}

              {tab === 'Findings' && (
                <div className="space-y-1.5">
                  <div><strong>Classification:</strong> {an.classification} ({an.risk_score}/100 — {an.risk_category})</div>
                  <div><strong>Package:</strong> {an.package_name} | <strong>SHA-256:</strong> <span className="font-mono">{ev.sha256}</span></div>
                </div>
              )}

              {tab === 'Report' && (
                <button onClick={async () => { const r = await api.createReport({ case_id: ev.case_id, evidence_id: ev.evidence_id, report_type: 'apk_static', format: 'pdf' }); window.open(withToken(`/api/reports/${r.report_id}/download`), '_blank'); }} className="inline-flex items-center gap-1.5 px-4 py-2 rounded-lg bg-cyan-600 text-white font-medium">
                  <Download className="h-4 w-4" /> Generate & Download APK Static Analysis PDF
                </button>
              )}
            </div>
          )}
        </>
      )}
    </div>
  );
}
