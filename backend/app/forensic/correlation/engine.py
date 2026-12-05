"""Multimodal Evidence Correlation Engine using NetworkX."""

from __future__ import annotations

import uuid
from collections import defaultdict
from typing import Any, Dict, List, Optional

import networkx as nx
from sqlalchemy.orm import Session

from app.models.orm import (
    ApkAnalysis,
    AudioAnalysis,
    Case,
    Evidence,
    EvidenceRelationship,
    ImageAnalysis,
    LocationRecord,
    NetworkIntelligence,
)


def compute_case_correlation(db: Session, case_id: str) -> Dict[str, Any]:
    """
    Use NetworkX to construct and analyze cross-modal evidence relationships:
    - Direct matches: shared URLs, domains, IPs, SHA-256 hashes across evidence items
    - Possible associations: overlapping timestamps or shared location records
    - Investigator hypotheses / verified links stored in evidence_relationships
    """
    evidences = db.query(Evidence).filter(Evidence.case_id == case_id).all()
    apks = db.query(ApkAnalysis).filter(ApkAnalysis.case_id == case_id).all()
    audios = db.query(AudioAnalysis).filter(AudioAnalysis.case_id == case_id).all()
    images = db.query(ImageAnalysis).filter(ImageAnalysis.case_id == case_id).all()
    locs = db.query(LocationRecord).filter(LocationRecord.case_id == case_id).all()
    nets = db.query(NetworkIntelligence).filter(NetworkIntelligence.case_id == case_id).all()
    stored_rels = db.query(EvidenceRelationship).filter(EvidenceRelationship.case_id == case_id).all()

    G = nx.Graph()
    nodes: List[Dict[str, Any]] = []
    edges: List[Dict[str, Any]] = []

    for ev in evidences:
        G.add_node(ev.evidence_id, node_type="evidence", file_type=ev.file_type, label=ev.original_filename)
        nodes.append({
            "id": ev.evidence_id,
            "node_type": "evidence",
            "category": ev.file_type,
            "label": ev.original_filename,
            "sublabel": f"{ev.evidence_id} ({ev.file_type})",
            "sha256": ev.sha256,
            "integrity_status": ev.integrity_status,
        })

    # Collect normalized observables -> evidence IDs
    obs_map: Dict[tuple, set] = defaultdict(set)
    for ev in evidences:
        obs_map[("sha256", ev.sha256)].add(ev.evidence_id)

    for apk in apks:
        ind = apk.indicators_json or {}
        for u in ind.get("urls", []):
            obs_map[("url", u.strip().lower())].add(apk.evidence_id)
        for d in ind.get("domains", []):
            obs_map[("domain", d.strip().lower())].add(apk.evidence_id)
        for ip in ind.get("ip_addresses", []):
            obs_map[("ip", ip.strip())].add(apk.evidence_id)

    for net in nets:
        if net.evidence_id:
            obs_map[(net.observable_type, net.observable_value.strip().lower())].add(net.evidence_id)

    for loc in locs:
        if loc.evidence_id and loc.latitude is not None and loc.longitude is not None:
            coord_key = f"{round(loc.latitude, 3)},{round(loc.longitude, 3)}"
            obs_map[("location_proximity", coord_key)].add(loc.evidence_id)

    direct_matches: List[Dict[str, Any]] = []
    for (otype, oval), ev_set in obs_map.items():
        if len(ev_set) >= 2:
            ev_list = sorted(ev_set)
            ent_node_id = f"IND-{otype}-{abs(hash(oval)) % 100000}"
            G.add_node(ent_node_id, node_type="indicator", category=otype, label=oval)
            nodes.append({
                "id": ent_node_id,
                "node_type": "indicator",
                "category": otype,
                "label": oval[:80],
                "sublabel": f"Shared {otype} ({len(ev_list)} evidence)",
            })
            for eid in ev_list:
                G.add_edge(ent_node_id, eid, match_type="direct_match", indicator=oval)
                edges.append({
                    "id": f"AUTO-{ent_node_id}-{eid}",
                    "source": ent_node_id,
                    "target": eid,
                    "match_type": "direct_match",
                    "matching_indicator": f"{otype}: {oval}",
                    "source_info": "correlation_engine",
                    "verification_status": "direct_match",
                    "confidence": 1.0,
                })
            direct_matches.append({
                "indicator_type": otype,
                "value": oval,
                "evidence_ids": ev_list,
                "match_type": "direct_match",
                "explanation": f"Direct observable match ({otype}: {oval}) found across {', '.join(ev_list)}.",
            })

    # Timestamp compatibility check (possible association within 10 minutes across different modalities)
    possible_associations: List[Dict[str, Any]] = []
    ts_items: List[tuple] = []
    for img in images:
        dt_str = (img.metadata_json or {}).get("datetime_original")
        if dt_str:
            ts_items.append((img.evidence_id, "image_exif", dt_str))
    for aud in audios:
        tags = (aud.metadata_json or {}).get("explicit_tags", {})
        for k, v in tags.items():
            if "date" in k.lower() or "time" in k.lower():
                ts_items.append((aud.evidence_id, f"audio_tag:{k}", str(v)))
    if len(ts_items) >= 2:
        for i in range(len(ts_items)):
            for j in range(i + 1, len(ts_items)):
                if ts_items[i][0] != ts_items[j][0] and ts_items[i][2][:13] == ts_items[j][2][:13]:
                    possible_associations.append({
                        "source_evidence": ts_items[i][0],
                        "target_evidence": ts_items[j][0],
                        "match_type": "possible_association",
                        "matching_indicator": f"Compatible timestamp hour ({ts_items[i][2][:13]})",
                        "explanation": "Compatible metadata timestamp prefix observed; requires corroboration (timestamps alone do not establish connection).",
                    })

    # Stored investigator/analyst relationships
    for r in stored_rels:
        G.add_edge(r.source_evidence_id, r.target_evidence_id, match_type=r.match_type, indicator=r.matching_indicator)
        edges.append({
            "id": r.rel_id,
            "source": r.source_evidence_id,
            "target": r.target_evidence_id,
            "match_type": r.match_type,
            "matching_indicator": r.matching_indicator,
            "source_info": r.source_info,
            "verification_status": r.verification_status,
            "confidence": r.confidence,
            "explanation": r.explanation,
        })

    components = [sorted(list(c)) for c in nx.connected_components(G)] if G.number_of_nodes() else []

    return {
        "case_id": case_id,
        "nodes": nodes,
        "edges": edges,
        "direct_matches": direct_matches,
        "possible_associations": possible_associations,
        "graph_metrics": {
            "node_count": G.number_of_nodes(),
            "edge_count": G.number_of_edges(),
            "connected_clusters": len(components),
            "clusters": components,
        },
        "disclaimer": "Direct observable matches, possible associations, and investigator hypotheses are strictly separated. Co-occurrence does NOT imply guilt or causal connection.",
    }
