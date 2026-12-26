import sys
from pathlib import Path
from datetime import datetime, timezone
from urllib.parse import urlparse
import requests

# Allow running from backend/ or backend/scripts/
BACKEND_DIR = Path(__file__).resolve().parent.parent
if str(BACKEND_DIR) not in sys.path:
    sys.path.insert(0, str(BACKEND_DIR))

from app.database.session import SessionLocal
from app.models.threat import HistoricalThreat

FEEDS = [
    "https://openphish.com/feed.txt",
    "https://raw.githubusercontent.com/Phishing-Database/Phishing.Database/master/phishing-domains-ACTIVE.txt",
]


def extract_domain(line: str) -> str:
    line = line.strip().lower()
    if not line or line.startswith("#"):
        return ""
    if "://" in line:
        return urlparse(line).netloc.split(":")[0]
    return line.split("/")[0].split(":")[0]


def seed_domains(target_count: int = 1000):
    domains = []
    seen = set()

    for url in FEEDS:
        if len(domains) >= target_count:
            break
        try:
            resp = requests.get(url, timeout=20)
            resp.raise_for_status()
            for line in resp.text.splitlines():
                d = extract_domain(line)
                if d and "." in d and d not in seen:
                    seen.add(d)
                    domains.append(d)
                if len(domains) >= target_count:
                    break
        except Exception as exc:
            print(f"Warning: failed to fetch {url}: {exc}")

    db = SessionLocal()
    now = datetime.now(timezone.utc).replace(tzinfo=None)
    inserted = 0

    try:
        existing = {
            row[0]
            for row in db.query(HistoricalThreat.indicator_value).all()
        }

        for domain in domains:
            if domain not in existing:
                db.add(
                    HistoricalThreat(
                        indicator_value=domain,
                        indicator_type="domain",
                        source="OpenPhish / Phishing.Database",
                        category="Phishing",
                        severity="high",
                        description="Active phishing/scam domain from open threat-intelligence feed.",
                        report_count=1,
                        first_seen=now,
                        last_seen=now,
                    )
                )
                existing.add(domain)
                inserted += 1

        db.commit()
        print(f"Done! Inserted {inserted} real active scam domains (total fetched: {len(domains)}).")
    finally:
        db.close()


if __name__ == "__main__":
    seed_domains(1000)