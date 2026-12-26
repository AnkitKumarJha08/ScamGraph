import sys
from pathlib import Path
from datetime import datetime, timezone
from urllib.parse import urlparse
import requests

BACKEND_DIR = Path(__file__).resolve().parent.parent
if str(BACKEND_DIR) not in sys.path:
    sys.path.insert(0, str(BACKEND_DIR))

from app.database.session import SessionLocal
from app.models.threat import HistoricalThreat

FEEDS = [
    ("OpenPhish", "https://openphish.com/feed.txt"),
    ("Phishunt", "https://phishunt.io/feed.txt"),
    ("Phishing.Database (Active)", "https://phish.co.za/latest/phishing-domains-ACTIVE.txt"),
    ("Phishing Army", "https://phishing.army/download/phishing_army_blocklist.txt"),
    ("CERT.pl", "https://hole.cert.pl/domains/v2/domains.txt"),
]

TARGET_COUNT = 100_000
BATCH_SIZE = 5_000


def extract_domain(line: str) -> str:
    line = line.strip().lower()
    if not line or line.startswith("#"):
        return ""
    if "://" in line:
        host = urlparse(line).netloc.split(":")[0]
    else:
        host = line.split("/")[0].split(":")[0]
    return host.lstrip("www.") if host.startswith("www.") else host


def seed_100k_domains(target_count: int = TARGET_COUNT):
    db = SessionLocal()
    now = datetime.now(timezone.utc).replace(tzinfo=None)

    try:
        print("Loading existing domains from database...")
        existing = {
            row[0]
            for row in db.query(HistoricalThreat.indicator_value).all()
        }
        print(f"Already in DB: {len(existing):,} domains.")

        to_insert = []
        total_inserted = 0

        for source_name, url in FEEDS:
            if total_inserted + len(to_insert) >= target_count:
                break

            print(f"Fetching {source_name}...")
            try:
                with requests.get(url, stream=True, timeout=60) as resp:
                    resp.raise_for_status()
                    for raw_line in resp.iter_lines(decode_unicode=True):
                        if not raw_line:
                            continue
                        domain = extract_domain(raw_line)
                        if not domain or "." not in domain or len(domain) > 250:
                            continue
                        if domain in existing:
                            continue

                        existing.add(domain)
                        to_insert.append(
                            {
                                "indicator_value": domain,
                                "indicator_type": "domain",
                                "source": source_name,
                                "category": "Phishing",
                                "severity": "high",
                                "description": f"Known phishing/scam domain listed in {source_name}.",
                                "report_count": 1,
                                "first_seen": now,
                                "last_seen": now,
                            }
                        )

                        if len(to_insert) >= BATCH_SIZE:
                            db.bulk_insert_mappings(HistoricalThreat, to_insert)
                            db.commit()
                            total_inserted += len(to_insert)
                            print(f"Inserted {total_inserted:,} / {target_count:,} domains...")
                            to_insert.clear()

                        if total_inserted >= target_count:
                            break
            except Exception as exc:
                print(f"Warning: skipped {source_name} due to error: {exc}")

        if to_insert:
            remaining = target_count - total_inserted
            chunk = to_insert[:remaining]
            if chunk:
                db.bulk_insert_mappings(HistoricalThreat, chunk)
                db.commit()
                total_inserted += len(chunk)

        final_count = db.query(HistoricalThreat).count()
        print(f"\nDone! Inserted {total_inserted:,} new domains. Total in HistoricalThreat: {final_count:,}")

        # Print 5 sample domains you can immediately test in the Verify tab
        samples = db.query(HistoricalThreat.indicator_value).limit(5).all()
        print("\nTest any of these in your Verify tab:")
        for (s,) in samples:
            print(f"  - {s}")
    finally:
        db.close()


if __name__ == "__main__":
    seed_100k_domains(TARGET_COUNT)