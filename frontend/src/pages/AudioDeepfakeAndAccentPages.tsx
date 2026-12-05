import React, { useEffect, useState } from 'react';
import { useQuery } from '@tanstack/react-query';
import { Languages, Mic, Play, RefreshCw } from 'lucide-react';
import { api } from '../services/api';
import { EmptyState, LimitationBanner, StatusBadge } from '../components/ForensicUI';

export function AudioDeepfakePage() {
  const [selectedId, setSelectedId] = useState('');
  const [running, setRunning] = useState(false);

  const { data: audioItems = [] } = useQuery({ queryKey: ['audio-ev-df'], queryFn: () => api.listEvidence({ file_type: 'audio' }) });
  useEffect(() => {
    if (!selectedId && audioItems.length > 0) setSelectedId(audioItems[0].evidence_id);
  }, [audioItems, selectedId]);

  const { data: resData, refetch } = useQuery({
    queryKey: ['synth-page', selectedId],
    queryFn: () => (selectedId ? api.getSyntheticSpeech(selectedId) : Promise.resolve(null)),
    enabled: Boolean(selectedId),
  });

  async function handleRun() {
    if (!selectedId) return;
    setRunning(true);
    try {
      await api.analyzeSyntheticSpeech(selectedId);
      await refetch();
    } finally {
      setRunning(false);
    }
  }

  const an = resData?.analysis;

  return (
    <div className="space-y-5">
      <div className="flex flex-wrap justify-between items-center gap-3">
        <div>
          <h1 className="text-xl font-bold">Audio Deepfake & Synthetic Speech Detection</h1>
          <p className="text-xs text-slate-400">MFCC/LFCC/Spectrogram synthetic speech evaluation with calibration uncertainty and inconclusive gating.</p>
        </div>
        <div className="flex gap-2">
          <select value={selectedId} onChange={(e) => setSelectedId(e.target.value)} className="rounded-lg bg-[#0b1526] border border-slate-800 px-3 py-2 text-xs">
            {audioItems.map((e: any) => <option key={e.evidence_id} value={e.evidence_id}>{e.evidence_id} — {e.original_filename}</option>)}
          </select>
          <button onClick={handleRun} disabled={!selectedId || running} className="inline-flex items-center gap-1.5 px-3.5 py-2 rounded-lg bg-cyan-600 text-white text-xs font-medium">
            {running ? <RefreshCw className="h-3.5 w-3.5 animate-spin" /> : <Play className="h-3.5 w-3.5" />} Analyze Speech Authenticity
          </button>
        </div>
      </div>

      <LimitationBanner text="Synthetic speech models are probabilistic aids evaluated via Accuracy, Macro F1, ROC-AUC, and EER. They cannot universally detect all voice clones or substitute for forensic verification." />

      {!an ? (
        <EmptyState icon={Mic} title="No Deepfake Speech Assessment Yet" description="Select an uploaded audio file and run synthetic speech detection." />
      ) : (
        <div className="rounded-xl border border-slate-800 bg-[#0b1526] p-5 space-y-4 text-xs">
          <div className="flex items-center justify-between">
            <div>
              <div className="text-slate-400">Classification Result</div>
              <div className="text-lg font-bold text-white mt-0.5">{an.prediction}</div>
            </div>
            <StatusBadge status={an.model_status} />
          </div>
          <div>Confidence: <span className="font-mono">{an.confidence ?? 'Unavailable'}</span></div>
          <div className="space-y-2">
            {(an.model_comparisons || []).map((mc: any, i: number) => (
              <div key={i} className="rounded-lg bg-[#060d18] border border-slate-800 p-3">
                <div className="flex justify-between"><strong>{mc.model_name}</strong><StatusBadge status={mc.status} /></div>
                <div className="text-slate-300 mt-1">{mc.prediction}</div>
              </div>
            ))}
          </div>
          <pre className="bg-[#060d18] border border-slate-800 rounded p-3 font-mono">{JSON.stringify(an.explainability, null, 2)}</pre>
        </div>
      )}
    </div>
  );
}

export function AccentClassificationPage() {
  const [selectedId, setSelectedId] = useState('');
  const [running, setRunning] = useState(false);

  const { data: audioItems = [] } = useQuery({ queryKey: ['audio-ev-acc'], queryFn: () => api.listEvidence({ file_type: 'audio' }) });
  useEffect(() => {
    if (!selectedId && audioItems.length > 0) setSelectedId(audioItems[0].evidence_id);
  }, [audioItems, selectedId]);

  const { data: resData, refetch } = useQuery({
    queryKey: ['accent-page', selectedId],
    queryFn: () => (selectedId ? api.getAccent(selectedId) : Promise.resolve(null)),
    enabled: Boolean(selectedId),
  });

  async function handleRun() {
    if (!selectedId) return;
    setRunning(true);
    try {
      await api.analyzeAccent(selectedId);
      await refetch();
    } finally {
      setRunning(false);
    }
  }

  const an = resData?.analysis;

  return (
    <div className="space-y-5">
      <div className="flex flex-wrap justify-between items-center gap-3">
        <div>
          <h1 className="text-xl font-bold">Accent Classification</h1>
          <p className="text-xs text-slate-400">Acoustic/linguistic accent profiling with uncertainty reporting and strict non-identification guardrails.</p>
        </div>
        <div className="flex gap-2">
          <select value={selectedId} onChange={(e) => setSelectedId(e.target.value)} className="rounded-lg bg-[#0b1526] border border-slate-800 px-3 py-2 text-xs">
            {audioItems.map((e: any) => <option key={e.evidence_id} value={e.evidence_id}>{e.evidence_id} — {e.original_filename}</option>)}
          </select>
          <button onClick={handleRun} disabled={!selectedId || running} className="inline-flex items-center gap-1.5 px-3.5 py-2 rounded-lg bg-cyan-600 text-white text-xs font-medium">
            {running ? <RefreshCw className="h-3.5 w-3.5 animate-spin" /> : <Play className="h-3.5 w-3.5" />} Classify Accent
          </button>
        </div>
      </div>

      <LimitationBanner text="IMPORTANT: Accent classification must NEVER be presented as speaker identification and NEVER proves speaker identity, city, nationality, or GPS location." />

      {!an ? (
        <EmptyState icon={Languages} title="No Accent Analysis Yet" description="Select an uploaded audio file and run acoustic accent profiling." />
      ) : (
        <div className="rounded-xl border border-slate-800 bg-[#0b1526] p-5 space-y-4 text-xs">
          <div className="flex items-center justify-between">
            <div>
              <div className="text-slate-400">Predicted Accent Category</div>
              <div className="text-lg font-bold text-white mt-0.5">{an.predicted_accent}</div>
            </div>
            <StatusBadge status={an.model_status} />
          </div>
          <div>Model: {an.model_name} (v{an.model_version}) • Confidence: <span className="font-mono">{an.confidence ?? 'Unavailable'}</span></div>
          <pre className="bg-[#060d18] border border-slate-800 rounded p-3 font-mono">{JSON.stringify(an.important_features, null, 2)}</pre>
        </div>
      )}
    </div>
  );
}
