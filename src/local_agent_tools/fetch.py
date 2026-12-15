"""Fetch a URL and convert it to readable plain text."""

from __future__ import annotations

import ipaddress
import os
import re
import socket
from typing import Optional
from urllib.parse import urlparse

import httpx
from bs4 import BeautifulSoup

DEFAULT_MAX_CHARS = 8000
MAX_DOWNLOAD_BYTES = 2_000_000
USER_AGENT = "local-agent-tools-mcp/0.1 (+https://github.com/shapenlone/local-agent-tools-mcp)"


# Proxy tools in "fake-IP" mode (Clash, sing-box, ...) answer DNS with addresses from this benchmark
# range and resolve the real host remotely, so a *hostname* resolving into it is not a LAN target.
_FAKE_IP_NET = ipaddress.ip_network("198.18.0.0/15")

# Carrier-grade NAT / shared address space (RFC 6598). Python does not flag it as private, but it is
# where Tailscale and many ISP/home-lab setups put internal hosts (e.g. 100.100.100.100), so block it too.
_SHARED_NET = ipaddress.ip_network("100.64.0.0/10")


class FetchError(ValueError):
    pass


def _allow_private() -> bool:
    return os.environ.get("LAT_ALLOW_PRIVATE", "").lower() in ("1", "true", "yes")


def check_url(url: str, allow_private: Optional[bool] = None, resolve: bool = True) -> str:
    """Validate a URL. Only http(s) is allowed; private/loopback targets are blocked unless allowed.

    Blocking private addresses stops a model (or a prompt injection in a page it read)
    from using this tool to reach services on your LAN or localhost.
    """
    parsed = urlparse(url.strip())
    if parsed.scheme not in ("http", "https"):
        raise FetchError("only http:// and https:// URLs are allowed")
    host = parsed.hostname
    if not host:
        raise FetchError("URL has no host")
    if allow_private is None:
        allow_private = _allow_private()
    if allow_private:
        return parsed.geturl()
    try:
        infos = [ipaddress.ip_address(host)]
    except ValueError:
        if not resolve:
            return parsed.geturl()
        try:
            infos = [ipaddress.ip_address(ai[4][0]) for ai in socket.getaddrinfo(host, None)]
        except (socket.gaierror, ValueError):
            raise FetchError(f"cannot resolve host: {host}")
        infos = [ip for ip in infos if ip not in _FAKE_IP_NET]  # see _FAKE_IP_NET
    for ip in infos:
        if ip.version == 6 and ip.ipv4_mapped:
            ip = ip.ipv4_mapped  # judge ::ffff:a.b.c.d by its IPv4 address
        if (ip.is_private or ip.is_loopback or ip.is_link_local or ip.is_reserved or ip.is_multicast
                or ip.is_unspecified or ip in _SHARED_NET):
            raise FetchError("refusing to fetch private/local addresses (set LAT_ALLOW_PRIVATE=1 to allow)")
    return parsed.geturl()


def html_to_text(html: str) -> str:
    """Strip scripts/styles/navigation and return readable text with a title line."""
    soup = BeautifulSoup(html, "html.parser")
    title = soup.title.get_text(strip=True) if soup.title else ""
    for tag in soup(["script", "style", "noscript", "template", "svg", "iframe", "nav", "footer", "header", "form"]):
        tag.decompose()
    root = soup.find("main") or soup.find("article") or soup.body or soup
    text = root.get_text("\n")
    lines = [re.sub(r"[ \t\u00a0]+", " ", ln).strip() for ln in text.splitlines()]
    cleaned = re.sub(r"\n{3,}", "\n\n", "\n".join(lines)).strip()
    return f"# {title}\n\n{cleaned}" if title else cleaned


def truncate(text: str, max_chars: int) -> str:
    if len(text) <= max_chars:
        return text
    return text[:max_chars].rstrip() + f"\n\n[truncated: {len(text) - max_chars} more characters]"


def fetch_text(url: str, max_chars: int = DEFAULT_MAX_CHARS, timeout: float = 20.0,
               allow_private: Optional[bool] = None) -> str:
    max_chars = max(200, min(int(max_chars), 100_000))
    safe_url = check_url(url, allow_private)
    try:
        with httpx.Client(follow_redirects=False, timeout=timeout, headers={"User-Agent": USER_AGENT}) as client:
            current = safe_url
            for _ in range(5):  # follow redirects manually so every hop is re-validated
                with client.stream("GET", current) as resp:
                    if resp.is_redirect and resp.headers.get("location"):
                        current = check_url(str(httpx.URL(current).join(resp.headers["location"])), allow_private)
                        continue
                    if resp.status_code >= 400:
                        raise FetchError(f"HTTP {resp.status_code} for {current}")
                    body = b""
                    for chunk in resp.iter_bytes():
                        body += chunk
                        if len(body) >= MAX_DOWNLOAD_BYTES:
                            break
                    ctype = resp.headers.get("content-type", "").lower()
                    encoding = resp.encoding or "utf-8"
                    break
            else:
                raise FetchError("too many redirects")
    except httpx.HTTPError as exc:
        raise FetchError(f"request failed: {type(exc).__name__}: {exc}")
    if ctype and not any(t in ctype for t in ("html", "text", "xml", "json")):
        raise FetchError(f"unsupported content type: {ctype}")
    text = body.decode(encoding, errors="replace")
    if "html" in ctype or text.lstrip()[:15].lower().startswith(("<!doctype", "<html")):
        text = html_to_text(text)
    return truncate(text, max_chars)
