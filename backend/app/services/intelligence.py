import io
import re
import hashlib
from urllib.parse import urlparse
from datetime import datetime

import networkx as nx
import numpy as np
from sklearn.linear_model import LogisticRegression
from reportlab.lib.pagesizes import letter
from reportlab.pdfgen import canvas


# --- 1. Normalization ---
def normalize_indicator(raw: str) -> tuple[str, str]:
    value = raw.strip().lower()
    digits = re.sub(r"\D", "", value)
    if len(digits) >= 10 and not any(c.isalpha() for c in value):
        return f"+{digits}", "phone"
    if "://" in value:
        parsed = urlparse(value)
        host = parsed.netloc.replace("www.", "")
        return host or value, "url"
    if "." in value and " " not in value:
        return value.replace("www.", ""), "domain"
    return value, "unknown"


# --- 2. Baseline ML Model (Scikit-learn) ---
# Features: [suspicious_keyword_count, length_over_25, has_ip_or_digits, flagged_history_count, community_report_count]
_X_TRAIN = np.array([
    [0, 0, 0, 0, 0],
    [0, 0, 0, 0, 1],
    [1, 1, 0, 1, 1],
    [2, 1, 1, 2, 3],
    [3, 1, 1, 3, 5],
    [0, 1, 0, 0, 0],
    [2, 0, 1, 1, 2],
    [1, 0, 0, 2, 4],
])
_Y_TRAIN = np.array([0, 0, 1, 1, 1, 0, 1, 1])

_ML_MODEL = LogisticRegression()
_ML_MODEL.fit(_X_TRAIN, _Y_TRAIN)

SUSPICIOUS_KEYWORDS = [
    "kyc", "verify", "urgent", "refund", "lottery", "bank-login",
    "sbi-update", "prize", "support-desk", "secure-pay", "account-block"
]


def evaluate_risk(
    indicator: str,
    ind_type: str,
    history_records: list,
    report_count: int,
    historical_threats: list | None = None,
    live_intel: dict | None = None,
) -> dict:
    historical_threats = historical_threats or []
    reasons = []
    kw_hits = [kw for kw in SUSPICIOUS_KEYWORDS if kw in indicator]
    if kw_hits:
        reasons.append(f"Contains high-risk keywords: {', '.join(kw_hits)}")

    long_ind = 1 if len(indicator) > 25 else 0
    if long_ind:
        reasons.append("Unusually long indicator string")

    has_digits_in_domain = 1 if (ind_type in ("url", "domain") and sum(c.isdigit() for c in indicator) >= 3) else 0
    if has_digits_in_domain:
        reasons.append("Domain contains multiple numeric characters")

    official_matches = [r for r in history_records if r.is_official_directory]
    flagged_matches = [r for r in history_records if r.status == "flagged"]
    threat_report_sum = sum(getattr(t, "report_count", 1) for t in historical_threats)
    combined_flagged_count = len(flagged_matches) + len(historical_threats)
    combined_report_count = report_count + threat_report_sum

    if official_matches:
        reasons.append("Matched in curated Official Bank/Business Contact Directory")
    if flagged_matches:
        reasons.append(f"Matched {len(flagged_matches)} historical threat intelligence record(s)")
    for t in historical_threats:
        brand_note = f" impersonating {t.impersonated_brand}" if getattr(t, "impersonated_brand", None) else ""
        reasons.append(
            f"Threat DB match: {t.category} ({t.severity.upper()}){brand_note} — {t.report_count} report(s) via {t.source}"
        )
    if report_count > 0:
        reasons.append(f"Linked to {report_count} community report(s)")

    # --- Live Threat Intel Signals ---
    live_flagged = False
    live_score_floor = 0
    if live_intel:
        reasons.append(live_intel["summary"])
        provider = live_intel.get("provider")
        if provider == "VirusTotal":
            malicious = live_intel.get("malicious", 0)
            suspicious = live_intel.get("suspicious", 0)
            if malicious >= 3:
                live_flagged = True
                live_score_floor = max(live_score_floor, 85)
                combined_flagged_count += malicious
            elif malicious > 0 or suspicious >= 2:
                live_flagged = True
                live_score_floor = max(live_score_floor, 55)
                combined_flagged_count += 1
        elif provider == "Veriphone":
            phone_type = (live_intel.get("phone_type") or "").lower()
            valid = live_intel.get("valid", True)
            if not valid:
                live_flagged = True
                live_score_floor = max(live_score_floor, 45)
            elif "voip" in phone_type:
                live_flagged = True
                live_score_floor = max(live_score_floor, 40)

    features = np.array([[len(kw_hits), long_ind, has_digits_in_domain, combined_flagged_count, combined_report_count]])
    ml_prob = float(_ML_MODEL.predict_proba(features)[0][1])

    # Transparent rule adjustment
    score = int(round(ml_prob * 100))
    if official_matches and not flagged_matches and not historical_threats and not live_flagged:
        score = min(score, 15)
    elif historical_threats:
        has_critical = any((getattr(t, "severity", "") or "").lower() == "critical" for t in historical_threats)
        score = max(score, 85 if has_critical else 72)
    elif flagged_matches or report_count >= 2:
        score = max(score, 72)

    if live_score_floor > 0:
        score = max(score, live_score_floor)

    if score >= 70:
        band = "HIGH"
    elif score >= 35:
        band = "MEDIUM"
    else:
        band = "LOW"

    confidence = (
        "HIGH"
        if (
            official_matches
            or len(flagged_matches) >= 2
            or len(historical_threats) >= 1
            or report_count >= 2
            or (live_intel and live_intel.get("found"))
        )
        else "LOW"
    )
    if not reasons:
        reasons.append("No negative signals found in currently available records.")

    return {
        "indicator": indicator,
        "indicator_type": ind_type,
        "risk_score": score,
        "risk_band": band,
        "ml_probability": round(ml_prob, 3),
        "confidence": confidence,
        "reasons": reasons,
        "uncertainty_notice": (
            "Absence of a match is not proof that an indicator is safe. "
            "Outputs are decision-support signals, not proof of wrongdoing."
        ),
    }


# --- 3. Graph Builder (NetworkX) ---
def build_indicator_graph(
    indicator: str,
    history_records: list,
    cases: list,
    report_count: int,
    historical_threats: list | None = None,
    live_intel: dict | None = None,
) -> dict:
    historical_threats = historical_threats or []
    G = nx.Graph()
    G.add_node(indicator, label=indicator, type="Indicator")

    for rec in history_records:
        src_node = f"source:{rec.source_name}"
        G.add_node(src_node, label=rec.source_name, type="Source")
        G.add_edge(indicator, src_node, relation=rec.status, timestamp=rec.observed_at.isoformat())

    for t in historical_threats:
        src_node = f"threat_source:{t.source}"
        G.add_node(src_node, label=t.source, type="Source")
        G.add_edge(
            indicator,
            src_node,
            relation=f"flagged:{t.category}",
            timestamp=(t.last_seen or t.first_seen or datetime.utcnow()).isoformat(),
        )
        if getattr(t, "impersonated_brand", None):
            brand_node = f"brand:{t.impersonated_brand}"
            G.add_node(brand_node, label=t.impersonated_brand, type="Brand")
            G.add_edge(
                indicator,
                brand_node,
                relation="impersonates",
                timestamp=(t.last_seen or t.first_seen or datetime.utcnow()).isoformat(),
            )

    if live_intel and live_intel.get("found"):
        provider = live_intel.get("provider", "Live Threat API")
        live_node = f"live:{provider}"
        G.add_node(live_node, label=f"{provider} (Live)", type="Source")
        if provider == "VirusTotal":
            mal = live_intel.get("malicious", 0)
            relation = f"vt_malicious:{mal}" if mal > 0 else "vt_clean"
        elif provider == "Veriphone":
            carrier = live_intel.get("carrier", "Unknown")
            phone_type = live_intel.get("phone_type", "unknown")
            valid_label = "valid" if live_intel.get("valid") else "invalid"
            relation = f"{valid_label}:{phone_type}"
            if carrier and carrier != "Unknown":
                carrier_node = f"carrier:{carrier}"
                G.add_node(carrier_node, label=carrier, type="Carrier")
                G.add_edge(
                    indicator,
                    carrier_node,
                    relation="served_by",
                    timestamp=datetime.utcnow().isoformat(),
                )
        else:
            relation = "checked"
        G.add_edge(
            indicator,
            live_node,
            relation=relation,
            timestamp=datetime.utcnow().isoformat(),
        )

    for case in cases:
        case_node = f"case:{case.id}"
        G.add_node(case_node, label=f"Case #{case.id}: {case.title}", type="Case")
        G.add_edge(indicator, case_node, relation="investigated_in", timestamp=case.created_at.isoformat())
        for other in [x.strip() for x in case.linked_indicators.split(",") if x.strip()]:
            if other != indicator:
                G.add_node(other, label=other, type="Indicator")
                G.add_edge(case_node, other, relation="linked_indicator", timestamp=case.created_at.isoformat())

    if report_count > 0:
        rep_node = f"reports:{indicator}"
        G.add_node(rep_node, label=f"Community Reports ({report_count})", type="Report")
        G.add_edge(indicator, rep_node, relation="reported_by_community", timestamp=datetime.utcnow().isoformat())

    nodes = [{"id": n, **data} for n, data in G.nodes(data=True)]
    edges = [{"source": u, "target": v, **data} for u, v, data in G.edges(data=True)]
    return {
        "nodes": nodes,
        "edges": edges,
        "note": "Graph connections represent documented leads, not proof of common ownership or guilt."
    }


# --- 4. SHA-256 Evidence Hashing & PDF Export (ReportLab) ---
def compute_sha256(content: bytes) -> str:
    return hashlib.sha256(content).hexdigest()


def generate_case_pdf(case, evidences: list) -> bytes:
    buffer = io.BytesIO()
    c = canvas.Canvas(buffer, pagesize=letter)
    y = 750

    c.setFont("Helvetica-Bold", 16)
    c.drawString(50, y, f"ScamGraph Investigation Case Report #{case.id}")
    y -= 25

    c.setFont("Helvetica", 11)
    c.drawString(50, y, f"Title: {case.title}")
    y -= 18
    c.drawString(50, y, f"Status: {case.status.upper()}  |  Created: {case.created_at.strftime('%Y-%m-%d %H:%M UTC')}")
    y -= 18
    c.drawString(50, y, f"Linked Indicators: {case.linked_indicators or 'None'}")
    y -= 28

    c.setFont("Helvetica-Bold", 12)
    c.drawString(50, y, "Investigator Notes:")
    y -= 18
    c.setFont("Helvetica", 10)
    for line in (case.notes or "No notes recorded.").splitlines():
        c.drawString(60, y, line[:95])
        y -= 14

    y -= 14
    c.setFont("Helvetica-Bold", 12)
    c.drawString(50, y, "Preserved Evidence (SHA-256 Integrity Hashes):")
    y -= 18
    c.setFont("Helvetica", 9)
    if not evidences:
        c.drawString(60, y, "No evidence attached.")
        y -= 14
    else:
        for ev in evidences:
            c.drawString(60, y, f"- {ev.filename} | {ev.description}")
            y -= 12
            c.drawString(70, y, f"SHA-256: {ev.sha256_hash}")
            y -= 16

    y -= 20
    c.setFont("Helvetica-Oblique", 8)
    c.drawString(50, max(y, 50), "Disclaimer: ScamGraph outputs are decision-support intelligence and do not establish legal guilt.")
    c.showPage()
    c.save()
    buffer.seek(0)
    return buffer.read()