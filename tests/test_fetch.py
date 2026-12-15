import threading
from http.server import BaseHTTPRequestHandler, ThreadingHTTPServer

import pytest

from local_agent_tools.fetch import FetchError, check_url, fetch_text, html_to_text, truncate

HTML = """<!doctype html><html><head><title>Hello Page</title><style>p{color:red}</style>
<script>alert('x')</script></head><body><nav>MENU</nav><main><h1>Heading</h1>
<p>First   paragraph.</p><p>Second one.</p></main><footer>FOOT</footer></body></html>"""


def test_html_to_text_strips_noise():
    text = html_to_text(HTML)
    assert text.startswith("# Hello Page")
    assert "Heading" in text and "First paragraph." in text and "Second one." in text
    for junk in ("alert", "MENU", "FOOT", "color:red"):
        assert junk not in text


def test_truncate():
    assert truncate("abc", 10) == "abc"
    out = truncate("x" * 50, 20)
    assert out.startswith("x" * 20) and "truncated: 30" in out


@pytest.mark.parametrize("url", [
    "ftp://example.com/x", "file:///etc/passwd", "javascript:alert(1)", "http://127.0.0.1:8080/",
    "http://localhost/", "http://192.168.1.1/", "http://10.0.0.5/", "http://169.254.169.254/latest/meta-data/",
    "http://[::1]/", "http:///nohost", "http://100.64.0.1/", "http://100.100.100.100/",
    "http://[::ffff:127.0.0.1]/", "http://[::ffff:100.64.0.1]/",
])
def test_check_url_blocks(url):
    with pytest.raises(FetchError):
        check_url(url, allow_private=False)


def test_check_url_allows_public_ip_and_override():
    assert check_url("https://93.184.216.34/", allow_private=False)
    assert check_url("http://127.0.0.1:1/", allow_private=True)


class _Handler(BaseHTTPRequestHandler):
    def log_message(self, *a):
        pass

    def do_GET(self):
        if self.path == "/redirect":
            self.send_response(302)
            self.send_header("Location", "http://169.254.169.254/")
            self.end_headers()
        elif self.path == "/bin":
            self.send_response(200)
            self.send_header("Content-Type", "application/octet-stream")
            self.end_headers()
            self.wfile.write(b"\x00\x01")
        elif self.path == "/404":
            self.send_response(404)
            self.end_headers()
        else:
            body = HTML.encode()
            self.send_response(200)
            self.send_header("Content-Type", "text/html; charset=utf-8")
            self.send_header("Content-Length", str(len(body)))
            self.end_headers()
            self.wfile.write(body)


@pytest.fixture()
def server():
    httpd = ThreadingHTTPServer(("127.0.0.1", 0), _Handler)
    threading.Thread(target=httpd.serve_forever, daemon=True).start()
    yield f"http://127.0.0.1:{httpd.server_address[1]}"
    httpd.shutdown()
    httpd.server_close()


def test_fetch_local_blocked_by_default(server):
    with pytest.raises(FetchError, match="private"):
        fetch_text(server + "/", allow_private=False)


def test_fetch_local_when_allowed(server):
    text = fetch_text(server + "/", allow_private=True)
    assert "Heading" in text and "alert" not in text


def test_fetch_errors(server):
    with pytest.raises(FetchError, match="404"):
        fetch_text(server + "/404", allow_private=True)
    with pytest.raises(FetchError, match="content type"):
        fetch_text(server + "/bin", allow_private=True)


def test_redirect_to_private_is_blocked(server, monkeypatch):
    """The first hop (our local test server) is let through; the redirect target must still be validated."""
    from local_agent_tools import fetch as fetch_mod

    real = fetch_mod.check_url

    def selective(url, allow_private=None, resolve=True):
        if url.startswith(server):
            return url
        return real(url, allow_private=False, resolve=resolve)

    monkeypatch.setattr(fetch_mod, "check_url", selective)
    with pytest.raises(FetchError, match="private"):
        fetch_mod.fetch_text(server + "/redirect")


def test_fake_ip_dns_answers_are_not_treated_as_lan(monkeypatch):
    import socket

    from local_agent_tools import fetch as fetch_mod

    def fake_getaddrinfo(host, port, *a, **k):
        return [(socket.AF_INET, socket.SOCK_STREAM, 6, "", (addr, 0)) for addr in FAKE[host]]

    FAKE = {"proxied.example": ["198.18.0.7"], "evil.example": ["10.1.2.3"]}
    monkeypatch.setattr(fetch_mod.socket, "getaddrinfo", fake_getaddrinfo)
    assert fetch_mod.check_url("https://proxied.example/x", allow_private=False)
    with pytest.raises(FetchError):
        fetch_mod.check_url("https://evil.example/x", allow_private=False)
    with pytest.raises(FetchError):  # a literal IP in that range is still refused
        fetch_mod.check_url("http://198.18.0.7/", allow_private=False)
