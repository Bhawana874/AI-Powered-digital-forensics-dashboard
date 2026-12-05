import axios from 'axios';

export const TOKEN_KEY = 'cybertrace_auth_token';
export const USER_KEY = 'cybertrace_auth_user';

export const http = axios.create({
  baseURL: '/api',
});

http.interceptors.request.use((config) => {
  const token = localStorage.getItem(TOKEN_KEY);
  if (token) {
    config.headers.Authorization = `Bearer ${token}`;
  }
  return config;
});

export function withToken(url: string): string {
  const token = localStorage.getItem(TOKEN_KEY);
  if (!token) return url;
  const sep = url.includes('?') ? '&' : '?';
  return `${url}${sep}token=${encodeURIComponent(token)}`;
}

export const api = {
  // Auth
  login: (body: { username: string; password: string }) => http.post('/auth/login', body).then((r) => r.data),
  register: (body: any) => http.post('/auth/register', body).then((r) => r.data),
  me: () => http.get('/auth/me').then((r) => r.data),

  // Dashboard & Tools
  health: () => http.get('/health').then((r) => r.data),
  dashboard: () => http.get('/dashboard').then((r) => r.data),
  search: (q: string) => http.get(`/search?q=${encodeURIComponent(q)}`).then((r) => r.data),
  toolHealth: () => http.get('/tools/health').then((r) => r.data),

  // Cases
  listCases: (params?: any) => http.get('/cases', { params }).then((r) => r.data),
  createCase: (body: any) => http.post('/cases', body).then((r) => r.data),
  getCase: (caseId: string) => http.get(`/cases/${caseId}`).then((r) => r.data),
  updateCase: (caseId: string, body: any) => http.patch(`/cases/${caseId}`, body).then((r) => r.data),
  addNote: (caseId: string, body: any) => http.post(`/cases/${caseId}/notes`, body).then((r) => r.data),

  // Evidence Vault
  listEvidence: (params?: any) => http.get('/evidence', { params }).then((r) => r.data),
  uploadEvidence: (caseId: string, file: File, evidenceSource: string) => {
    const fd = new FormData();
    fd.append('case_id', caseId);
    fd.append('evidence_source', evidenceSource);
    fd.append('file', file);
    return http.post('/evidence/upload', fd).then((r) => r.data);
  },
  getEvidence: (evidenceId: string) => http.get(`/evidence/${evidenceId}`).then((r) => r.data),
  verifyEvidence: (evidenceId: string) => http.post(`/evidence/${evidenceId}/verify`).then((r) => r.data),

  // Audio, Accent, Synthetic Speech
  analyzeAudio: (evidenceId: string) => http.post('/audio/analyze', { evidence_id: evidenceId, run_sync: true }).then((r) => r.data),
  getAudio: (evidenceId: string) => http.get(`/audio/${evidenceId}`).then((r) => r.data),
  updateTranscript: (evidenceId: string, corrected_text: string) => http.patch(`/audio/${evidenceId}/transcript`, { corrected_text }).then((r) => r.data),

  analyzeAccent: (evidenceId: string) => http.post('/accent/analyze', { evidence_id: evidenceId, run_sync: true }).then((r) => r.data),
  getAccent: (evidenceId: string) => http.get(`/accent/${evidenceId}`).then((r) => r.data),

  analyzeSyntheticSpeech: (evidenceId: string) => http.post('/synthetic-speech/analyze', { evidence_id: evidenceId, run_sync: true }).then((r) => r.data),
  getSyntheticSpeech: (evidenceId: string) => http.get(`/synthetic-speech/${evidenceId}`).then((r) => r.data),

  // APK & Image
  analyzeApk: (evidenceId: string) => http.post('/apk/analyze', { evidence_id: evidenceId, run_sync: true }).then((r) => r.data),
  getApk: (evidenceId: string) => http.get(`/apk/${evidenceId}`).then((r) => r.data),

  analyzeImage: (evidenceId: string) => http.post('/image/analyze', { evidence_id: evidenceId, run_sync: true }).then((r) => r.data),
  getImage: (evidenceId: string) => http.get(`/image/${evidenceId}`).then((r) => r.data),

  // Location & Network Intel
  listLocations: (params?: any) => http.get('/location', { params }).then((r) => r.data),
  addLocation: (body: any) => http.post('/location', body).then((r) => r.data),

  intelStatus: () => http.get('/network-intelligence/status').then((r) => r.data),
  listNetworkIntel: (caseId?: string) => http.get('/network-intelligence', { params: caseId ? { case_id: caseId } : {} }).then((r) => r.data),
  queryNetworkIntel: (body: any) => http.post('/network-intelligence', body).then((r) => r.data),

  // Correlation & Timeline
  getCorrelation: (caseId: string) => http.get(`/correlation?case_id=${encodeURIComponent(caseId)}`).then((r) => r.data),
  addRelationship: (body: any) => http.post('/correlation/relationships', body).then((r) => r.data),

  listTimeline: (params?: any) => http.get('/timeline', { params }).then((r) => r.data),
  addTimeline: (body: any) => http.post('/timeline', body).then((r) => r.data),

  // Explainability, Models, Reports, Audit
  listModels: () => http.get('/models').then((r) => r.data),
  explainabilityOverview: () => http.get('/models/explainability').then((r) => r.data),
  listReports: (caseId?: string) => http.get('/reports', { params: caseId ? { case_id: caseId } : {} }).then((r) => r.data),
  createReport: (body: any) => http.post('/reports', body).then((r) => r.data),
  listAuditLogs: (limit = 150) => http.get(`/audit?limit=${limit}`).then((r) => r.data),
  listJobs: () => http.get('/audit/jobs').then((r) => r.data),
};
