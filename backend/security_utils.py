import ipaddress
import re
import socket
from urllib.parse import urlparse, urlunparse
import phonenumbers


def normalize_domain(raw: str) -> str:
    value = raw.strip().lower()
    if "://" in value:
        parsed = urlparse(value)
        host = parsed.hostname or ""
    else:
        host = value.split("/")[0].split(":")[0]
    host = host.strip(".")
    if not host or "." not in host:
        raise ValueError("Invalid domain format")
    return host


def normalize_url(raw: str) -> tuple[str, str]:
    """Returns (normalized_url, normalized_host)."""
    value = raw.strip()
    if "://" not in value:
        value = f"https://{value}"
    parsed = urlparse(value)
    scheme = parsed.scheme.lower()
    if scheme not in ("http", "https"):
        raise ValueError("Only http and https URLs are allowed")
    host = (parsed.hostname or "").lower().strip(".")
    if not host:
        raise ValueError("URL is missing a valid hostname")

    port = parsed.port
    if (scheme == "http" and port == 80) or (scheme == "https" and port == 443):
        port = None
    netloc = f"{host}:{port}" if port else host
    path = parsed.path or "/"
    normalized = urlunparse((scheme, netloc, path, "", parsed.query, ""))
    return normalized, host


def normalize_phone(raw: str, default_region: str = "IN") -> str:
    cleaned = re.sub(r"[\s\-()]", "", raw.strip())
    if not cleaned:
        raise ValueError("Phone number is empty")
    try:
        parsed = phonenumbers.parse(cleaned, default_region)
        if not phonenumbers.is_possible_number(parsed):
            raise ValueError("Phone number is not a valid possible number")
        return phonenumbers.format_number(parsed, phonenumbers.PhoneNumberFormat.E164)
    except phonenumbers.NumberParseException as exc:
        raise ValueError(f"Invalid phone number: {exc}") from exc


def assert_ssrf_safe(host: str) -> None:
    """Blocks loopback, private, link-local, multicast, and reserved IP targets."""
    if host in ("localhost", "127.0.0.1", "::1", "0.0.0.0") or host.endswith(".local"):
        raise ValueError("Blocked unsafe internal or local target")

    try:
        addr_info = socket.getaddrinfo(host, None)
    except socket.gaierror:
        return

    for entry in addr_info:
        ip_str = entry[4][0]
        ip_obj = ipaddress.ip_address(ip_str)
        if (
            ip_obj.is_private
            or ip_obj.is_loopback
            or ip_obj.is_link_local
            or ip_obj.is_multicast
            or ip_obj.is_reserved
            or ip_obj.is_unspecified
        ):
            raise ValueError(f"Blocked SSRF target resolving to restricted IP: {ip_str}")


def normalize_indicator(indicator_type: str, raw_value: str) -> tuple[str, str]:
    """Returns (normalized_value, display_value)."""
    itype = indicator_type.strip().lower()
    if itype == "url":
        norm_url, host = normalize_url(raw_value)
        assert_ssrf_safe(host)
        return norm_url, raw_value.strip()
    if itype == "domain":
        host = normalize_domain(raw_value)
        assert_ssrf_safe(host)
        return host, raw_value.strip()
    if itype == "phone":
        norm_phone = normalize_phone(raw_value)
        return norm_phone, raw_value.strip()
    raise ValueError("indicator_type must be one of: url, domain, phone")