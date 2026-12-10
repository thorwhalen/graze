"""fetch_media: share link resolved, guarded fetch, bytes checked (against a local server)."""

import http.server
import io
import threading
from urllib.parse import urlsplit

import pytest

from graze import ResolvedShareLink, ShareLinkKind
from graze.content_kind import ContentKindMismatch
from graze.media import FETCH_MEDIA_ERRORS, fetch_media
from graze.guarded import FetchLimitExceeded, HTTPStatusError, UnsafeTarget
from graze.share_links import ShareLinkResolutionError

MP3 = b"ID3\x04\x00\x00\x00\x00\x00\x00" + b"\x00" * 600
M4A = b"\x00\x00\x00\x18ftypM4A \x00\x00\x00\x00" + b"\x00" * 600
PNG = b"\x89PNG\r\n\x1a\n" + b"\x00" * 600
ROUTES = {
    "/memo.mp3": (200, MP3, [("Content-Type", "audio/mpeg")]),
    "/dl": (
        200,
        M4A,
        [
            (
                "Content-Disposition",
                "attachment; filename*=UTF-8''New%20Recording%203.m4a",
            )
        ],
    ),
    "/page": (
        200,
        b"<!doctype html><html><body>Sign in</body></html>",
        [("Content-Type", "text/html")],
    ),
    "/zip": (200, b"PK\x03\x04" + b"\x00" * 600, []),
    "/picture": (200, PNG, [("Content-Type", "image/png")]),
    "/big": (200, MP3 + b"\x01" * 300_000, [("Content-Type", "audio/mpeg")]),
    "/unsized": (200, MP3 + b"\x01" * 300_000, [("X-No-Length", "1")]),
    "/private": (403, b"no", []),
    "/empty": (200, b"", [("Content-Type", "audio/mpeg")]),
    "/text-error": (200, b"Not found, sorry", [("Content-Type", "text/plain")]),
    "/bare-tags": (
        200,
        b"<h1>Not found</h1>",
        [("Content-Type", "text/html; charset=utf-8")],
    ),
    "/evil-name": (
        200,
        MP3,
        [
            (
                "Content-Disposition",
                "attachment; filename*=UTF-8''..%2F%00a%0A%E2%80%AEpm3.exe",
            )
        ],
    ),
}


class _Handler(http.server.BaseHTTPRequestHandler):
    def log_message(self, *args):
        pass

    def do_GET(self):
        status, body, headers = ROUTES.get(urlsplit(self.path).path, (404, b"", []))
        self.send_response(status)
        for name, value in headers:
            self.send_header(name, value)
        if ("X-No-Length", "1") not in headers:
            self.send_header("Content-Length", str(len(body)))
        self.end_headers()
        self.wfile.write(body)


@pytest.fixture(scope="module")
def base():
    httpd = http.server.ThreadingHTTPServer(("127.0.0.1", 0), _Handler)
    threading.Thread(target=httpd.serve_forever, daemon=True).start()
    yield f"http://127.0.0.1:{httpd.server_address[1]}"
    httpd.shutdown()


LOCAL = dict(is_allowed_address=lambda ip: True, allow_ports=None)


def _share_host(base):
    """A share provider whose links point at the local server, as Dropbox's dl=1 would."""

    def resolve(url):
        if url.startswith("https://share.test/"):
            return ResolvedShareLink(
                url=url,
                provider="testshare",
                kind=ShareLinkKind.FILE,
                direct_url=base + urlsplit(url).path,
                download_endpoint=True,
            )

    return {"testshare": resolve}


def test_a_plain_audio_link(base):
    media = fetch_media(f" {base}/memo.mp3 ", expect_kind="audio", **LOCAL)
    assert (media.data, media.filename, media.content_type, media.provider) == (
        MP3,
        "memo.mp3",
        "audio/mpeg",
        "http",
    )


def test_a_share_link_takes_the_attachment_name(base):
    media = fetch_media(
        "https://share.test/dl",
        expect_kind="audio",
        resolvers=_share_host(base),
        **LOCAL,
    )
    assert media.filename == "New Recording 3.m4a"
    assert media.provider == "testshare" and media.size == len(M4A)


def test_the_share_hosts_own_page_is_refused(base):
    with pytest.raises(ContentKindMismatch, match="not shared publicly"):
        fetch_media("https://share.test/page", resolvers=_share_host(base), **LOCAL)


def test_a_plain_web_page_is_refused(base):
    with pytest.raises(ContentKindMismatch, match="HTML page"):
        fetch_media(f"{base}/page", **LOCAL)


def test_an_archive_is_refused(base):
    with pytest.raises(ContentKindMismatch, match="archive"):
        fetch_media(f"{base}/zip", expect_kind="audio", **LOCAL)


def test_another_kind_is_refused(base):
    with pytest.raises(ContentKindMismatch):
        fetch_media(f"{base}/picture", expect_kind="audio", **LOCAL)


def test_a_private_share_link_says_so(base):
    with pytest.raises(ShareLinkResolutionError, match="not public"):
        fetch_media("https://share.test/private", resolvers=_share_host(base), **LOCAL)
    with pytest.raises(HTTPStatusError):  # a plain URL keeps the plain status error
        fetch_media(f"{base}/private", **LOCAL)


def test_folders_and_unknown_links_are_refused_before_any_fetch():
    with pytest.raises(ShareLinkResolutionError, match="folder"):
        fetch_media("https://www.dropbox.com/scl/fo/x9/y?rlkey=zz&dl=0")
    with pytest.raises(ShareLinkResolutionError, match="onedrive"):
        fetch_media("https://1drv.ms/u/s!AbCd")


def test_the_guard_still_holds():
    with pytest.raises(UnsafeTarget):
        fetch_media("http://169.254.169.254/latest/meta-data/")


def test_the_byte_budget_passes_through(base):
    with pytest.raises(FetchLimitExceeded):
        fetch_media(f"{base}/memo.mp3", max_bytes=100, **LOCAL)


def test_every_refusal_is_one_of_the_declared_errors(base):
    for url in (
        f"{base}/page",
        f"{base}/zip",
        f"{base}/private",
        "http://10.0.0.1/x.mp3",
    ):
        with pytest.raises(FETCH_MEDIA_ERRORS):
            fetch_media(url, **(LOCAL if url.startswith(base) else {}))


def test_empty_and_text_answers_are_refused(base):
    for path in ("/empty", "/text-error", "/bare-tags"):
        with pytest.raises(ContentKindMismatch):
            fetch_media(f"{base}{path}", expect_kind="audio", **LOCAL)


def test_a_hostile_file_name_is_cleaned(base):
    assert fetch_media(f"{base}/evil-name", **LOCAL).filename == "apm3.exe"


def test_messages_never_carry_the_links_secret(base):
    with pytest.raises(ShareLinkResolutionError) as caught:
        fetch_media("https://www.dropbox.com/scl/fo/x9/y?rlkey=SECRET&dl=0")
    assert "SECRET" not in str(caught.value) and "dropbox.com/scl/" in str(caught.value)


def test_a_malformed_link_is_a_declared_error():
    with pytest.raises(ShareLinkResolutionError):
        fetch_media("http://[::1")


def test_refuse_must_be_families_not_a_string(base):
    with pytest.raises(TypeError):
        fetch_media(f"{base}/memo.mp3", refuse="html", **LOCAL)


# ---- a lookup seam for providers whose download URL must be asked for (iCloud) ----------


def _unresolved(url, provider="icloud", **kw):
    return ResolvedShareLink(
        url=url,
        provider=provider,
        kind=ShareLinkKind.FILE,
        reason="needs a lookup",
        **kw,
    )


def _icloud_resolvers():
    return {
        "icloud": lambda url: (
            _unresolved(url) if url.startswith("https://www.icloud.test/") else None
        )
    }


def test_a_lookup_resolves_through_the_callers_guard(base):
    seen = {}

    def lookup(link, opener):
        with opener(
            f"{base}/dl"
        ) as response:  # the lookup's own request, via the guard
            seen["status"] = response.status
        return ResolvedShareLink(
            url=link.url,
            provider=link.provider,
            kind=link.kind,
            direct_url=f"{base}/memo.mp3",
            filename="from-fragment.mp3",
        )

    media = fetch_media(
        "https://www.icloud.test/share/abc#x",
        resolvers=_icloud_resolvers(),
        lookups={"icloud": lookup},
        **LOCAL,
    )
    assert seen["status"] == 200 and media.data == MP3 and media.provider == "icloud"
    # the link's own name outranks the URL's last segment, which is opaque on many providers
    assert media.filename == "from-fragment.mp3"


def test_the_lookup_is_held_to_the_same_address_policy_and_cannot_loosen_it():
    def lookup(link, opener):
        opener(
            "http://169.254.169.254/latest/meta-data/"
        )  # this call's policy: refused
        raise AssertionError("unreachable")

    with pytest.raises(ShareLinkResolutionError) as caught:
        fetch_media(
            "https://www.icloud.test/share/abc",
            resolvers=_icloud_resolvers(),
            lookups={"icloud": lookup},
        )
    assert isinstance(caught.value.__cause__, UnsafeTarget)
    assert "169.254" not in str(caught.value)

    def loosen(link, opener):
        opener("http://169.254.169.254/x", is_allowed_address=lambda ip: True)

    with pytest.raises(ShareLinkResolutionError) as caught:
        fetch_media(
            "https://www.icloud.test/share/abc",
            resolvers=_icloud_resolvers(),
            lookups={"icloud": loosen},
        )
    assert isinstance(
        caught.value.__cause__, TypeError
    )  # the policy is not an argument


def test_a_lookup_that_returns_nothing_is_a_declared_error():
    with pytest.raises(ShareLinkResolutionError, match="NoneType"):
        fetch_media(
            "https://www.icloud.test/share/abc",
            resolvers=_icloud_resolvers(),
            lookups={"icloud": lambda link, opener: None},
        )


def test_a_lookup_cannot_turn_a_link_into_a_folder_or_change_its_provider(base):
    folder = lambda link, opener: ResolvedShareLink(
        url=link.url,
        provider="other",
        kind=ShareLinkKind.FOLDER,
        direct_url=f"{base}/zip",
    )
    with pytest.raises(ShareLinkResolutionError, match="folder"):
        fetch_media(
            "https://www.icloud.test/share/abc",
            resolvers=_icloud_resolvers(),
            lookups={"icloud": folder},
            **LOCAL,
        )
    renamed = lambda link, opener: ResolvedShareLink(
        url=link.url, provider="other", kind=link.kind, direct_url=f"{base}/memo.mp3"
    )
    media = fetch_media(
        "https://www.icloud.test/share/abc",
        resolvers=_icloud_resolvers(),
        lookups={"icloud": renamed},
        **LOCAL,
    )
    assert media.provider == "icloud"


def test_what_a_lookup_opens_is_closed_when_it_ends(base):
    held = []

    def lookup(link, opener):
        held.append(opener(f"{base}/dl"))  # never used as a context manager
        return ResolvedShareLink(
            url=link.url,
            provider=link.provider,
            kind=link.kind,
            direct_url=f"{base}/memo.mp3",
        )

    fetch_media(
        "https://www.icloud.test/share/abc",
        resolvers=_icloud_resolvers(),
        lookups={"icloud": lookup},
        **LOCAL,
    )
    assert held[0]._response.isclosed()


def test_a_lookups_own_failure_is_a_declared_error_without_the_secret():
    def lookup(link, opener):
        raise KeyError("SECRET-in-a-message")

    with pytest.raises(ShareLinkResolutionError) as caught:
        fetch_media(
            "https://www.icloud.test/share/abc?k=SECRET",
            resolvers=_icloud_resolvers(),
            lookups={"icloud": lookup},
        )
    assert "SECRET" not in str(caught.value) and "KeyError" in str(caught.value)


def test_the_links_own_filename_outranks_the_url_but_not_the_servers(base, monkeypatch):
    link = lambda url: ResolvedShareLink(
        url=url,
        provider="x",
        kind=ShareLinkKind.FILE,
        direct_url=f"{base}/picture-no-ext",
        filename="Holiday.png",
    )
    monkeypatch.setitem(
        ROUTES, "/picture-no-ext", (200, PNG, [("Content-Type", "image/png")])
    )
    assert (
        fetch_media("https://x.test/1", resolvers={"x": link}, **LOCAL).filename
        == "Holiday.png"
    )
    monkeypatch.setitem(
        ROUTES,
        "/picture-no-ext",
        (200, PNG, [("Content-Disposition", "attachment; filename=server.png")]),
    )
    assert (
        fetch_media("https://x.test/1", resolvers={"x": link}, **LOCAL).filename
        == "server.png"
    )


def test_without_a_lookup_an_unresolved_link_is_refused_as_before():
    with pytest.raises(ShareLinkResolutionError, match="icloud"):
        fetch_media("https://www.icloud.test/share/abc", resolvers=_icloud_resolvers())


# ---- streaming to a sink ------------------------------------------------------------------


def test_a_sink_gets_the_body_and_the_media_holds_none(base):
    sink = io.BytesIO()
    media = fetch_media(f"{base}/big", expect_kind="audio", sink=sink, **LOCAL)
    assert sink.getvalue() == ROUTES["/big"][1]
    assert media.data == b"" and media.size == len(ROUTES["/big"][1])


def test_a_refused_body_writes_nothing_to_the_sink(base):
    sink = io.BytesIO()
    for path in ("/page", "/zip", "/empty"):
        with pytest.raises(ContentKindMismatch):
            fetch_media(f"{base}{path}", expect_kind="audio", sink=sink, **LOCAL)
    assert sink.getvalue() == b""


def test_the_byte_budget_still_holds_when_streaming(base):
    # no Content-Length: the limit is met while reading, so the sink holds a partial write
    sink = io.BytesIO()
    with pytest.raises(FetchLimitExceeded):
        fetch_media(f"{base}/unsized", sink=sink, max_bytes=100_000, **LOCAL)
    assert 0 < len(sink.getvalue()) <= 100_000


def _raises(error):
    def resolver(host, port):
        raise error

    return resolver


def test_a_pasted_internal_name_that_does_not_exist_reads_like_a_refused_one():
    outcomes = set()
    for resolver in (
        _raises(OSError("no such host")),
        _raises(TimeoutError("slow")),
        lambda host, port: [],
        lambda host, port: ["10.0.0.5"],
    ):
        with pytest.raises(FETCH_MEDIA_ERRORS) as caught:
            fetch_media("http://intranet/a.mp3", resolver=resolver)
        outcomes.add((type(caught.value), str(caught.value)))
    assert outcomes == {
        (UnsafeTarget, "refusing http://intranet/…: its address is not allowed")
    }
    # A caller that is the author of its own URL can still be told about a typo.
    with pytest.raises(FETCH_MEDIA_ERRORS, match="cannot resolve host"):
        fetch_media(
            "http://intranet/a.mp3",
            resolver=_raises(OSError("no such host")),
            untrusted=False,
        )
