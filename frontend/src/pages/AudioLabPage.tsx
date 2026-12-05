import React, { useEffect, useState } from 'react';
import { useQuery, useQueryClient } from '@tanstack/react-query';
import { useSearchParams } from 'react-router-dom';
import { AudioWaveform, Download, Globe, MapPin, Play, RefreshCw } from 'lucide-react';
import { Area, AreaChart, ResponsiveContainer, Tooltip, XAxis, YAxis } from 'recharts';
import { api, withToken } from '../services/api';
import { EmptyState, LimitationBanner, LocationMap, StatusBadge, formatBytes } from '../components/ForensicUI';

const TABS = [
  'Overview',
  'Metadata',
  'Waveform',
  'Spectrogram',
  'Transcription',
  'Accent Analysis',
  'Synthetic Speech Detection',
  'Manipulation Indicators',
  'Location & Network Intelligence',
  'Findings',
  'Export Report',
] as const;

export function AudioLabPage() {
  const [sp] = useSearchParams();
  const qc = useQueryClient();
  const [selectedId, setSelectedId] = useState(sp.get('id') || '');
  const [tab, setTab] = useState<(typeof TABS)[number]>('Overview');
  const [running, setRunning] = useState(false);
  const [transcriptInput, setTranscriptInput] = useState('');
  const [trMsg, setTrMsg] = useState('');

  // Location & Network Intel state
  const [latInput, setLatInput] = useState('');
  const [lonInput, setLonInput] = useState('');
  const [locSource, setLocSource] = useState<'associated_evidence' | 'manual_investigator' | 'unverified_claim'>('associated_evidence');
  const [locDesc, setLocDesc] = useState('');
  const [ipValue, setIpValue] = useState('');
  const [ipProvider, setIpProvider] = useState<'manual_telecom_record' | 'ip_lookup'>('manual_telecom_record');
  const [manualIsp, setManualIsp] = useState('');
  const [manualAsn, setManualAsn] = useState('');
  const [manualCountry, setManualCountry] = useState('');
  const [ipConfirmed, setIpConfirmed] = useState(false);

  const { data: audioItems = [] } = useQuery({
    queryKey: ['audio-evidence'],
    queryFn: () => api.listEvidence({ file_type: 'audio' }),
  });

  useEffect(() => {
    const qid = sp.get('id');
    if (qid) setSelectedId(qid);
    else if (!selectedId && audioItems.length > 0) setSelectedId(audioItems[0].evidence_id);
  }, [sp, audioItems, selectedId]);

  const ev = audioItems.find((e: any) => e.evidence_id === selectedId);
  const { data: audioData, refetch: refetchAudio } = useQuery({
    queryKey: ['audio-res', selectedId],
    queryFn: () => (selectedId ? api.getAudio(selectedId) : Promise.resolve(null)),
    enabled: Boolean(selectedId),
  });
  const { data: accentData, refetch: refetchAccent } = useQuery({
    queryKey: ['accent-res', selectedId],
    queryFn: () => (selectedId ? api.getAccent(selectedId) : Promise.resolve(null)),
    enabled: Boolean(selectedId),
  });
  const { data: synthData, refetch: refetchSynth } = useQuery({
    queryKey: ['synth-res', selectedId],
    queryFn: () => (selectedId ? api.getSyntheticSpeech(selectedId) : Promise.resolve(null)),
    enabled: Boolean(selectedId),
  });
  const { data: locations = [], refetch: refetchLocs } = useQuery({
    queryKey: ['locs-audio', selectedId],
    queryFn: () => (selectedId ? api.listLocations({ evidence_id: selectedId }) : Promise.resolve([])),
    enabled: Boolean(selectedId),
  });
  const { data: netIntel = [], refetch: refetchNet } = useQuery({
    queryKey: ['net-audio', ev?.case_id],
    queryFn: () => (ev?.case_id ? api.listNetworkIntel(ev.case_id) : Promise.resolve([])),
    enabled: Boolean(ev?.case_id),
  });

  useEffect(() => {
    const tr = audioData?.analysis?.transcription;
    if (tr) setTranscriptInput(tr.verified_human_transcript || tr.text || '');
  }, [audioData]);

  async function runAllAudio() {
    if (!selectedId) return;
    setRunning(true);
    try {
      await api.analyzeAudio(selectedId);
      await api.analyzeAccent(selectedId);
      await api.analyzeSyntheticSpeech(selectedId);
      await Promise.all([refetchAudio(), refetchAccent(), refetchSynth()]);
      qc.invalidateQueries();
    } finally {
      setRunning(false);
    }
  }

  async function handleAddLocation(e: React.FormEvent) {
    e.preventDefault();
    if (!ev) return;
    await api.addLocation({
      case_id: ev.case_id,
      evidence_id: ev.evidence_id,
      latitude: latInput ? parseFloat(latInput) : null,
      longitude: lonInput ? parseFloat(lonInput) : null,
      location_source: locSource,
      description: locDesc,
    });
    setLatInput('');
    setLonInput('');
    setLocDesc('');
    refetchLocs();
  }

  async function handleAddNetworkIntel(e: React.FormEvent) {
    e.preventDefault();
    if (!ev || !ipValue.trim()) return;
    await api.queryNetworkIntel({
      provider: ipProvider,
      observable_type: 'ip',
      observable_value: ipValue,
      case_id: ev.case_id,
      evidence_id: ev.evidence_id,
      user_confirmed: ipProvider === 'manual_telecom_record' ? true : ipConfirmed,
      manual_isp: manualIsp,
      manual_asn: manualAsn,
      manual_country: manualCountry,
    });
    setIpValue('');
    refetchNet();
  }

  const an = audioData?.analysis;
  const ac = accentData?.analysis;
  const sy = synthData?.analysis;

  const mapMarkers = (locations || [])
    .filter((l: any) => l.latitude !== null && l.longitude !== null)
    .map((l: any) => ({
      latitude: l.latitude,
      longitude: l.longitude,
      label: l.description || ev?.original_filename || 'Evidence Location',
      source: l.location_source,
      timestamp: l.recorded_timestamp,
    }));

  return (
    <div className="space-y-5">
      <div className="flex flex-wrap justify-between items-center gap-3">
        <div>
          <h1 className="text-xl font-bold">WhatsApp Voice Evidence Lab</h1>
          <p className="text-xs text-slate-400">Digital voice-message forensic examination, spectral analysis, transcription, accent & deepfake checks, and location/network intelligence.</p>
        </div>
        <div className="flex items-center gap-2">
          <select value={selectedId} onChange={(e) => setSelectedId(e.target.value)} className="rounded-lg bg-[#0b1526] border border-slate-800 px-3 py-2 text-xs min-w-[240px]">
            {audioItems.length === 0 && <option value="">No audio evidence uploaded</option>}
            {audioItems.map((e: any) => <option key={e.evidence_id} value={e.evidence_id}>{e.evidence_id} — {e.original_filename}</option>)}
          </select>
          <button onClick={runAllAudio} disabled={!selectedId || running} className="inline-flex items-center gap-1.5 px-3.5 py-2 rounded-lg bg-cyan-600 hover:bg-cyan-500 disabled:opacity-50 text-white text-xs font-medium">
            {running ? <RefreshCw className="h-3.5 w-3.5 animate-spin" /> : <Play className="h-3.5 w-3.5" />} Run Full Audio Lab
          </button>
        </div>
      </div>

      {!ev ? (
        <EmptyState icon={AudioWaveform} title="No Audio Evidence Available" description="Upload a WAV, MP3, M4A, AAC, OGG, or OPUS file in the Digital Evidence Vault first." />
      ) : (
        <>
          <div className="rounded-xl border border-slate-800 bg-[#0b1526] p-4 flex flex-wrap items-center justify-between gap-4">
            <div className="text-xs">
              <div className="font-semibold text-sm"><span className="font-mono text-cyan-300 mr-2">{ev.evidence_id}</span>{ev.original_filename}</div>
              <div className="text-slate-400 mt-0.5">{ev.detected_signature} • {formatBytes(ev.file_size)} • SHA-256: <span className="font-mono">{ev.sha256.slice(0, 20)}...</span></div>
            </div>
            <audio controls src={withToken(`/api/evidence/${ev.evidence_id}/media`)} className="h-9 max-w-md w-full" />
          </div>

          <div className="flex flex-wrap gap-1.5 border-b border-slate-800 pb-2">
            {TABS.map((t) => (
              <button key={t} onClick={() => setTab(t)} className={`px-3 py-1.5 rounded-lg text-xs font-medium transition ${tab === t ? 'bg-cyan-500/20 text-cyan-300 border border-cyan-500/40' : 'text-slate-400 hover:text-slate-200'}`}>
                {t}
              </button>
            ))}
          </div>

          {!an && !['Location & Network Intelligence', 'Export Report'].includes(tab) ? (
            <EmptyState icon={AudioWaveform} title="Audio Analysis Not Yet Executed" description="Click 'Run Full Audio Lab' to run metadata extraction, waveform/spectrogram rendering, accent, and synthetic speech checks." />
          ) : (
            <div className="space-y-4">
              {tab === 'Overview' && an && (
                <div className="space-y-4">
                  <LimitationBanner text={an.metadata.whatsapp_compatibility_note} />
                  <div className="grid grid-cols-2 md:grid-cols-5 gap-3 text-xs">
                    <div className="rounded-xl border border-slate-800 bg-[#0b1526] p-3"><div className="text-slate-400">Duration</div><div className="font-mono font-bold text-base mt-1">{an.duration_sec}s</div></div>
                    <div className="rounded-xl border border-slate-800 bg-[#0b1526] p-3"><div className="text-slate-400">Sample Rate</div><div className="font-mono font-bold text-base mt-1">{an.sample_rate} Hz</div></div>
                    <div className="rounded-xl border border-slate-800 bg-[#0b1526] p-3"><div className="text-slate-400">Codec</div><div className="font-mono font-bold text-base mt-1">{an.codec}</div></div>
                    <div className="rounded-xl border border-slate-800 bg-[#0b1526] p-3"><div className="text-slate-400">Est. SNR</div><div className="font-mono font-bold text-base mt-1">{an.snr_db} dB</div></div>
                    <div className="rounded-xl border border-slate-800 bg-[#0b1526] p-3"><div className="text-slate-400">Anomaly Markers</div><div className="font-mono font-bold text-base mt-1">{an.manipulation.discontinuity_count}</div></div>
                  </div>
                </div>
              )}

              {tab === 'Metadata' && an && (
                <div className="rounded-xl border border-slate-800 bg-[#0b1526] p-4 text-xs space-y-2">
                  <h3 className="text-sm font-semibold">Audio Container & Stream Metadata</h3>
                  <div>Codec: <span className="font-mono">{an.codec}</span> | Channels: {an.channels} | Bitrate: {an.bitrate_bps || 'Unavailable'} bps | Bit Depth: {an.metadata.bit_depth || 'Unavailable'}</div>
                  <div>Decoder: {an.metadata.decoder_used}</div>
                  <div>Explicit Tags: <pre className="mt-1 bg-[#060d18] p-2 rounded border border-slate-800 font-mono">{JSON.stringify(an.metadata.explicit_tags, null, 2)}</pre></div>
                  <div className="text-amber-300">Unavailable Metadata: {(an.metadata.unavailable_fields || []).join(' • ')}</div>
                </div>
              )}

              {tab === 'Waveform' && an && (
                <div className="space-y-4">
                  <div className="rounded-xl border border-slate-800 bg-[#0b1526] p-4">
                    <h3 className="text-sm font-semibold mb-2">Interactive Waveform RMS Envelope</h3>
                    <div className="h-48">
                      <ResponsiveContainer width="100%" height="100%">
                        <AreaChart data={an.features.waveform_envelope}>
                          <XAxis dataKey="t" tick={{ fill: '#94a3b8', fontSize: 10 }} />
                          <YAxis tick={{ fill: '#94a3b8', fontSize: 10 }} />
                          <Tooltip contentStyle={{ backgroundColor: '#091324', borderColor: '#334155', fontSize: 11 }} />
                          <Area type="monotone" dataKey="rms" stroke="#22d3ee" fill="#22d3ee" fillOpacity={0.25} />
                        </AreaChart>
                      </ResponsiveContainer>
                    </div>
                  </div>
                  <img src={withToken(`/api/evidence/${ev.evidence_id}/artifact/waveform`)} alt="Waveform" className="w-full rounded-xl border border-slate-800" />
                </div>
              )}

              {tab === 'Spectrogram' && an && (
                <div className="space-y-4">
                  <img src={withToken(`/api/evidence/${ev.evidence_id}/artifact/spectrogram`)} alt="Mel Spectrogram" className="w-full rounded-xl border border-slate-800" />
                  <div className="rounded-xl border border-slate-800 bg-[#0b1526] p-4 text-xs grid grid-cols-2 md:grid-cols-4 gap-2 font-mono">
                    <div>Centroid: {an.features.spectral_centroid_hz} Hz</div>
                    <div>Bandwidth: {an.features.spectral_bandwidth_hz} Hz</div>
                    <div>Rolloff: {an.features.spectral_rolloff_hz} Hz</div>
                    <div>Flatness: {an.features.spectral_flatness}</div>
                    <div>F0 Mean: {an.features.f0_mean_hz ?? 'Unvoiced'} Hz</div>
                    <div>Clipping: {an.features.clipping_samples} samples</div>
                    <div>Speech Segs: {an.features.speech_segments.length}</div>
                    <div>Silence Segs: {an.features.silence_segments.length}</div>
                  </div>
                </div>
              )}

              {tab === 'Transcription' && an && (
                <div className="rounded-xl border border-slate-800 bg-[#0b1526] p-4 space-y-3 text-xs">
                  <LimitationBanner text={an.transcription.disclaimer} />
                  <textarea rows={4} value={transcriptInput} onChange={(e) => setTranscriptInput(e.target.value)} placeholder="Enter verified human transcript or review AI ASR output..." className="w-full rounded-lg bg-[#060d18] border border-slate-800 p-3" />
                  <div className="flex justify-between items-center">
                    <span className="text-emerald-400">{trMsg}</span>
                    <button onClick={async () => { await api.updateTranscript(ev.evidence_id, transcriptInput); setTrMsg('Verified transcript saved.'); refetchAudio(); }} className="px-3 py-1.5 rounded bg-cyan-600 text-white font-medium">
                      Save Verified Human Transcript
                    </button>
                  </div>
                </div>
              )}

              {tab === 'Accent Analysis' && (
                <div className="rounded-xl border border-slate-800 bg-[#0b1526] p-4 space-y-3 text-xs">
                  <LimitationBanner text={ac?.limitations || 'Accent classification must NEVER be used to prove speaker identity, city, nationality, or GPS location.'} />
                  {ac ? (
                    <div className="space-y-2">
                      <div className="flex items-center gap-2"><strong className="text-sm">{ac.predicted_accent}</strong><StatusBadge status={ac.model_status} /></div>
                      <div>Model: {ac.model_name} (v{ac.model_version}) • Confidence: {ac.confidence ?? 'Unavailable'}</div>
                      <pre className="bg-[#060d18] p-2 rounded border border-slate-800 font-mono">{JSON.stringify(ac.important_features, null, 2)}</pre>
                    </div>
                  ) : (
                    <div>Accent analysis pending.</div>
                  )}
                </div>
              )}

              {tab === 'Synthetic Speech Detection' && (
                <div className="rounded-xl border border-slate-800 bg-[#0b1526] p-4 space-y-3 text-xs">
                  <LimitationBanner text={sy?.limitations || 'Synthetic speech predictions are probabilistic indicators, not standalone forensic proof.'} />
                  {sy ? (
                    <div className="space-y-2">
                      <div className="flex items-center gap-2"><strong className="text-sm">{sy.prediction}</strong><StatusBadge status={sy.model_status} /></div>
                      <div>Confidence: {sy.confidence ?? 'Unavailable (Model weights missing)'}</div>
                      <pre className="bg-[#060d18] p-2 rounded border border-slate-800 font-mono">{JSON.stringify(sy.explainability, null, 2)}</pre>
                    </div>
                  ) : (
                    <div>Synthetic speech analysis pending.</div>
                  )}
                </div>
              )}

              {tab === 'Manipulation Indicators' && an && (
                <div className="rounded-xl border border-slate-800 bg-[#0b1526] p-4 space-y-3 text-xs">
                  <LimitationBanner text={an.manipulation.disclaimer} />
                  {an.manipulation.markers.length === 0 ? (
                    <div className="text-slate-400">No abrupt cepstral/spectral discontinuity flags exceeded threshold (z &gt; 3.2).</div>
                  ) : (
                    an.manipulation.markers.map((m: any, i: number) => (
                      <div key={i} className="rounded-lg bg-[#060d18] border border-slate-800 p-3">
                        <div className="font-mono text-amber-300">t = {m.timestamp_sec}s (z = {m.z_score}) • [{m.classification}]</div>
                        <div className="text-slate-300 mt-0.5">{m.note}</div>
                      </div>
                    ))
                  )}
                </div>
              )}

              {tab === 'Location & Network Intelligence' && (
                <div className="space-y-4">
                  <LimitationBanner text={an?.metadata?.gps_status || 'GPS coordinates are not available in the supplied audio evidence. Never infer coordinates from accent or codec.'} />
                  <div className="grid grid-cols-1 lg:grid-cols-2 gap-4">
                    <div className="rounded-xl border border-slate-800 bg-[#0b1526] p-4 space-y-3 text-xs">
                      <h3 className="text-sm font-semibold flex items-center gap-1.5"><MapPin className="h-4 w-4 text-cyan-400" /> Interactive Location Map</h3>
                      <LocationMap markers={mapMarkers} emptyMessage="GPS coordinates are not available in the supplied audio evidence. Associate authorized device/image GPS records below to visualize." />
                      <form onSubmit={handleAddLocation} className="space-y-2 pt-2 border-t border-slate-800">
                        <div className="font-semibold text-slate-300">Associate Authorized Location Record</div>
                        <div className="grid grid-cols-2 gap-2">
                          <input required type="number" step="any" value={latInput} onChange={(e) => setLatInput(e.target.value)} placeholder="Latitude (e.g. 28.6139)" className="rounded bg-[#060d18] border border-slate-800 px-2.5 py-1.5" />
                          <input required type="number" step="any" value={lonInput} onChange={(e) => setLonInput(e.target.value)} placeholder="Longitude (e.g. 77.2090)" className="rounded bg-[#060d18] border border-slate-800 px-2.5 py-1.5" />
                        </div>
                        <select value={locSource} onChange={(e) => setLocSource(e.target.value as any)} className="w-full rounded bg-[#060d18] border border-slate-800 px-2.5 py-1.5">
                          <option value="associated_evidence">Location associated through separate evidence (CDR / EXIF)</option>
                          <option value="manual_investigator">Manually entered investigator information</option>
                          <option value="unverified_claim">Unverified location claim</option>
                        </select>
                        <input value={locDesc} onChange={(e) => setLocDesc(e.target.value)} placeholder="Source description & timestamp note..." className="w-full rounded bg-[#060d18] border border-slate-800 px-2.5 py-1.5" />
                        <button type="submit" className="px-3 py-1.5 rounded bg-cyan-600 text-white font-medium">Save Location Record</button>
                      </form>
                    </div>

                    <div className="rounded-xl border border-slate-800 bg-[#0b1526] p-4 space-y-3 text-xs">
                      <h3 className="text-sm font-semibold flex items-center gap-1.5"><Globe className="h-4 w-4 text-cyan-400" /> Service-Provider & Network Intelligence</h3>
                      <p className="text-slate-400">Enter authorized IP/telecom records or perform explicit-consent lookup. Subscriber identity requires legal telecom records.</p>
                      <form onSubmit={handleAddNetworkIntel} className="space-y-2">
                        <div className="grid grid-cols-2 gap-2">
                          <select value={ipProvider} onChange={(e) => setIpProvider(e.target.value as any)} className="rounded bg-[#060d18] border border-slate-800 px-2.5 py-1.5">
                            <option value="manual_telecom_record">Manual Authorized Telecom Record</option>
                            <option value="ip_lookup">External Public IP Lookup (ipapi.co)</option>
                          </select>
                          <input required value={ipValue} onChange={(e) => setIpValue(e.target.value)} placeholder="Public IP (e.g. 198.51.100.1)" className="rounded bg-[#060d18] border border-slate-800 px-2.5 py-1.5 font-mono" />
                        </div>
                        {ipProvider === 'manual_telecom_record' ? (
                          <div className="grid grid-cols-3 gap-2">
                            <input value={manualAsn} onChange={(e) => setManualAsn(e.target.value)} placeholder="ASN" className="rounded bg-[#060d18] border border-slate-800 px-2 py-1.5" />
                            <input value={manualIsp} onChange={(e) => setManualIsp(e.target.value)} placeholder="ISP / Org" className="rounded bg-[#060d18] border border-slate-800 px-2 py-1.5" />
                            <input value={manualCountry} onChange={(e) => setManualCountry(e.target.value)} placeholder="Country" className="rounded bg-[#060d18] border border-slate-800 px-2 py-1.5" />
                          </div>
                        ) : (
                          <label className="flex items-center gap-2 text-slate-300">
                            <input type="checkbox" checked={ipConfirmed} onChange={(e) => setIpConfirmed(e.target.checked)} />
                            <span>Confirm outbound IP lookup (no audio transmitted)</span>
                          </label>
                        )}
                        <button type="submit" className="px-3 py-1.5 rounded bg-cyan-600 text-white font-medium">Record / Lookup Network Intel</button>
                      </form>
                      <div className="space-y-1.5 max-h-40 overflow-y-auto pt-2">
                        {netIntel.map((n: any) => (
                          <div key={n.intel_id} className="rounded bg-[#060d18] border border-slate-800 p-2">
                            <div className="flex justify-between font-mono"><span className="text-cyan-300">{n.observable_value}</span><StatusBadge status={n.status} /></div>
                            <div className="text-slate-400">{n.isp_org || 'N/A'} {n.asn ? `(${n.asn})` : ''} • {n.country || 'N/A'}</div>
                          </div>
                        ))}
                      </div>
                    </div>
                  </div>
                </div>
              )}

              {tab === 'Findings' && an && (
                <div className="rounded-xl border border-slate-800 bg-[#0b1526] p-4 text-xs space-y-2">
                  <h3 className="text-sm font-semibold">Structured Audio Forensic Summary</h3>
                  <div><strong>Signal Properties:</strong> {an.duration_sec}s, {an.sample_rate}Hz, {an.codec}, SNR={an.snr_db}dB</div>
                  <div><strong>Accent Prediction:</strong> {ac?.predicted_accent || 'Not run'}</div>
                  <div><strong>Synthetic Speech Prediction:</strong> {sy?.prediction || 'Not run'}</div>
                  <div><strong>Discontinuity Markers:</strong> {an.manipulation.discontinuity_count}</div>
                  <div><strong>Location Records:</strong> {locations.length}</div>
                </div>
              )}

              {tab === 'Export Report' && (
                <div className="rounded-xl border border-slate-800 bg-[#0b1526] p-4 space-y-3 text-xs">
                  <h3 className="text-sm font-semibold">Export Audio Forensic Outputs</h3>
                  <div className="flex flex-wrap gap-2">
                    <a href={withToken(`/api/audio/${ev.evidence_id}/export?fmt=csv`)} className="inline-flex items-center gap-1.5 px-3 py-2 rounded-lg border border-slate-700 hover:bg-slate-800"><Download className="h-3.5 w-3.5" /> Export Acoustic Features (CSV)</a>
                    <a href={withToken(`/api/audio/${ev.evidence_id}/export?fmt=json`)} className="inline-flex items-center gap-1.5 px-3 py-2 rounded-lg border border-slate-700 hover:bg-slate-800"><Download className="h-3.5 w-3.5" /> Export Acoustic Features (JSON)</a>
                    <button onClick={async () => { const r = await api.createReport({ case_id: ev.case_id, evidence_id: ev.evidence_id, report_type: 'audio_forensic', format: 'pdf' }); window.open(withToken(`/api/reports/${r.report_id}/download`), '_blank'); }} className="inline-flex items-center gap-1.5 px-3 py-2 rounded-lg bg-cyan-600 text-white font-medium">
                      <Download className="h-3.5 w-3.5" /> Generate & Download Audio Forensic PDF
                    </button>
                  </div>
                </div>
              )}
            </div>
          )}
        </>
      )}
    </div>
  );
}
