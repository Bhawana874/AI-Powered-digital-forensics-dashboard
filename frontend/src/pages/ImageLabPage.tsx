import React, { useEffect, useState } from 'react';
import { useQuery, useQueryClient } from '@tanstack/react-query';
import { useSearchParams } from 'react-router-dom';
import { Download, Image as ImageIcon, Play, RefreshCw } from 'lucide-react';
import { Bar, BarChart, ResponsiveContainer, Tooltip, XAxis, YAxis } from 'recharts';
import { api, withToken } from '../services/api';
import { EmptyState, LimitationBanner, LocationMap, StatusBadge, formatBytes } from '../components/ForensicUI';

const TABS = [
  'Overview',
  'Metadata',
  'EXIF/GPS',
  'ELA',
  'Image Analysis',
  'Deepfake Detection',
  'Explainability',
  'Findings',
  'Report',
] as const;

export function ImageLabPage() {
  const [sp] = useSearchParams();
  const qc = useQueryClient();
  const [selectedId, setSelectedId] = useState(sp.get('id') || '');
  const [tab, setTab] = useState<(typeof TABS)[number]>('Overview');
  const [running, setRunning] = useState(false);

  const { data: imgItems = [] } = useQuery({
    queryKey: ['image-evidence'],
    queryFn: () => api.listEvidence({ file_type: 'image' }),
  });

  useEffect(() => {
    const qid = sp.get('id');
    if (qid) setSelectedId(qid);
    else if (!selectedId && imgItems.length > 0) setSelectedId(imgItems[0].evidence_id);
  }, [sp, imgItems, selectedId]);

  const ev = imgItems.find((e: any) => e.evidence_id === selectedId);
  const { data: imgData, refetch } = useQuery({
    queryKey: ['image-res', selectedId],
    queryFn: () => (selectedId ? api.getImage(selectedId) : Promise.resolve(null)),
    enabled: Boolean(selectedId),
  });

  async function handleRun() {
    if (!selectedId) return;
    setRunning(true);
    try {
      await api.analyzeImage(selectedId);
      await refetch();
      qc.invalidateQueries();
    } finally {
      setRunning(false);
    }
  }

  const an = imgData?.analysis;
  const gps = an?.metadata?.gps;

  return (
    <div className="space-y-5">
      <div className="flex flex-wrap justify-between items-center gap-3">
        <div>
          <h1 className="text-xl font-bold">Image Authenticity Lab</h1>
          <p className="text-xs text-slate-400">EXIF/GPS extraction, side-by-side Error Level Analysis, noise & frequency spectrum inspection, and deepfake detection.</p>
        </div>
        <div className="flex items-center gap-2">
          <select value={selectedId} onChange={(e) => setSelectedId(e.target.value)} className="rounded-lg bg-[#0b1526] border border-slate-800 px-3 py-2 text-xs min-w-[240px]">
            {imgItems.length === 0 && <option value="">No image evidence uploaded</option>}
            {imgItems.map((e: any) => <option key={e.evidence_id} value={e.evidence_id}>{e.evidence_id} — {e.original_filename}</option>)}
          </select>
          <button onClick={handleRun} disabled={!selectedId || running} className="inline-flex items-center gap-1.5 px-3.5 py-2 rounded-lg bg-cyan-600 hover:bg-cyan-500 disabled:opacity-50 text-white text-xs font-medium">
            {running ? <RefreshCw className="h-3.5 w-3.5 animate-spin" /> : <Play className="h-3.5 w-3.5" />} Analyze Image
          </button>
        </div>
      </div>

      {!ev ? (
        <EmptyState icon={ImageIcon} title="No Image Evidence Available" description="Upload a JPG, JPEG, PNG, or WEBP file in the Digital Evidence Vault first." />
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
            <EmptyState icon={ImageIcon} title="Image Analysis Pending" description={`Click 'Analyze Image' to process ${ev.original_filename} (${formatBytes(ev.file_size)}).`} />
          ) : (
            <div className="space-y-4">
              {tab === 'Overview' && (
                <div className="grid grid-cols-2 md:grid-cols-4 gap-3 text-xs">
                  <div className="rounded-xl border border-slate-800 bg-[#0b1526] p-3"><div className="text-slate-400">Dimensions</div><div className="font-mono font-bold text-base mt-1">{an.width} × {an.height}</div></div>
                  <div className="rounded-xl border border-slate-800 bg-[#0b1526] p-3"><div className="text-slate-400">Format / Mode</div><div className="font-mono font-bold text-base mt-1">{an.image_format} / {an.color_mode}</div></div>
                  <div className="rounded-xl border border-slate-800 bg-[#0b1526] p-3"><div className="text-slate-400">ELA StdDev</div><div className="font-mono font-bold text-base mt-1">{an.forensic_metrics.ela_std}</div></div>
                  <div className="rounded-xl border border-slate-800 bg-[#0b1526] p-3"><div className="text-slate-400">Prediction</div><div className="font-bold text-sm mt-1">{an.prediction}</div></div>
                </div>
              )}

              {tab === 'Metadata' && (
                <div className="rounded-xl border border-slate-800 bg-[#0b1526] p-4 text-xs space-y-2">
                  <div>Camera: {an.metadata.camera_make || 'Unavailable'} {an.metadata.camera_model || ''} | Software: {an.metadata.software || 'Unavailable'}</div>
                  <div className="text-amber-300">{(an.metadata.unavailable_fields || []).join(' • ')}</div>
                  <pre className="bg-[#060d18] p-3 rounded border border-slate-800 font-mono max-h-64 overflow-y-auto">{JSON.stringify(an.metadata.exif, null, 2)}</pre>
                </div>
              )}

              {tab === 'EXIF/GPS' && (
                <div className="rounded-xl border border-slate-800 bg-[#0b1526] p-4 space-y-3 text-xs">
                  {gps ? (
                    <div className="font-mono text-emerald-300">EXIF GPS Extracted: Lat {gps.latitude}, Lon {gps.longitude} ({gps.coordinate_reference})</div>
                  ) : (
                    <LimitationBanner text="No embedded GPS metadata was found in this image. Do not infer capture location visually." />
                  )}
                  <LocationMap
                    markers={gps ? [{ latitude: gps.latitude, longitude: gps.longitude, label: ev.original_filename, source: gps.metadata_source, timestamp: an.metadata.datetime_original }] : []}
                    emptyMessage="No embedded GPS metadata found in EXIF."
                  />
                </div>
              )}

              {tab === 'ELA' && (
                <div className="space-y-3">
                  <LimitationBanner text={an.forensic_metrics.ela_disclaimer} />
                  <div className="grid grid-cols-1 lg:grid-cols-2 gap-4">
                    <div className="rounded-xl border border-slate-800 bg-[#0b1526] p-3"><div className="text-xs font-semibold mb-2">Original Preserved Image</div><img src={withToken(`/api/evidence/${ev.evidence_id}/media`)} alt="Original" className="w-full max-h-80 object-contain rounded bg-[#060d18]" /></div>
                    <div className="rounded-xl border border-slate-800 bg-[#0b1526] p-3"><div className="text-xs font-semibold mb-2">Error Level Analysis (ELA) Heatmap</div><img src={withToken(`/api/evidence/${ev.evidence_id}/artifact/ela`)} alt="ELA" className="w-full max-h-80 object-contain rounded bg-[#060d18]" /></div>
                  </div>
                </div>
              )}

              {tab === 'Image Analysis' && (
                <div className="space-y-4">
                  <div className="grid grid-cols-1 lg:grid-cols-2 gap-4">
                    <div className="rounded-xl border border-slate-800 bg-[#0b1526] p-3"><div className="text-xs font-semibold mb-2">Noise Residual Map (Block Ratio: {an.forensic_metrics.noise_block_variance_ratio}x)</div><img src={withToken(`/api/evidence/${ev.evidence_id}/artifact/noise_map`)} alt="Noise" className="w-full max-h-72 object-contain rounded bg-[#060d18]" /></div>
                    <div className="rounded-xl border border-slate-800 bg-[#0b1526] p-3"><div className="text-xs font-semibold mb-2">2D FFT Frequency Spectrum</div><img src={withToken(`/api/evidence/${ev.evidence_id}/artifact/fft`)} alt="FFT" className="w-full max-h-72 object-contain rounded bg-[#060d18]" /></div>
                  </div>
                  <div className="rounded-xl border border-slate-800 bg-[#0b1526] p-4">
                    <h3 className="text-xs font-semibold mb-2">RGB Intensity Histogram</h3>
                    <div className="h-44">
                      <ResponsiveContainer width="100%" height="100%">
                        <BarChart data={an.forensic_metrics.histogram}>
                          <XAxis dataKey="bin" tick={{ fill: '#94a3b8', fontSize: 10 }} />
                          <YAxis tick={{ fill: '#94a3b8', fontSize: 10 }} />
                          <Tooltip contentStyle={{ backgroundColor: '#091324', borderColor: '#334155', fontSize: 11 }} />
                          <Bar dataKey="r" fill="#fb7185" />
                          <Bar dataKey="g" fill="#34d399" />
                          <Bar dataKey="b" fill="#38bdf8" />
                        </BarChart>
                      </ResponsiveContainer>
                    </div>
                  </div>
                </div>
              )}

              {tab === 'Deepfake Detection' && (
                <div className="rounded-xl border border-slate-800 bg-[#0b1526] p-4 space-y-3 text-xs">
                  <LimitationBanner text={an.explainability.limitations} />
                  <div className="flex justify-between items-center"><strong className="text-base">{an.prediction}</strong><StatusBadge status={an.explainability.model_status} /></div>
                  <div>Model: {an.explainability.model_name} (v{an.explainability.model_version}) • Confidence: <span className="font-mono">{an.confidence ?? 'Unavailable'}</span></div>
                </div>
              )}

              {tab === 'Explainability' && (
                <div className="grid grid-cols-1 lg:grid-cols-2 gap-4 text-xs">
                  <div className="rounded-xl border border-slate-800 bg-[#0b1526] p-3"><div className="font-semibold mb-2">Spatial Gradient / Edge Saliency Map</div><img src={withToken(`/api/evidence/${ev.evidence_id}/artifact/saliency`)} alt="Saliency" className="w-full max-h-80 object-contain rounded bg-[#060d18]" /></div>
                  <div className="rounded-xl border border-slate-800 bg-[#0b1526] p-4 space-y-2"><div className="font-semibold">Extracted Forensic & Frequency Features</div><pre className="bg-[#060d18] p-3 rounded border border-slate-800 font-mono">{JSON.stringify(an.explainability.features, null, 2)}</pre></div>
                </div>
              )}

              {tab === 'Findings' && (
                <div className="rounded-xl border border-slate-800 bg-[#0b1526] p-4 text-xs space-y-1.5">
                  <div><strong>Evidence ID:</strong> {ev.evidence_id} | <strong>SHA-256:</strong> <span className="font-mono">{ev.sha256}</span></div>
                  <div><strong>Prediction:</strong> {an.prediction} | <strong>ELA Std:</strong> {an.forensic_metrics.ela_std} | <strong>Noise Block Ratio:</strong> {an.forensic_metrics.noise_block_variance_ratio}x</div>
                </div>
              )}

              {tab === 'Report' && (
                <button onClick={async () => { const r = await api.createReport({ case_id: ev.case_id, evidence_id: ev.evidence_id, report_type: 'image_forensic', format: 'pdf' }); window.open(withToken(`/api/reports/${r.report_id}/download`), '_blank'); }} className="inline-flex items-center gap-1.5 px-4 py-2 rounded-lg bg-cyan-600 text-white text-xs font-medium">
                  <Download className="h-4 w-4" /> Generate & Download Image Forensic PDF
                </button>
              )}
            </div>
          )}
        </>
      )}
    </div>
  );
}
