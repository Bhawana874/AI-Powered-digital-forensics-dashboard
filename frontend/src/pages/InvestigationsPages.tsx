import React, { useEffect, useMemo, useState } from 'react';
import { useQuery, useQueryClient } from '@tanstack/react-query';
import { Background, Controls, MiniMap, ReactFlow, type Edge, type Node } from '@xyflow/react';
import '@xyflow/react/dist/style.css';
import { Activity, Brain, Clock, Cpu, Download, FileText, Globe, Link2, Network, Plus, Search, Settings } from 'lucide-react';
import { api, withToken } from '../services/api';
import { EmptyState, LimitationBanner, StatusBadge } from '../components/ForensicUI';

export function CorrelationPage() {
  const qc = useQueryClient();
  const [caseId, setCaseId] = useState('');
  const [srcEv, setSrcEv] = useState('');
  const [tgtEv, setTgtEv] = useState('');
  const [indVal, setIndVal] = useState('');
  const [matchType, setMatchType] = useState<'investigator_hypothesis' | 'possible_association' | 'direct_match'>('investigator_hypothesis');

  const { data: cases = [] } = useQuery({ queryKey: ['cases-corr'], queryFn: () => api.listCases() });
  useEffect(() => {
    if (!caseId && cases.length > 0) setCaseId(cases[0].case_id);
  }, [cases, caseId]);

  const { data: graph, refetch } = useQuery({
    queryKey: ['corr-graph', caseId],
    queryFn: () => (caseId ? api.getCorrelation(caseId) : Promise.resolve(null)),
    enabled: Boolean(caseId),
  });

  const { flowNodes, flowEdges } = useMemo(() => {
    if (!graph) return { flowNodes: [] as Node[], flowEdges: [] as Edge[] };
    const evs = graph.nodes.filter((n: any) => n.node_type === 'evidence');
    const inds = graph.nodes.filter((n: any) => n.node_type !== 'evidence');
    const nodes: Node[] = [];
    evs.forEach((n: any, i: number) => {
      nodes.push({
        id: n.id,
        position: { x: 80 + (i % 3) * 260, y: 40 + Math.floor(i / 3) * 130 },
        data: { label: `${n.id}\n${n.label}` },
        style: { background: '#0c4a6e', color: '#e0f2fe', border: '1px solid #22d3ee', borderRadius: 10, padding: 10, fontSize: 11, width: 200 },
      });
    });
    inds.forEach((n: any, i: number) => {
      nodes.push({
        id: n.id,
        position: { x: 80 + (i % 4) * 230, y: 240 + Math.floor(i / 4) * 100 },
        data: { label: `[${n.category}] ${n.label}` },
        style: { background: '#78350f', color: '#fde68a', border: '1px solid #f59e0b', borderRadius: 8, padding: 8, fontSize: 10, width: 190 },
      });
    });
    const edges: Edge[] = (graph.edges || []).map((e: any) => ({
      id: e.id,
      source: e.source,
      target: e.target,
      label: e.match_type,
      style: { stroke: e.match_type === 'direct_match' ? '#22d3ee' : '#94a3b8' },
      labelStyle: { fill: '#94a3b8', fontSize: 9 },
    }));
    return { flowNodes: nodes, flowEdges: edges };
  }, [graph]);

  async function handleLink(e: React.FormEvent) {
    e.preventDefault();
    if (!caseId || !srcEv || !tgtEv || !indVal) return;
    await api.addRelationship({ case_id: caseId, source_evidence_id: srcEv, target_evidence_id: tgtEv, matching_indicator: indVal, match_type: matchType });
    setIndVal('');
    refetch();
    qc.invalidateQueries();
  }

  return (
    <div className="space-y-5">
      <div className="flex flex-wrap justify-between items-center gap-3">
        <div>
          <h1 className="text-xl font-bold">Evidence Correlation Engine</h1>
          <p className="text-xs text-slate-400">NetworkX multimodal correlation graph distinguishing direct observable matches, possible associations, and investigator hypotheses.</p>
        </div>
        <select value={caseId} onChange={(e) => setCaseId(e.target.value)} className="rounded-lg bg-[#0b1526] border border-slate-800 px-3 py-2 text-xs">
          {cases.map((c: any) => <option key={c.case_id} value={c.case_id}>{c.case_id} — {c.title}</option>)}
        </select>
      </div>

      <LimitationBanner text="Direct matches reflect identical technical observables (URL, domain, IP, hash). Similar metadata does NOT automatically connect individuals or prove guilt." />

      {!graph ? (
        <EmptyState icon={Network} title="Select a Case" description="Select a case to inspect cross-modal relationships." />
      ) : (
        <div className="grid grid-cols-1 lg:grid-cols-12 gap-4">
          <div className="lg:col-span-8 rounded-xl border border-slate-800 bg-[#060d18] overflow-hidden" style={{ height: 460 }}>
            <ReactFlow nodes={flowNodes} edges={flowEdges} fitView>
              <Background color="#1e293b" gap={18} />
              <Controls />
              <MiniMap style={{ backgroundColor: '#0b1526' }} />
            </ReactFlow>
          </div>
          <div className="lg:col-span-4 space-y-4 text-xs">
            <div className="rounded-xl border border-slate-800 bg-[#0b1526] p-4 space-y-2">
              <h3 className="text-sm font-semibold">Direct Matches ({graph.direct_matches.length})</h3>
              {graph.direct_matches.length === 0 ? <div className="text-slate-500">No shared observables across multiple files yet.</div> : graph.direct_matches.map((dm: any, i: number) => (
                <div key={i} className="rounded bg-[#060d18] border border-cyan-500/30 p-2">
                  <div className="font-mono text-cyan-300">{dm.indicator_type}: {dm.value}</div>
                  <div className="text-slate-300 mt-0.5">{dm.explanation}</div>
                </div>
              ))}
            </div>
            <form onSubmit={handleLink} className="rounded-xl border border-slate-800 bg-[#0b1526] p-4 space-y-2">
              <h3 className="text-sm font-semibold flex items-center gap-1.5"><Link2 className="h-4 w-4 text-cyan-400" /> Record Relationship</h3>
              <select value={srcEv} onChange={(e) => setSrcEv(e.target.value)} className="w-full rounded bg-[#060d18] border border-slate-800 px-2.5 py-1.5">
                <option value="">Source evidence...</option>
                {graph.nodes.filter((n: any) => n.node_type === 'evidence').map((n: any) => <option key={n.id} value={n.id}>{n.id} — {n.label}</option>)}
              </select>
              <select value={tgtEv} onChange={(e) => setTgtEv(e.target.value)} className="w-full rounded bg-[#060d18] border border-slate-800 px-2.5 py-1.5">
                <option value="">Target evidence...</option>
                {graph.nodes.filter((n: any) => n.node_type === 'evidence').map((n: any) => <option key={n.id} value={n.id}>{n.id} — {n.label}</option>)}
              </select>
              <select value={matchType} onChange={(e) => setMatchType(e.target.value as any)} className="w-full rounded bg-[#060d18] border border-slate-800 px-2.5 py-1.5">
                <option value="investigator_hypothesis">Investigator Hypothesis</option>
                <option value="possible_association">Possible Association</option>
                <option value="direct_match">Direct Verified Match</option>
              </select>
              <input required value={indVal} onChange={(e) => setIndVal(e.target.value)} placeholder="Matching indicator / rationale" className="w-full rounded bg-[#060d18] border border-slate-800 px-2.5 py-1.5" />
              <button type="submit" className="w-full py-1.5 rounded bg-cyan-600 text-white font-medium">Add Correlation Link</button>
            </form>
          </div>
        </div>
      )}
    </div>
  );
}

export function TimelinePage() {
  const qc = useQueryClient();
  const [caseId, setCaseId] = useState('');
  const [desc, setDesc] = useState('');
  const [ts, setTs] = useState('');

  const { data: cases = [] } = useQuery({ queryKey: ['cases-tl'], queryFn: () => api.listCases() });
  const { data: events = [] } = useQuery({ queryKey: ['timeline', caseId], queryFn: () => api.listTimeline(caseId ? { case_id: caseId } : undefined) });

  async function handleAdd(e: React.FormEvent) {
    e.preventDefault();
    const cid = caseId || cases[0]?.case_id;
    if (!cid || !ts || !desc) return;
    await api.addTimeline({ case_id: cid, timestamp: new Date(ts).toISOString(), description: desc });
    setDesc('');
    qc.invalidateQueries({ queryKey: ['timeline'] });
  }

  return (
    <div className="space-y-5">
      <div className="flex flex-wrap justify-between items-center gap-3">
        <div>
          <h1 className="text-xl font-bold">Forensic Timeline</h1>
          <p className="text-xs text-slate-400">Chronological event ledger displaying explicit timestamp source and timezone.</p>
        </div>
        <div className="flex gap-2">
          <select value={caseId} onChange={(e) => setCaseId(e.target.value)} className="rounded-lg bg-[#0b1526] border border-slate-800 px-3 py-1.5 text-xs">
            <option value="">All Cases</option>
            {cases.map((c: any) => <option key={c.case_id} value={c.case_id}>{c.case_id}</option>)}
          </select>
          <a href={withToken(`/api/timeline/export${caseId ? `?case_id=${caseId}` : ''}`)} className="inline-flex items-center gap-1 px-3 py-1.5 rounded-lg border border-slate-700 text-xs">
            <Download className="h-3.5 w-3.5" /> Export JSON
          </a>
        </div>
      </div>

      {cases.length > 0 && (
        <form onSubmit={handleAdd} className="rounded-xl border border-slate-800 bg-[#0b1526] p-3.5 flex flex-wrap gap-2 text-xs">
          <input type="datetime-local" required value={ts} onChange={(e) => setTs(e.target.value)} className="rounded bg-[#060d18] border border-slate-800 px-2.5 py-1.5" />
          <input required value={desc} onChange={(e) => setDesc(e.target.value)} placeholder="Add investigator milestone..." className="flex-1 rounded bg-[#060d18] border border-slate-800 px-3 py-1.5" />
          <button type="submit" className="px-3 py-1.5 rounded bg-cyan-600 text-white font-medium inline-flex items-center gap-1"><Plus className="h-3.5 w-3.5" /> Add</button>
        </form>
      )}

      <div className="space-y-2">
        {events.map((e: any) => (
          <div key={e.event_id} className="rounded-xl border border-slate-800 bg-[#0b1526] px-4 py-3 text-xs flex justify-between items-center gap-3">
            <div>
              <div className="flex items-center gap-2 font-mono">
                <span className="text-cyan-300">{new Date(e.timestamp).toLocaleString()} ({e.timezone_label})</span>
                <StatusBadge status={e.timestamp_source} />
                <StatusBadge status={e.event_type} />
              </div>
              <div className="text-slate-200 mt-1">{e.description}</div>
            </div>
            <span className="text-slate-500">{e.case_id}</span>
          </div>
        ))}
        {events.length === 0 && <EmptyState icon={Clock} title="No Timeline Events" description="Timeline events populate automatically during uploads, analyses, and report exports." />}
      </div>
    </div>
  );
}

export function ThreatIntelPage() {
  const qc = useQueryClient();
  const [provider, setProvider] = useState('virustotal');
  const [obsType, setObsType] = useState('hash');
  const [val, setVal] = useState('');
  const [confirmed, setConfirmed] = useState(false);
  const [err, setErr] = useState('');

  const { data: status } = useQuery({ queryKey: ['ti-stat'], queryFn: api.intelStatus });
  const { data: history = [] } = useQuery({ queryKey: ['ti-hist'], queryFn: () => api.listNetworkIntel() });

  async function handleQuery(e: React.FormEvent) {
    e.preventDefault();
    setErr('');
    try {
      await api.queryNetworkIntel({ provider, observable_type: obsType, observable_value: val, user_confirmed: confirmed });
      setVal('');
      setConfirmed(false);
      qc.invalidateQueries({ queryKey: ['ti-hist'] });
    } catch (ex: any) {
      setErr(ex?.response?.data?.detail || ex.message);
    }
  }

  return (
    <div className="space-y-5">
      <div>
        <h1 className="text-xl font-bold">Threat Intelligence</h1>
        <p className="text-xs text-slate-400">Optional VirusTotal, URLScan, AbuseIPDB, and AlienVault OTX observable lookups. Never uploads original files.</p>
      </div>
      <LimitationBanner text={`External APIs Enabled: ${status?.external_threat_intel_enabled ? 'YES' : 'NO (Disabled until configured in .env)'}. Never fabricate threat intelligence results.`} />
      <form onSubmit={handleQuery} className="rounded-xl border border-slate-800 bg-[#0b1526] p-4 space-y-3 text-xs">
        <div className="grid grid-cols-1 md:grid-cols-4 gap-2.5">
          <select value={provider} onChange={(e) => setProvider(e.target.value)} className="rounded bg-[#060d18] border border-slate-800 px-3 py-2">
            <option value="virustotal">VirusTotal</option>
            <option value="urlscan">URLScan.io</option>
            <option value="abuseipdb">AbuseIPDB</option>
            <option value="otx">AlienVault OTX</option>
            <option value="manual_telecom_record">Manual Telecom Record</option>
          </select>
          <select value={obsType} onChange={(e) => setObsType(e.target.value)} className="rounded bg-[#060d18] border border-slate-800 px-3 py-2">
            <option value="hash">SHA-256 Hash</option>
            <option value="ip">IP Address</option>
            <option value="domain">Domain</option>
            <option value="url">URL</option>
          </select>
          <input required value={val} onChange={(e) => setVal(e.target.value)} placeholder="Indicator value..." className="md:col-span-2 rounded bg-[#060d18] border border-slate-800 px-3 py-2 font-mono" />
        </div>
        <label className="flex items-center gap-2 text-slate-300">
          <input type="checkbox" checked={confirmed} onChange={(e) => setConfirmed(e.target.checked)} />
          <span>Confirm sending approved observable indicator only (no evidence file uploaded).</span>
        </label>
        {err && <div className="text-rose-400">{err}</div>}
        <button type="submit" disabled={!confirmed} className="inline-flex items-center gap-1.5 px-4 py-2 rounded bg-cyan-600 disabled:opacity-40 text-white font-medium"><Search className="h-3.5 w-3.5" /> Query Intelligence</button>
      </form>
      <div className="space-y-2">
        {history.map((h: any) => (
          <div key={h.intel_id} className="rounded-xl border border-slate-800 bg-[#0b1526] p-3 text-xs">
            <div className="flex justify-between font-mono"><span className="text-cyan-300">{h.provider} • {h.observable_value}</span><StatusBadge status={h.status} /></div>
            <pre className="mt-1 text-[11px] text-slate-400 font-mono whitespace-pre-wrap">{JSON.stringify(h.response_json, null, 2)}</pre>
          </div>
        ))}
      </div>
    </div>
  );
}

export function ExplainabilityPage() {
  const { data } = useQuery({ queryKey: ['explainability'], queryFn: api.explainabilityOverview });
  const records = data?.records || [];

  return (
    <div className="space-y-5">
      <div>
        <h1 className="text-xl font-bold">AI Explainability & Uncertainty Center</h1>
        <p className="text-xs text-slate-400">Model provenance, feature importance, prediction probabilities, uncertainty states, and forensic limitations across all evidence.</p>
      </div>
      <LimitationBanner text="Model confidence is NOT forensic certainty or legal admissibility. Extracted facts, rule indicators, AI predictions, and investigator observations are strictly separated." />
      {records.length === 0 ? (
        <EmptyState icon={Brain} title="No AI Analyses Recorded Yet" description="Run Accent, Audio Deepfake, APK, or Image analyses to inspect model explainability records here." />
      ) : (
        <div className="space-y-3">
          {records.map((r: any) => (
            <div key={r.analysis_id} className="rounded-xl border border-slate-800 bg-[#0b1526] p-4 text-xs space-y-2">
              <div className="flex flex-wrap justify-between items-center gap-2">
                <div><span className="font-mono text-cyan-300 mr-2">{r.evidence_id}</span><strong>{r.domain}</strong> — {r.model_used} (v{r.model_version})</div>
                <StatusBadge status={r.predicted_class} />
              </div>
              <div>Confidence: <span className="font-mono">{r.confidence ?? 'Unavailable (Model Untrained)'}</span></div>
              <div className="text-amber-300/90">Limitations: {r.limitations}</div>
              <pre className="bg-[#060d18] border border-slate-800 rounded p-2.5 font-mono text-[11px] max-h-40 overflow-y-auto">{JSON.stringify(r.features, null, 2)}</pre>
            </div>
          ))}
        </div>
      )}
    </div>
  );
}

export function ReportsPage() {
  const qc = useQueryClient();
  const [caseId, setCaseId] = useState('');
  const [reportType, setReportType] = useState('full_investigation');
  const [fmt, setFmt] = useState('pdf');
  const [conclusion, setConclusion] = useState('');
  const [gen, setGen] = useState(false);

  const { data: cases = [] } = useQuery({ queryKey: ['cases-rpt'], queryFn: () => api.listCases() });
  useEffect(() => {
    if (!caseId && cases.length > 0) setCaseId(cases[0].case_id);
  }, [cases, caseId]);

  const { data: reports = [] } = useQuery({ queryKey: ['reports', caseId], queryFn: () => api.listReports(caseId || undefined) });

  async function handleGenerate(e: React.FormEvent) {
    e.preventDefault();
    if (!caseId) return;
    setGen(true);
    try {
      await api.createReport({ case_id: caseId, report_type: reportType, format: fmt, investigator_conclusion: conclusion });
      setConclusion('');
      qc.invalidateQueries({ queryKey: ['reports'] });
    } finally {
      setGen(false);
    }
  }

  return (
    <div className="space-y-5">
      <div>
        <h1 className="text-xl font-bold">Forensic Report Studio</h1>
        <p className="text-xs text-slate-400">Generate 16-section ReportLab PDF, JSON, and CSV forensic documentation with hashes, chain of custody, and limitations.</p>
      </div>
      <form onSubmit={handleGenerate} className="rounded-xl border border-slate-800 bg-[#0b1526] p-4 space-y-3 text-xs">
        <div className="grid grid-cols-1 md:grid-cols-3 gap-3">
          <select value={caseId} onChange={(e) => setCaseId(e.target.value)} className="rounded bg-[#060d18] border border-slate-800 px-3 py-2">
            {cases.map((c: any) => <option key={c.case_id} value={c.case_id}>{c.case_id} — {c.title}</option>)}
          </select>
          <select value={reportType} onChange={(e) => setReportType(e.target.value)} className="rounded bg-[#060d18] border border-slate-800 px-3 py-2">
            <option value="full_investigation">Full Investigation Report (16-Section)</option>
            <option value="audio_forensic">Audio Forensic Report</option>
            <option value="apk_static">APK Static Analysis Report</option>
            <option value="image_forensic">Image Forensic Report</option>
            <option value="evidence_integrity">Evidence Integrity Report</option>
            <option value="evidence_correlation">Evidence Correlation Report</option>
            <option value="investigation_timeline">Investigation Timeline Report</option>
          </select>
          <select value={fmt} onChange={(e) => setFmt(e.target.value)} className="rounded bg-[#060d18] border border-slate-800 px-3 py-2">
            <option value="pdf">PDF (.pdf)</option>
            <option value="json">JSON (.json)</option>
            <option value="csv">CSV (.csv)</option>
          </select>
        </div>
        <textarea rows={2} value={conclusion} onChange={(e) => setConclusion(e.target.value)} placeholder="Investigator interpretation & conclusion (distinguished from automated observations)..." className="w-full rounded bg-[#060d18] border border-slate-800 px-3 py-2" />
        <button type="submit" disabled={!caseId || gen} className="px-4 py-2 rounded bg-cyan-600 text-white font-medium">{gen ? 'Generating...' : 'Generate Forensic Report'}</button>
      </form>
      <div className="space-y-2">
        {reports.map((r: any) => (
          <div key={r.report_id} className="rounded-xl border border-slate-800 bg-[#0b1526] px-4 py-3 flex justify-between items-center text-xs">
            <div><span className="font-mono text-cyan-300 mr-2">{r.report_id}</span><strong>{r.title}</strong> ({r.format.toUpperCase()})</div>
            <a href={withToken(`/api/reports/${r.report_id}/download`)} className="inline-flex items-center gap-1 px-3 py-1.5 rounded bg-emerald-600/20 border border-emerald-500/40 text-emerald-300"><Download className="h-3.5 w-3.5" /> Download</a>
          </div>
        ))}
        {reports.length === 0 && <EmptyState icon={FileText} title="No Reports Generated" description="Generate a PDF, JSON, or CSV forensic report for any case." />}
      </div>
    </div>
  );
}

export function AuditLogsPage() {
  const { data: logs = [] } = useQuery({ queryKey: ['audit-logs'], queryFn: () => api.listAuditLogs(150) });
  return (
    <div className="space-y-4">
      <div><h1 className="text-xl font-bold">Audit Logs</h1><p className="text-xs text-slate-400">Immutable record of authentication, case mutations, vault access, verification, and exports.</p></div>
      <div className="space-y-1.5">
        {logs.map((a: any) => (
          <div key={a.audit_id} className="rounded-lg border border-slate-800 bg-[#0b1526] px-3.5 py-2.5 text-xs flex justify-between items-center">
            <div><span className="font-mono text-cyan-300 mr-2">{a.action}</span><span>{a.resource_type}:{a.resource_id}</span><span className="text-slate-500 ml-2">by {a.actor}</span></div>
            <div className="flex items-center gap-2"><StatusBadge status={a.status} /><span className="font-mono text-[11px] text-slate-500">{new Date(a.timestamp).toLocaleString()}</span></div>
          </div>
        ))}
        {logs.length === 0 && <EmptyState icon={Activity} title="No Audit Entries" description="System operations will be logged here." />}
      </div>
    </div>
  );
}

export function SettingsPage() {
  const { data: toolsData } = useQuery({ queryKey: ['tool-health'], queryFn: api.toolHealth });
  const { data: modelsData } = useQuery({ queryKey: ['model-reg'], queryFn: api.listModels });

  return (
    <div className="space-y-5">
      <div><h1 className="text-xl font-bold">Settings, Tool Health & Model Registry</h1><p className="text-xs text-slate-400">Local deployment diagnostics, installed forensic libraries, and trained model availability.</p></div>
      <div className="grid grid-cols-1 md:grid-cols-3 gap-3">
        {(toolsData?.tools || []).map((t: any) => (
          <div key={t.name} className="rounded-xl border border-slate-800 bg-[#0b1526] p-3 text-xs flex justify-between items-center">
            <div><div className="font-semibold flex items-center gap-1.5"><Cpu className="h-3.5 w-3.5 text-cyan-400" />{t.name}</div><div className="font-mono text-[10px] text-slate-400 mt-0.5">{t.version || 'Not installed'}</div></div>
            <StatusBadge status={t.status} />
          </div>
        ))}
      </div>
      <div className="space-y-2">
        <h3 className="text-sm font-semibold flex items-center gap-1.5"><Settings className="h-4 w-4 text-cyan-400" /> Registered ML Models</h3>
        {(modelsData?.models || []).map((m: any) => (
          <div key={m.model_id} className="rounded-xl border border-slate-800 bg-[#0b1526] p-4 text-xs space-y-1">
            <div className="flex justify-between"><strong>{m.model_name}</strong><StatusBadge status={m.status} /></div>
            <div className="text-slate-400">Dataset: {m.dataset} • Path: <span className="font-mono">{m.model_file_path}</span></div>
            <div className="text-amber-300/90">{m.limitations}</div>
          </div>
        ))}
      </div>
    </div>
  );
}
