import os
import requests
from dotenv import load_dotenv

load_dotenv()


def check_domain_virustotal(domain: str) -> dict | None:
    """Query VirusTotal API v3 for real-time domain reputation across security vendors."""
    api_key = os.getenv("VIRUSTOTAL_API_KEY", "").strip()
    if not api_key:
        return None

    url = f"https://www.virustotal.com/api/v3/domains/{domain}"
    headers = {"x-apikey": api_key}

    try:
        resp = requests.get(url, headers=headers, timeout=15)
        if resp.status_code == 404:
            return {
                "provider": "VirusTotal",
                "found": False,
                "malicious": 0,
                "suspicious": 0,
                "harmless": 0,
                "undetected": 0,
                "total_engines": 0,
                "reputation": 0,
                "categories": {},
                "summary": "Domain not yet indexed in VirusTotal.",
            }
        resp.raise_for_status()
        data = resp.json().get("data", {}).get("attributes", {})
        stats = data.get("last_analysis_stats", {})
        malicious = stats.get("malicious", 0)
        suspicious = stats.get("suspicious", 0)
        harmless = stats.get("harmless", 0)
        undetected = stats.get("undetected", 0)
        total = malicious + suspicious + harmless + undetected

        return {
            "provider": "VirusTotal",
            "found": True,
            "malicious": malicious,
            "suspicious": suspicious,
            "harmless": harmless,
            "undetected": undetected,
            "total_engines": total,
            "reputation": data.get("reputation", 0),
            "categories": data.get("categories", {}),
            "summary": (
                f"VirusTotal live scan: {malicious} malicious, {suspicious} suspicious, "
                f"{harmless} harmless out of {total} security vendors."
            ),
        }
    except Exception as exc:
        print(f"[VIRUSTOTAL ERROR] {domain}: {exc}")
        return None


def check_phone_veriphone(phone_number: str) -> dict | None:
    """Query Veriphone API v3 for real-time phone validity, carrier, line type, and region."""
    api_key = os.getenv("VERIPHONE_API_KEY", "").strip()
    if not api_key:
        return None

    url = "https://api.veriphone.io/v3/verify"
    headers = {"Authorization": f"Bearer {api_key}"}
    params = {"phone": phone_number.strip()}

    try:
        resp = requests.get(url, headers=headers, params=params, timeout=15)
        resp.raise_for_status()
        data = resp.json()
        if data.get("status") != "success":
            print(f"[VERIPHONE ERROR] {phone_number}: {data}")
            return None

        valid = bool(data.get("phone_valid", False))
        phone_type = data.get("phone_type") or "unknown"
        carrier = data.get("carrier") or "Unknown"
        country = data.get("country") or "Unknown"
        region = data.get("phone_region") or country

        return {
            "provider": "Veriphone",
            "found": True,
            "valid": valid,
            "phone_type": phone_type,
            "carrier": carrier,
            "country": country,
            "region": region,
            "summary": (
                f"Veriphone live lookup: {'Valid' if valid else 'Invalid'} | "
                f"Carrier: {carrier} | Type: {phone_type} | Region: {region}"
            ),
        }
    except Exception as exc:
        print(f"[VERIPHONE ERROR] {phone_number}: {exc}")
        return None