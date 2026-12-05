"""Android APK Static Malware Analysis Pipeline (NEVER executes or installs APKs)."""

from __future__ import annotations

import hashlib
import math
import re
import zipfile
from collections import Counter
from pathlib import Path
from typing import Any, Dict, List, Set, Tuple

from app.config import settings

try:
    import yara
except ImportError:
    yara = None

try:
    from pyaxmlparser import APK as PyAxmlAPK
except ImportError:
    PyAxmlAPK = None

try:
    from androguard.core.bytecodes.apk import APK as AndroAPK
except Exception:
    try:
        from androguard.core.apk import APK as AndroAPK
    except Exception:
        AndroAPK = None


URL_RE = re.compile(rb"https?://[A-Za-z0-9.\-_:/?#\[\]@!$&'()*+,;=%]{4,180}")
IP_RE = re.compile(rb"\b(?:(?:25[0-5]|2[0-4]\d|[01]?\d\d?)\.){3}(?:25[0-5]|2[0-4]\d|[01]?\d\d?)\b")
DOMAIN_RE = re.compile(rb"\b(?:[a-zA-Z0-9\-]{2,32}\.)+(?:com|net|org|io|ru|cn|xyz|top|tk|info|biz|onion|app|dev)\b")

DANGEROUS_PERMS = {
    "android.permission.READ_SMS": ("SMS", "Read SMS messages / OTPs"),
    "android.permission.SEND_SMS": ("SMS", "Send SMS messages"),
    "android.permission.RECEIVE_SMS": ("SMS", "Intercept incoming SMS"),
    "android.permission.READ_CALL_LOG": ("Call Logs", "Read call history"),
    "android.permission.READ_CONTACTS": ("Contacts", "Read address book"),
    "android.permission.ACCESS_FINE_LOCATION": ("Location", "Read precise GPS location"),
    "android.permission.ACCESS_COARSE_LOCATION": ("Location", "Read approximate location"),
    "android.permission.RECORD_AUDIO": ("Microphone", "Record microphone audio"),
    "android.permission.CAMERA": ("Camera", "Capture camera photos/video"),
    "android.permission.READ_EXTERNAL_STORAGE": ("Storage", "Read shared storage"),
    "android.permission.WRITE_EXTERNAL_STORAGE": ("Storage", "Write shared storage"),
}

SPECIAL_SENSITIVE_PERMS = {
    "android.permission.BIND_ACCESSIBILITY_SERVICE": ("Accessibility", "Observe & automate UI across apps"),
    "android.permission.SYSTEM_ALERT_WINDOW": ("Overlay", "Draw overlays atop other apps"),
    "android.permission.BIND_DEVICE_ADMIN": ("Device Admin", "Enforce device admin policies"),
    "android.permission.REQUEST_INSTALL_PACKAGES": ("Installer", "Install additional APK packages"),
    "android.permission.RECEIVE_BOOT_COMPLETED": ("Persistence", "Auto-start on device boot"),
    "android.permission.QUERY_ALL_PACKAGES": ("Reconnaissance", "List installed applications"),
}

NORMAL_PERMS = {
    "android.permission.INTERNET": ("Network", "Open network connections"),
    "android.permission.ACCESS_NETWORK_STATE": ("Network", "Inspect connectivity state"),
    "android.permission.WAKE_LOCK": ("Power", "Keep CPU/screen active"),
    "android.permission.VIBRATE": ("Hardware", "Control vibrator"),
}

API_PATTERNS: List[Tuple[str, str, str, bytes]] = [
    ("Dynamic Class Loading (DexClassLoader)", "high", "Detects runtime loading of external DEX payloads", b"DexClassLoader"),
    ("In-Memory DEX Loading", "high", "Loads executable DEX directly from memory buffer", b"InMemoryDexClassLoader"),
    ("Java Reflection Invocation", "medium", "Invokes methods reflectively, which can obscure control flow", b"java/lang/reflect/Method"),
    ("OS Command Execution (Runtime.exec)", "high", "Executes shell commands on Android host", b"Ljava/lang/Runtime;->exec"),
    ("SMS Manager API", "medium", "Interacts with SMS sending/receiving APIs", b"SmsManager"),
    ("AccessibilityService Binding", "high", "Monitors UI events or automates taps", b"AccessibilityService"),
    ("System Overlay Window", "high", "Displays floating overlays", b"TYPE_APPLICATION_OVERLAY"),
    ("DevicePolicyManager", "medium", "Interacts with device administrator APIs", b"DevicePolicyManager"),
    ("AudioRecord API", "medium", "Captures raw microphone audio", b"AudioRecord"),
    ("HttpURLConnection", "info", "Performs HTTP network communication", b"HttpURLConnection"),
]


def _entropy(data: bytes) -> float:
    if not data:
        return 0.0
    counts = Counter(data)
    n = len(data)
    return round(-sum((c / n) * math.log2(c / n) for c in counts.values()), 4)


def _categorize_perm(p: str) -> Dict[str, str]:
    if p in SPECIAL_SENSITIVE_PERMS:
        fn, desc = SPECIAL_SENSITIVE_PERMS[p]
        return {"permission": p, "category": "special_sensitive", "capability": fn, "explanation": desc}
    if p in DANGEROUS_PERMS:
        fn, desc = DANGEROUS_PERMS[p]
        return {"permission": p, "category": "dangerous", "capability": fn, "explanation": desc}
    if p in NORMAL_PERMS:
        fn, desc = NORMAL_PERMS[p]
        return {"permission": p, "category": "normal", "capability": fn, "explanation": desc}
    return {"permission": p, "category": "other", "capability": "Custom/Platform", "explanation": "Custom or vendor-defined permission"}


def analyze_apk_evidence(
    evidence_id: str,
    original_filename: str,
    file_size: int,
    sha256: str,
    working_path: Path,
) -> Dict[str, Any]:
    package_name = app_name = version_name = min_sdk = target_sdk = None
    perms_raw: List[str] = []
    activities: List[str] = []
    services: List[str] = []
    receivers: List[str] = []
    providers: List[str] = []
    certs: List[Dict[str, Any]] = []
    exported_components: List[str] = []
    debuggable = False
    parser_used = "zipfile-static"

    if AndroAPK is not None:
        try:
            a = AndroAPK(str(working_path))
            package_name = a.get_package()
            app_name = a.get_app_name()
            version_name = a.get_androidversion_name()
            min_sdk = str(a.get_min_sdk_version() or "")
            target_sdk = str(a.get_target_sdk_version() or "")
            perms_raw = list(a.get_permissions() or [])
            activities = list(a.get_activities() or [])
            services = list(a.get_services() or [])
            receivers = list(a.get_receivers() or [])
            providers = list(a.get_providers() or [])
            parser_used = "androguard"
            for c in (a.get_certificates() or [])[:3]:
                der = c.dump()
                certs.append({
                    "subject": str(c.subject),
                    "issuer": str(c.issuer),
                    "sha256_fingerprint": hashlib.sha256(der).hexdigest(),
                })
        except Exception:
            pass

    if parser_used != "androguard" and PyAxmlAPK is not None:
        try:
            pa = PyAxmlAPK(str(working_path))
            package_name = pa.package
            app_name = pa.get_app_name()
            version_name = pa.version_name
            min_sdk = str(pa.get_min_sdk_version() or "")
            target_sdk = str(pa.get_target_sdk_version() or "")
            perms_raw = list(pa.get_permissions() or [])
            activities = list(pa.get_activities() or [])
            services = list(pa.get_services() or [])
            receivers = list(pa.get_receivers() or [])
            providers = list(pa.get_providers() or [])
            parser_used = "pyaxmlparser"
        except Exception:
            pass

    urls: Set[str] = set()
    ips: Set[str] = set()
    domains: Set[str] = set()
    native_libs: List[str] = []
    dex_info: List[Dict[str, Any]] = []
    api_hits: List[Dict[str, Any]] = []
    yara_matches: List[Dict[str, Any]] = []

    with zipfile.ZipFile(working_path, "r") as zf:
        for info in zf.infolist()[:1200]:
            name = info.filename
            if ".." in Path(name).parts:
                continue
            if name.endswith(".dex"):
                data = zf.read(name)[:8 * 1024 * 1024]
                dex_info.append({"name": name, "size": info.file_size, "entropy": _entropy(data)})
                for u in URL_RE.findall(data)[:60]:
                    urls.add(u.decode("utf-8", errors="ignore"))
                for ip in IP_RE.findall(data)[:50]:
                    s = ip.decode("ascii", errors="ignore")
                    if not s.startswith(("0.", "127.")):
                        ips.add(s)
                for dom in DOMAIN_RE.findall(data)[:60]:
                    domains.add(dom.decode("ascii", errors="ignore").lower())
                for label, sev, why, pat in API_PATTERNS:
                    if pat in data:
                        api_hits.append({
                            "indicator": label,
                            "severity": sev,
                            "why": why,
                            "location": name,
                            "evidence": pat.decode("utf-8", errors="ignore"),
                        })
                if yara is not None:
                    for rf in sorted(settings.YARA_RULES_DIR.glob("*.yar")):
                        try:
                            rules = yara.compile(filepath=str(rf))
                            for m in rules.match(data=data, timeout=10):
                                yara_matches.append({
                                    "rule_name": m.rule,
                                    "rule_file": rf.name,
                                    "location": name,
                                    "severity": getattr(m, "meta", {}).get("severity", "medium"),
                                    "description": getattr(m, "meta", {}).get("description", ""),
                                    "false_positive_note": getattr(m, "meta", {}).get("false_positive_note", ""),
                                })
                        except Exception:
                            pass
            elif name.startswith("lib/") and name.endswith(".so"):
                native_libs.append(name)
            elif name == "AndroidManifest.xml" and parser_used == "zipfile-static":
                raw_xml = zf.read(name)[:2 * 1024 * 1024].decode("utf-8", errors="ignore")
                pkg_m = re.search(r'package=["\']([^"\']+)["\']', raw_xml)
                if pkg_m:
                    package_name = pkg_m.group(1)
                if 'android:debuggable="true"' in raw_xml:
                    debuggable = True
                for pm in re.findall(r"android\.permission\.[A-Z0-9_]+", raw_xml):
                    if pm not in perms_raw:
                        perms_raw.append(pm)
                for act in re.findall(r'<activity[^>]+android:name=["\']([^"\']+)["\']', raw_xml):
                    activities.append(act)
                for svc in re.findall(r'<service[^>]+android:name=["\']([^"\']+)["\']', raw_xml):
                    services.append(svc)
                for rcv in re.findall(r'<receiver[^>]+android:name=["\']([^"\']+)["\']', raw_xml):
                    receivers.append(rcv)

    categorized_perms = [_categorize_perm(p) for p in sorted(set(perms_raw))]
    special_cnt = sum(1 for p in categorized_perms if p["category"] == "special_sensitive")
    danger_cnt = sum(1 for p in categorized_perms if p["category"] == "dangerous")

    # Transparent 0-100 heuristic risk scoring
    breakdown: List[Dict[str, Any]] = []
    score = 0.0

    p_pts = min(25.0, special_cnt * 8.0 + danger_cnt * 3.0)
    if p_pts > 0:
        score += p_pts
        breakdown.append({"rule": "Permission Exposure", "points": round(p_pts, 1), "max": 25, "detail": f"{special_cnt} special/sensitive, {danger_cnt} dangerous permissions"})

    high_api = sum(1 for a in api_hits if a["severity"] == "high")
    med_api = sum(1 for a in api_hits if a["severity"] == "medium")
    a_pts = min(35.0, high_api * 10.0 + med_api * 5.0)
    if a_pts > 0:
        score += a_pts
        breakdown.append({"rule": "Sensitive API Indicators", "points": round(a_pts, 1), "max": 35, "detail": f"{high_api} high-severity, {med_api} medium-severity static patterns"})

    y_pts = min(20.0, len(yara_matches) * 8.0)
    if y_pts > 0:
        score += y_pts
        breakdown.append({"rule": "YARA Rule Matches", "points": round(y_pts, 1), "max": 20, "detail": f"{len(yara_matches)} YARA rule trigger(s)"})

    n_pts = min(15.0, len(urls) * 2.0 + len(ips) * 3.0)
    if n_pts > 0:
        score += n_pts
        breakdown.append({"rule": "Embedded Network Endpoints", "points": round(n_pts, 1), "max": 15, "detail": f"{len(urls)} URL(s), {len(ips)} IPv4(s)"})

    if debuggable:
        score += 5.0
        breakdown.append({"rule": "Debuggable Manifest Flag", "points": 5.0, "max": 5, "detail": "android:debuggable=true"})

    score = round(min(100.0, score), 1)
    if score >= 80:
        risk_cat, classification = "Critical", "High-risk"
    elif score >= 60:
        risk_cat, classification = "High", "High-risk"
    elif score >= 30:
        risk_cat, classification = "Moderate", "Suspicious"
    else:
        risk_cat, classification = "Low", "Benign indicators observed"

    return {
        "execution_policy": "STATIC_ANALYSIS_ONLY — APK was never installed or executed.",
        "package_name": package_name,
        "app_name": app_name,
        "version_name": version_name,
        "min_sdk": min_sdk,
        "target_sdk": target_sdk,
        "risk_score": score,
        "risk_category": risk_cat,
        "classification": classification,
        "manifest": {
            "parser_used": parser_used,
            "debuggable": debuggable,
            "activities": activities[:80],
            "services": services[:80],
            "receivers": receivers[:80],
            "providers": providers[:80],
            "exported_components": exported_components,
            "native_libraries": native_libs[:80],
            "dex_files": dex_info,
            "certificates": certs,
        },
        "permissions": {
            "total": len(categorized_perms),
            "items": categorized_perms,
            "disclaimer": "Requesting dangerous or sensitive permissions does NOT alone prove malicious intent.",
        },
        "indicators": {
            "api_findings": api_hits,
            "urls": sorted(urls)[:80],
            "ip_addresses": sorted(ips)[:60],
            "domains": sorted(domains)[:80],
        },
        "yara_matches": yara_matches,
        "risk_breakdown": breakdown,
        "limitations": "Heuristic score (0-100) reflects static indicators only and is not a universal malware verdict.",
    }
