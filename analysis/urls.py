"""URL canonicalisation (T-013 step 1). Counts and new/dropped URL lists use the canonical form."""
from __future__ import annotations

from urllib.parse import parse_qsl, unquote, urlencode, urlsplit, urlunsplit

TRACKING_PREFIXES = ("utm_",)
TRACKING_KEYS = {
    "gclid", "fbclid", "yclid", "msclkid", "srsltid", "ref", "ref_src", "source", "spm",
    "_ga", "mc_cid", "mc_eid", "igshid", "si",
}
GOOGLE_HOSTS = ("google.", "www.google.")


def _unwrap_google(parts) -> str | None:
    host = parts.netloc.lower()
    if any(host.startswith(h) for h in GOOGLE_HOSTS) and parts.path == "/url":
        q = dict(parse_qsl(parts.query))
        target = q.get("q") or q.get("url")
        if target and target.startswith(("http://", "https://")):
            return target
    return None


def unwrap_redirect(url: str) -> str:
    """Follow Google /url?q= wrappers without changing anything else."""
    for _ in range(3):
        inner = _unwrap_google(urlsplit(url))
        if not inner:
            break
        url = unquote(inner) if "%3A%2F%2F" in inner else inner
    return url


def canonicalize(url: str) -> str:
    """Return a stable form of a cited URL.

    - unwraps Google /url?q= redirects
    - lower-cases scheme and host, drops "www." and default ports
    - removes the fragment (including #:~:text= highlights)
    - removes tracking parameters (utm_*, gclid, ...) and sorts the rest
    - removes a trailing slash except on the root path
    """
    if not url:
        return ""
    url = url.strip()
    for _ in range(3):
        parts = urlsplit(url)
        inner = _unwrap_google(parts)
        if not inner:
            break
        url = unquote(inner) if "%3A%2F%2F" in inner else inner
    parts = urlsplit(url)
    if parts.scheme not in ("http", "https"):
        return url
    host = (parts.hostname or "").lower()
    if host.startswith("www."):
        host = host[4:]
    try:
        port = parts.port
    except ValueError:  # malformed port: keep the raw URL (review finding 5)
        return url
    netloc = host if port in (None, 80, 443) else f"{host}:{port}"
    query = [
        (k, v)
        for k, v in parse_qsl(parts.query, keep_blank_values=True)
        if not k.lower().startswith(TRACKING_PREFIXES) and k.lower() not in TRACKING_KEYS
    ]
    query.sort()
    path = parts.path or "/"
    if len(path) > 1 and path.endswith("/"):
        path = path.rstrip("/")
    return urlunsplit(("https", netloc, path, urlencode(query), ""))


def domain_of(url: str) -> str:
    try:
        host = (urlsplit(url).hostname or "").lower()
    except ValueError:
        return ""
    return host[4:] if host.startswith("www.") else host


def registrable_matches(domain: str, known: str) -> bool:
    """True if domain equals known or is a subdomain of it."""
    return domain == known or domain.endswith("." + known)
