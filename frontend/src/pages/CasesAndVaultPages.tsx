import React, { useEffect, useState } from 'react';
import { useQuery, useQueryClient } from '@tanstack/react-query';
import { useNavigate, useSearchParams } from 'react-router-dom';
import { Archive, CheckCircle2, FolderKanban, MessageSquarePlus, Play, Plus, Shield, ShieldCheck, Upload } from 'lucide-react';
import { api } from '../services/api';
import { EmptyState, LimitationBanner, StatusBadge, formatBytes } from '../components/ForensicUI';

const CASE_CATEGORIES = [
  'financial_cybercrime',
  'phishing',
  'identity_fraud',
  'social_engineering',
  'mobile_malware',
  'digital_impersonation',
  'deepfake_fraud',
  'other_cybercrime',
];

export function CasesPage() {
  const [sp, setSp] = useSearchParams();
  const navigate = useNavigate();
  const qc = useQueryClient();

  const [selectedId, setSelectedId] = useState<string | null>(sp.get('case'));
  const [showNew, setShowNew] = useState(sp.get('new') === '1');
  const [statusFilter, setStatusFilter] = useState('all');
  const [search, setSearch] = useState('');

  const [title, setTitle] = useState('');
  const [description, setDescription] = useState('');
  const [category, setCategory] = useState('phishing');
  const [priority, setPriority] = useState('high');
  const [noteText, setNoteText] = useState('');

  useEffect(() => {
    const c = sp.get('case');
    if (c) setSelectedId(c);
    if (sp.get('new') === '1') setShowNew(true);
  }, [sp]);

  const { data: cases = [] } = useQuery({
    queryKey: ['cases', statusFilter, search],
    queryFn: () => api.listCases({ status: statusFilter, search }),
  });

  const { data: detail, refetch: refetchDetail } = useQuery({
    queryKey: ['case', selectedId],
    queryFn: () => (selectedId ? api.getCase(selectedId) : Promise.resolve(null)),
    enabled: Boolean(selectedId),
  });

  async function handleCreate(e: React.FormEvent) {
    e.preventDefault();
    const created = await api.createCase({ title, description, category, priority });
    setTitle('');
    setDescription('');
    setShowNew(false);
    setSelectedId(created.case_id);
    setSp({ case: created.case_id });
    qc.invalidateQueries();
  }

  async function handleAddNote(e: React.FormEvent) {
    e.preventDefault();
    if (!selectedId || !noteText.trim()) return;
    await api.addNote(selectedId, { content: noteText, category: 'observation' });
    setNoteText('');
    refetchDetail();
  }

  return (
    <div className="space-y-5">
      <div className="flex flex-wrap items-center justify-between gap-3">
        <div>
          <h1 className="text-xl font-bold">Case Management</h1>
          <p className="text-xs text-slate-400">Create investigations, categorize cybercrime cases, associate multimodal evidence, and track notes.</p>
        </div>
        <button onClick={() => setShowNew(!showNew)} className="inline-flex items-center gap-1.5 px-3.5 py-2 rounded-lg bg-cyan-600 hover:bg-cyan-500 text-white text-xs font-medium">
          <Plus className="h-4 w-4" /> New Investigation Case
        </button>
      </div>

      {showNew && (
        <form onSubmit={handleCreate} className="rounded-xl border border-cyan-500/40 bg-[#0b1526] p-4 space-y-3 text-xs">
          <h3 className="text-sm font-semibold text-cyan-300">Create Investigation Case</h3>
          <div className="grid grid-cols-1 md:grid-cols-3 gap-3">
            <input required value={title} onChange={(e) => setTitle(e.target.value)} placeholder="Case Title" className="md:col-span-1 rounded-lg bg-[#060d18] border border-slate-800 px-3 py-2" />
            <select value={category} onChange={(e) => setCategory(e.target.value)} className="rounded-lg bg-[#060d18] border border-slate-800 px-3 py-2">
              {CASE_CATEGORIES.map((c) => <option key={c} value={c}>{c.replace('_', ' ')}</option>)}
            </select>
            <select value={priority} onChange={(e) => setPriority(e.target.value)} className="rounded-lg bg-[#060d18] border border-slate-800 px-3 py-2">
              <option value="low">Low Priority</option>
              <option value="medium">Medium Priority</option>
              <option value="high">High Priority</option>
              <option value="critical">Critical Priority</option>
            </select>
          </div>
          <textarea rows={2} value={description} onChange={(e) => setDescription(e.target.value)} placeholder="Investigation description and scope..." className="w-full rounded-lg bg-[#060d18] border border-slate-800 px-3 py-2" />
          <div className="flex justify-end gap-2">
            <button type="button" onClick={() => setShowNew(false)} className="px-3 py-1.5 rounded border border-slate-700">Cancel</button>
            <button type="submit" className="px-4 py-1.5 rounded bg-cyan-600 text-white font-medium">Create Case</button>
          </div>
        </form>
      )}

      <div className="flex gap-2.5">
        <input value={search} onChange={(e) => setSearch(e.target.value)} placeholder="Search Case ID or title..." className="rounded-lg bg-[#0b1526] border border-slate-800 px-3 py-1.5 text-xs w-64" />
        <select value={statusFilter} onChange={(e) => setStatusFilter(e.target.value)} className="rounded-lg bg-[#0b1526] border border-slate-800 px-3 py-1.5 text-xs">
          <option value="all">All Statuses</option>
          <option value="open">Open</option>
          <option value="active">Active</option>
          <option value="archived">Archived</option>
        </select>
      </div>

      <div className="grid grid-cols-1 lg:grid-cols-12 gap-5">
        <div className="lg:col-span-5 space-y-2.5">
          {cases.length === 0 ? (
            <EmptyState icon={FolderKanban} title="No Cases Found" description="Create an investigation case to start collecting evidence." />
          ) : (
            cases.map((c: any) => (
              <div key={c.case_id} onClick={() => setSelectedId(c.case_id)} className={`cursor-pointer rounded-xl border p-3.5 transition ${selectedId === c.case_id ? 'border-cyan-500/60 bg-[#0e1b30]' : 'border-slate-800 bg-[#0b1526] hover:border-slate-700'}`}>
                <div className="flex justify-between items-center">
                  <span className="font-mono text-xs text-cyan-300 font-semibold">{c.case_id}</span>
                  <div className="flex gap-1.5"><StatusBadge status={c.priority} /><StatusBadge status={c.status} /></div>
                </div>
                <div className="text-sm font-medium mt-1">{c.title}</div>
                <div className="text-[11px] text-slate-400 mt-1 flex justify-between">
                  <span>{c.category.replace('_', ' ')}</span>
                  <span>{c.evidence_count} evidence • {c.report_count} reports</span>
                </div>
              </div>
            ))
          )}
        </div>

        <div className="lg:col-span-7">
          {!detail ? (
            <EmptyState icon={FolderKanban} title="Select a Case" description="Choose a case from the list to manage evidence, notes, and reports." />
          ) : (
            <div className="rounded-xl border border-slate-800 bg-[#0b1526] p-5 space-y-4">
              <div className="flex justify-between items-start gap-3">
                <div>
                  <div className="flex items-center gap-2"><span className="font-mono text-xs text-cyan-400">{detail.case_id}</span><StatusBadge status={detail.status} /><StatusBadge status={detail.priority} /></div>
                  <h2 className="text-lg font-bold mt-1">{detail.title}</h2>
                  <p className="text-xs text-slate-400 mt-1">{detail.description || 'No description.'}</p>
                </div>
                <button onClick={async () => { await api.updateCase(detail.case_id, { status: 'archived' }); qc.invalidateQueries(); refetchDetail(); }} className="inline-flex items-center gap-1 px-2.5 py-1.5 rounded-lg border border-slate-700 text-xs hover:bg-slate-800">
                  <Archive className="h-3.5 w-3.5" /> Archive
                </button>
              </div>

              <div>
                <div className="flex justify-between items-center mb-2">
                  <span className="text-xs font-semibold uppercase text-slate-400">Associated Evidence ({detail.evidence.length})</span>
                  <button onClick={() => navigate(`/evidence?upload=1&case=${detail.case_id}`)} className="text-xs text-cyan-400 hover:underline">+ Upload Evidence</button>
                </div>
                <div className="space-y-1.5">
                  {detail.evidence.map((e: any) => (
                    <div key={e.evidence_id} onClick={() => navigate(`/evidence?id=${e.evidence_id}`)} className="cursor-pointer rounded-lg border border-slate-800 bg-[#060d18] px-3 py-2 text-xs flex justify-between items-center hover:border-cyan-500/40">
                      <span><strong className="font-mono text-cyan-300 mr-2">{e.evidence_id}</strong>{e.original_filename} ({e.file_type})</span>
                      <div className="flex gap-1.5"><StatusBadge status={e.integrity_status} /><StatusBadge status={e.status} /></div>
                    </div>
                  ))}
                </div>
              </div>

              <div>
                <h4 className="text-xs font-semibold uppercase text-slate-400 mb-2">Investigator Notes</h4>
                <form onSubmit={handleAddNote} className="flex gap-2 mb-2">
                  <input value={noteText} onChange={(e) => setNoteText(e.target.value)} placeholder="Add investigation observation..." className="flex-1 rounded-lg bg-[#060d18] border border-slate-800 px-3 py-1.5 text-xs" />
                  <button type="submit" className="inline-flex items-center gap-1 px-3 py-1.5 rounded-lg bg-slate-800 hover:bg-slate-700 text-xs"><MessageSquarePlus className="h-3.5 w-3.5" /> Add</button>
                </form>
                <div className="space-y-1.5 max-h-40 overflow-y-auto">
                  {detail.notes.map((n: any) => (
                    <div key={n.note_id} className="rounded bg-[#060d18] border border-slate-800 px-3 py-2 text-xs">
                      <div className="text-[10px] text-slate-500">{n.author} • {new Date(n.created_at).toLocaleString()}</div>
                      <div className="text-slate-300 mt-0.5">{n.content}</div>
                    </div>
                  ))}
                </div>
              </div>
            </div>
          )}
        </div>
      </div>
    </div>
  );
}

export function EvidenceVaultPage() {
  const [sp] = useSearchParams();
  const navigate = useNavigate();
  const qc = useQueryClient();

  const [selectedId, setSelectedId] = useState<string | null>(sp.get('id'));
  const [showUpload, setShowUpload] = useState(sp.get('upload') === '1');
  const [caseId, setCaseId] = useState(sp.get('case') || '');
  const [file, setFile] = useState<File | null>(null);
  const [source, setSource] = useState('');
  const [uploading, setUploading] = useState(false);
  const [err, setErr] = useState('');
  const [verifyRes, setVerifyRes] = useState<any | null>(null);
  const [running, setRunning] = useState(false);

  const { data: cases = [] } = useQuery({ queryKey: ['cases-v'], queryFn: () => api.listCases() });
  useEffect(() => {
    if (!caseId && cases.length > 0) setCaseId(cases[0].case_id);
  }, [cases, caseId]);

  const { data: evList = [] } = useQuery({ queryKey: ['evidence-all'], queryFn: () => api.listEvidence() });
  const { data: detail, refetch } = useQuery({
    queryKey: ['evidence-detail', selectedId],
    queryFn: () => (selectedId ? api.getEvidence(selectedId) : Promise.resolve(null)),
    enabled: Boolean(selectedId),
  });

  async function handleUpload(e: React.FormEvent) {
    e.preventDefault();
    if (!caseId || !file) return;
    setUploading(true);
    setErr('');
    try {
      const ev = await api.uploadEvidence(caseId, file, source);
      setFile(null);
      setSource('');
      setShowUpload(false);
      setSelectedId(ev.evidence_id);
      qc.invalidateQueries();
    } catch (ex: any) {
      setErr(ex?.response?.data?.detail || ex.message);
    } finally {
      setUploading(false);
    }
  }

  async function handleAnalyze(ev: any) {
    setRunning(true);
    try {
      if (ev.file_type === 'audio') {
        await api.analyzeAudio(ev.evidence_id);
        navigate(`/audio-lab?id=${ev.evidence_id}`);
      } else if (ev.file_type === 'apk') {
        await api.analyzeApk(ev.evidence_id);
        navigate(`/apk-analyzer?id=${ev.evidence_id}`);
      } else if (ev.file_type === 'image') {
        await api.analyzeImage(ev.evidence_id);
        navigate(`/image-lab?id=${ev.evidence_id}`);
      }
      qc.invalidateQueries();
    } finally {
      setRunning(false);
    }
  }

  return (
    <div className="space-y-5">
      <div className="flex flex-wrap justify-between items-center gap-3">
        <div>
          <h1 className="text-xl font-bold">Digital Evidence Vault</h1>
          <p className="text-xs text-slate-400">Immutable evidence storage, file signature validation, SHA-256 verification, and chain-of-custody logs.</p>
        </div>
        <button onClick={() => setShowUpload(!showUpload)} className="inline-flex items-center gap-1.5 px-3.5 py-2 rounded-lg bg-cyan-600 hover:bg-cyan-500 text-white text-xs font-medium">
          <Upload className="h-4 w-4" /> Upload Evidence
        </button>
      </div>

      <LimitationBanner text="Forensic Note: Calculating a SHA-256 hash establishes file integrity relative to vault ingestion; it does NOT verify the original source or truthfulness of the evidence." />

      {showUpload && (
        <form onSubmit={handleUpload} className="rounded-xl border border-cyan-500/40 bg-[#0b1526] p-4 space-y-3 text-xs">
          <div className="flex justify-between">
            <h3 className="text-sm font-semibold text-cyan-300">Register & Seal New Evidence</h3>
            <span className="text-slate-400">Supported: WAV, MP3, M4A, AAC, OGG, OPUS, PNG, JPG/JPEG, WEBP, APK, EXE</span>
          </div>
          <div className="grid grid-cols-1 md:grid-cols-3 gap-3">
            <select value={caseId} onChange={(e) => setCaseId(e.target.value)} className="rounded-lg bg-[#060d18] border border-slate-800 px-3 py-2">
              {cases.map((c: any) => <option key={c.case_id} value={c.case_id}>{c.case_id} — {c.title}</option>)}
            </select>
            <input type="file" required onChange={(e) => setFile(e.target.files?.[0] || null)} className="rounded-lg bg-[#060d18] border border-slate-800 px-3 py-1.5 file:mr-2 file:rounded file:border-0 file:bg-cyan-600 file:px-2 file:py-1 file:text-white" />
            <input value={source} onChange={(e) => setSource(e.target.value)} placeholder="Evidence source (as supplied by investigator)" className="rounded-lg bg-[#060d18] border border-slate-800 px-3 py-2" />
          </div>
          {err && <div className="text-rose-400">{err}</div>}
          <div className="flex justify-end gap-2">
            <button type="button" onClick={() => setShowUpload(false)} className="px-3 py-1.5 rounded border border-slate-700">Cancel</button>
            <button type="submit" disabled={uploading || !file || !caseId} className="px-4 py-1.5 rounded bg-cyan-600 text-white font-medium">
              {uploading ? 'Hashing & Sealing...' : 'Ingest & Seal Original'}
            </button>
          </div>
        </form>
      )}

      <div className="grid grid-cols-1 lg:grid-cols-12 gap-5">
        <div className="lg:col-span-5 space-y-2">
          {evList.length === 0 ? (
            <EmptyState icon={Shield} title="Vault Empty" description="Upload audio, APK, or image files into a case to compute SHA-256 hashes and establish custody." />
          ) : (
            evList.map((e: any) => (
              <div key={e.evidence_id} onClick={() => { setSelectedId(e.evidence_id); setVerifyRes(null); }} className={`cursor-pointer rounded-xl border p-3.5 transition ${selectedId === e.evidence_id ? 'border-cyan-500/60 bg-[#0e1b30]' : 'border-slate-800 bg-[#0b1526]'}`}>
                <div className="flex justify-between items-center">
                  <span className="font-mono text-xs text-cyan-300 font-semibold">{e.evidence_id}</span>
                  <div className="flex gap-1.5"><StatusBadge status={e.integrity_status} /><StatusBadge status={e.status} /></div>
                </div>
                <div className="text-sm font-medium mt-1 truncate">{e.original_filename}</div>
                <div className="text-[11px] text-slate-400 mt-1">{e.case_id} • {e.file_type} • {formatBytes(e.file_size)}</div>
              </div>
            ))
          )}
        </div>

        <div className="lg:col-span-7">
          {!detail ? (
            <EmptyState icon={ShieldCheck} title="Select Evidence Item" description="Inspect cryptographic SHA-256/512 hashes, verify integrity, launch forensic labs, and review chain of custody." />
          ) : (
            <div className="rounded-xl border border-slate-800 bg-[#0b1526] p-5 space-y-4">
              <div className="flex flex-wrap justify-between items-start gap-3">
                <div>
                  <div className="flex items-center gap-2"><span className="font-mono text-xs text-cyan-400">{detail.evidence_id}</span><StatusBadge status={detail.integrity_status} /><StatusBadge status={detail.status} /></div>
                  <h2 className="text-lg font-bold mt-1">{detail.original_filename}</h2>
                  <p className="text-xs text-slate-400">Signature: {detail.detected_signature} ({detail.signature_valid ? 'Matches extension' : 'Extension mismatch'})</p>
                </div>
                <div className="flex gap-2">
                  <button onClick={async () => { setVerifyRes(await api.verifyEvidence(detail.evidence_id)); refetch(); qc.invalidateQueries(); }} className="inline-flex items-center gap-1.5 px-3 py-1.5 rounded-lg border border-emerald-500/40 bg-emerald-500/10 text-emerald-300 text-xs font-medium">
                    <ShieldCheck className="h-3.5 w-3.5" /> Verify Hash Integrity
                  </button>
                  {['audio', 'apk', 'image'].includes(detail.file_type) && (
                    <button onClick={() => handleAnalyze(detail)} disabled={running} className="inline-flex items-center gap-1.5 px-3 py-1.5 rounded-lg bg-cyan-600 text-white text-xs font-medium">
                      <Play className="h-3.5 w-3.5" /> {running ? 'Running...' : `Open in ${detail.file_type.toUpperCase()} Lab`}
                    </button>
                  )}
                </div>
              </div>

              {verifyRes && (
                <div className={`rounded-lg border p-3 text-xs ${verifyRes.status === 'VERIFIED' ? 'border-emerald-500/40 bg-emerald-950/30 text-emerald-200' : 'border-rose-500/40 bg-rose-950/30 text-rose-200'}`}>
                  <div className="font-semibold flex items-center gap-1.5"><CheckCircle2 className="h-4 w-4" /> Verification Result: {verifyRes.status}</div>
                  <div className="mt-1">{verifyRes.detail}</div>
                </div>
              )}

              <div className="rounded-lg bg-[#060d18] border border-slate-800 p-3 text-[11px] font-mono space-y-1 break-all">
                <div><span className="text-slate-500">SHA-256: </span>{detail.sha256}</div>
                <div><span className="text-slate-500">SHA-512: </span>{detail.sha512}</div>
                <div><span className="text-slate-500">Original Vault Path: </span>{detail.storage_path}</div>
              </div>

              <div>
                <h4 className="text-xs font-semibold uppercase text-slate-400 mb-2">Chain of Custody ({detail.chain_of_custody.length})</h4>
                <div className="space-y-1.5 max-h-56 overflow-y-auto">
                  {detail.chain_of_custody.map((c: any) => (
                    <div key={c.event_id} className="rounded-lg bg-[#060d18] border border-slate-800 px-3 py-2 text-xs">
                      <div className="flex justify-between"><strong className="text-slate-200">{c.action}</strong><StatusBadge status={c.verification_status} /></div>
                      <div className="text-slate-400 text-[11px] mt-0.5">{c.description}</div>
                      <div className="font-mono text-[10px] text-slate-500 mt-1">{c.actor} • {new Date(c.timestamp).toLocaleString()}</div>
                    </div>
                  ))}
                </div>
              </div>
            </div>
          )}
        </div>
      </div>
    </div>
  );
}
