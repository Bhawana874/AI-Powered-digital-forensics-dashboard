import React, { useEffect, useRef } from 'react';
import L from 'leaflet';
import { AlertTriangle, MapPinOff, ShieldAlert } from 'lucide-react';

export function StatusBadge({ status }: { status: string }) {
  const s = (status || '').toLowerCase();
  const styles: Record<string, string> = {
    verified: 'bg-emerald-500/15 text-emerald-300 border-emerald-500/30',
    completed: 'bg-emerald-500/15 text-emerald-300 border-emerald-500/30',
    analyzed: 'bg-emerald-500/15 text-emerald-300 border-emerald-500/30',
    installed: 'bg-emerald-500/15 text-emerald-300 border-emerald-500/30',
    ready: 'bg-emerald-500/15 text-emerald-300 border-emerald-500/30',
    open: 'bg-cyan-500/15 text-cyan-300 border-cyan-500/30',
    active: 'bg-cyan-500/15 text-cyan-300 border-cyan-500/30',
    running: 'bg-cyan-500/15 text-cyan-300 border-cyan-500/30',
    low: 'bg-sky-500/15 text-sky-300 border-sky-500/30',
    queued: 'bg-amber-500/15 text-amber-300 border-amber-500/30',
    pending: 'bg-amber-500/15 text-amber-300 border-amber-500/30',
    moderate: 'bg-amber-500/15 text-amber-300 border-amber-500/30',
    medium: 'bg-amber-500/15 text-amber-300 border-amber-500/30',
    missing: 'bg-amber-500/15 text-amber-300 border-amber-500/30',
    untrained: 'bg-amber-500/15 text-amber-300 border-amber-500/30',
    untrained_or_missing: 'bg-amber-500/15 text-amber-300 border-amber-500/30',
    high: 'bg-orange-500/15 text-orange-300 border-orange-500/30',
    critical: 'bg-rose-500/15 text-rose-300 border-rose-500/30',
    modified: 'bg-rose-500/20 text-rose-300 border-rose-500/40',
    failed: 'bg-rose-500/15 text-rose-300 border-rose-500/30',
  };
  return (
    <span className={`inline-flex items-center px-2 py-0.5 rounded text-[11px] font-medium border ${styles[s] || 'bg-slate-800 text-slate-300 border-slate-700'}`}>
      {status}
    </span>
  );
}

export function LimitationBanner({ text }: { text: string }) {
  return (
    <div className="rounded-lg border border-amber-500/30 bg-amber-950/25 px-3.5 py-2 text-xs text-amber-200 flex items-center gap-2">
      <AlertTriangle className="h-4 w-4 shrink-0 text-amber-400" />
      <span>{text}</span>
    </div>
  );
}

export function EmptyState({ icon: Icon = ShieldAlert, title, description, action }: { icon?: any; title: string; description: string; action?: React.ReactNode }) {
  return (
    <div className="rounded-xl border border-dashed border-slate-800 bg-[#0a1322]/70 p-10 text-center flex flex-col items-center justify-center">
      <div className="h-11 w-11 rounded-full bg-slate-800/80 flex items-center justify-center text-cyan-400 mb-3">
        <Icon className="h-5 w-5" />
      </div>
      <h3 className="text-sm font-semibold text-slate-100">{title}</h3>
      <p className="text-xs text-slate-400 max-w-md mt-1.5 leading-relaxed">{description}</p>
      {action && <div className="mt-4">{action}</div>}
    </div>
  );
}

export function formatBytes(bytes: number): string {
  if (!bytes) return '0 B';
  const k = 1024;
  const sizes = ['B', 'KB', 'MB', 'GB'];
  const i = Math.floor(Math.log(bytes) / Math.log(k));
  return `${(bytes / Math.pow(k, i)).toFixed(i === 0 ? 0 : 2)} ${sizes[i]}`;
}

export interface MapMarker {
  latitude: number;
  longitude: number;
  label: string;
  source: string;
  timestamp?: string | null;
}

export function LocationMap({ markers, emptyMessage = 'GPS coordinates are not available in the supplied evidence.' }: { markers: MapMarker[]; emptyMessage?: string }) {
  const containerRef = useRef<HTMLDivElement | null>(null);
  const mapRef = useRef<L.Map | null>(null);

  useEffect(() => {
    if (!containerRef.current || markers.length === 0) return;

    if (mapRef.current) {
      mapRef.current.remove();
      mapRef.current = null;
    }

    const first = markers[0];
    const map = L.map(containerRef.current).setView([first.latitude, first.longitude], 11);
    mapRef.current = map;

    L.tileLayer('https://{s}.tile.openstreetmap.org/{z}/{x}/{y}.png', {
      attribution: '&copy; OpenStreetMap contributors',
    }).addTo(map);

    markers.forEach((m) => {
      L.circleMarker([m.latitude, m.longitude], {
        radius: 8,
        color: '#22d3ee',
        fillColor: '#0284c7',
        fillOpacity: 0.85,
      })
        .addTo(map)
        .bindPopup(
          `<div style="font-size:12px"><strong>${m.label}</strong><br/>Lat: ${m.latitude}, Lon: ${m.longitude}<br/>Source: ${m.source}${m.timestamp ? `<br/>Time: ${m.timestamp}` : ''}</div>`
        );
    });

    if (markers.length > 1) {
      const bounds = L.latLngBounds(markers.map((m) => [m.latitude, m.longitude]));
      map.fitBounds(bounds, { padding: [30, 30] });
    }

    return () => {
      map.remove();
      mapRef.current = null;
    };
  }, [markers]);

  if (markers.length === 0) {
    return (
      <div className="rounded-xl border border-dashed border-slate-800 bg-slate-950/60 p-6 text-center text-xs text-slate-400 flex flex-col items-center gap-2">
        <MapPinOff className="h-5 w-5 text-slate-500" />
        <span>{emptyMessage}</span>
      </div>
    );
  }

  return <div ref={containerRef} className="w-full h-64 rounded-xl border border-slate-800 z-0" />;
}
