"""``graze()`` and ``Graze``: the age of a cached copy, ``key_ingress``, share-host pages.

Offline: sources are functions, and ``urlopen`` is replaced by a fake.
"""

import io
import os
import pickle
import urllib.request

import pytest
from dol import Files, wrap_kvs

from graze import ContentKindMismatch, Graze, GrazeWithDataRefresh, graze
from graze.base import (
    Internet,
    LocalGrazed,
    _filepath_in_cache,
    url_to_file_download,
)
from graze.graze_exceptional import graze_cache

URL = "https://example.org/data.csv"
AN_HOUR = 3600


@pytest.fixture
def source():
    """A source that answers with the number of the download: b'1', b'2', ..."""

    def download(url):
        download.urls.append(url)
        return str(len(download.urls)).encode()

    download.urls = []
    return download


def _make_older(root, seconds):
    for folder, _, names in os.walk(root):
        for name in names:
            path = os.path.join(folder, name)
            then = os.stat(path).st_mtime - seconds
            os.utime(path, (then, then))


# --- max_age ---------------------------------------------------------------------------

CACHES = {
    "folder": lambda root: dict(cache=root),
    "rootdir": lambda root: dict(rootdir=root),
    "store of files": lambda root: dict(cache=Files(root)),
    "store with url keys": lambda root: dict(
        cache=LocalGrazed(root), cache_key=lambda url: url
    ),
    "file": lambda root: dict(cache_key=os.path.join(root, "data.csv")),
}


@pytest.mark.parametrize("kind", CACHES)
def test_max_age_reads_the_age_in_the_cache_it_is_given(tmp_path, source, kind):
    kwargs = dict(CACHES[kind](str(tmp_path)), source=source, max_age=AN_HOUR)
    assert graze(URL, **kwargs) == b"1"
    assert graze(URL, **kwargs) == b"1"  # fresh: no second download
    _make_older(tmp_path, 2 * AN_HOUR)
    assert graze(URL, **kwargs) == b"2"
    assert graze(URL, **kwargs) == b"2"


def _with_bin(store):
    return wrap_kvs(
        store, key_encoder=lambda k: k + ".bin", key_decoder=lambda k: k[:-4]
    )


@pytest.mark.parametrize("name", ["data.csv", "data.csv.bin"])
def test_max_age_reads_the_file_a_store_maps_the_key_to(
    tmp_path, source, monkeypatch, name
):
    """Not another file of that name, in the store's folder or in the current one."""
    (tmp_path / "store").mkdir()
    for folder in (tmp_path, tmp_path / "store"):
        (folder / name).write_bytes(b"unrelated")
    _make_older(tmp_path, 2 * AN_HOUR)
    monkeypatch.chdir(tmp_path)
    kwargs = dict(cache_key="data.csv", source=source, max_age=AN_HOUR)
    stores = [_with_bin({})]
    if name == "data.csv":
        stores.append(_with_bin(Files(str(tmp_path / "store"))))
    for store in stores:
        assert graze(URL, store, **kwargs) == graze(URL, store, **kwargs)


def test_a_store_without_files_has_no_path(tmp_path, source):
    """Even if its keys look like one."""
    (tmp_path / "data.csv").write_bytes(b"unrelated")
    _make_older(tmp_path, 2 * AN_HOUR)
    store = wrap_kvs(
        {},
        key_encoder=lambda k: str(tmp_path / k),
        key_decoder=lambda k: os.path.basename(k),
    )
    kwargs = dict(cache_key="data.csv", source=source, max_age=AN_HOUR)
    assert graze(URL, store, **kwargs) == graze(URL, store, **kwargs)
    assert graze(URL, store, return_key=True, **kwargs) == "data.csv"


def test_max_age_with_exceptions_over_a_store_that_maps_its_keys(tmp_path, source):
    store = LocalGrazed(str(tmp_path))
    cache = graze_cache(store, exceptions={"https://example.org/other": __file__})
    kwargs = dict(cache_key=lambda url: url, source=source, max_age=AN_HOUR)
    assert graze(URL, cache, **kwargs) == graze(URL, cache, **kwargs) == b"1"
    _make_older(tmp_path, 2 * AN_HOUR)
    assert graze(URL, cache, **kwargs) == b"2"


def test_max_age_in_a_store_with_a_relative_folder(tmp_path, source, monkeypatch):
    monkeypatch.chdir(tmp_path)
    (tmp_path / "relative").mkdir()
    store = LocalGrazed("relative")
    kwargs = dict(cache_key=lambda url: url, source=source, max_age=AN_HOUR)
    other = graze_cache(store, exceptions={"https://example.org/other": __file__})
    for n, cache in enumerate([store, store, other]):
        assert graze(URL, cache, **kwargs) == str(n + 1).encode()
        assert os.path.isfile(graze(URL, cache, return_key=True, **kwargs))
        _make_older(tmp_path, 2 * AN_HOUR)


class _PlainKeys(dict):
    """Keeps its keys as they are, in files of ``rootdir``."""

    def __init__(self, rootdir):
        super().__init__()
        self.rootdir = rootdir


@pytest.mark.parametrize("rootdir, key", [("data", "data.csv"), ("data/", "data/x.csv")])
def test_a_key_that_looks_like_the_folder_is_not_taken_for_a_path(source, rootdir, key):
    cache = graze_cache(
        _PlainKeys(rootdir), exceptions={"https://example.org/other": __file__}
    )
    assert _filepath_in_cache(cache, key) == os.path.join(rootdir, key)


class _Down:
    def __getitem__(self, url):
        raise ConnectionError(url)


def test_a_stale_copy_is_returned_when_the_source_is_down(tmp_path):
    store = LocalGrazed(str(tmp_path))
    store[URL] = b"stale"
    _make_older(tmp_path, 2 * AN_HOUR)
    g = GrazeWithDataRefresh(
        str(tmp_path), _Down(), time_to_live=AN_HOUR, on_error="ignore"
    )
    assert g[URL] == b"stale"
    # through the store: what it makes of the bytes, not the bytes of the file
    g.cache = wrap_kvs(store, obj_of_data=bytes.upper)
    g.url_to_cache_key = lambda url: url
    assert g[URL] == b"STALE"


def test_a_stale_copy_that_cannot_be_read_is_an_error(tmp_path):
    store = LocalGrazed(str(tmp_path))
    store[URL] = b"stale"
    _make_older(tmp_path, 2 * AN_HOUR)

    class Unreadable(dict):
        rootdir = str(tmp_path)

        def __contains__(self, key):
            return True

    g = GrazeWithDataRefresh(
        str(tmp_path), _Down(), time_to_live=AN_HOUR, on_error="ignore"
    )
    g.cache = Unreadable()
    with pytest.raises(ConnectionError):
        g[URL]


def test_max_age_never_expires_what_has_no_age(source):
    cache = {}
    for _ in range(2):
        assert graze(URL, cache, source=source, max_age=0) == b"1"


# --- key_ingress -----------------------------------------------------------------------


def _print_only(url):
    print(f"Downloading {url}...")


def test_a_key_ingress_that_returns_nothing_keeps_the_url(tmp_path, source, capsys):
    kwargs = dict(source=source, key_ingress=_print_only)
    assert graze(URL, str(tmp_path / "a"), **kwargs) == b"1"
    (tmp_path / "b").mkdir()
    assert Graze(str(tmp_path / "b"), **kwargs)[URL] == b"2"
    assert source.urls == [URL, URL]
    assert capsys.readouterr().out.count(f"Downloading {URL}") == 2


def test_a_key_ingress_can_still_change_the_url(tmp_path, source):
    graze(URL, str(tmp_path), source=source, key_ingress=lambda url: url + "?v=2")
    assert source.urls == [URL + "?v=2"]


def test_refresh_with_a_key_ingress_that_returns_nothing_gets_new_data(
    tmp_path, source
):
    class Source:
        __getitem__ = staticmethod(lambda url: source(url.strip()))

    g = GrazeWithDataRefresh(
        str(tmp_path), Source(), key_ingress=_print_only, time_to_live=AN_HOUR
    )
    assert g[URL] == b"1"
    _make_older(tmp_path, 2 * AN_HOUR)
    assert g[URL] == b"2"


def test_a_url_egress_that_returns_nothing_keeps_the_url(tmp_path, source):
    target = str(tmp_path / "f")
    url_to_file_download(URL, target, url_to_contents=source, url_egress=_print_only)
    assert source.urls == [URL]


# --- the share host's own pages --------------------------------------------------------

DROPBOX = "https://www.dropbox.com/scl/fo/a1/x?rlkey=z&dl=0"
DROPBOX_DIRECT = "https://www.dropbox.com/scl/fo/a1/x?rlkey=z&dl=1"
DRIVE = "https://drive.google.com/file/d/1Ab/view"
DRIVE_DIRECT = "https://drive.google.com/uc?export=download&id=1Ab"
DRIVE_CONFIRMED = (
    "https://drive.usercontent.google.com/download"
    "?id=1Ab&export=download&confirm=t&uuid=0-9"
)
PAGE = b"<!DOCTYPE html><html><head><title>Sorry</title></head></html>"
DRIVE_PAGE = (
    b"<!DOCTYPE html><html><body><p>Would you still like to download this file?</p>"
    + b"<style>"
    + b"p{color:red}" * 200
    + b"</style>"  # long, as the real page is
    b'<form id="download-form" action="https://drive.usercontent.google.com/download"'
    b' method="get"><input type="submit" value="Download anyway"/>'
    b'<input type="hidden" name="id" value="1Ab">'
    b'<input type="hidden" name="export" value="download">'
    b'<input type="hidden" name="confirm" value="t">'
    b'<input type="hidden" name="uuid" value="0-9"></form></body></html>'
)
HTML = {"Content-Type": "text/html; charset=utf-8"}
ATTACHED = {"Content-Disposition": 'attachment; filename="f"'}


@pytest.fixture
def web(monkeypatch):
    """``web[url] = (headers, bytes)`` for the fake ``urlopen``; ``web.seen`` has the requests."""

    class Web(dict):
        seen = []

    web = Web()
    web.seen = []

    def urlopen(request, *args, **kwargs):
        web.seen.append(request.full_url)
        headers, content = web[request.full_url]
        response = io.BytesIO(content)
        response.headers = headers
        return response

    monkeypatch.setattr(urllib.request, "urlopen", urlopen)
    return web


@pytest.mark.parametrize(
    "url, direct", [(DROPBOX, DROPBOX_DIRECT), (DRIVE, DRIVE_DIRECT)]
)
@pytest.mark.parametrize(
    "headers, page", [(HTML, PAGE), ({}, PAGE), (HTML, b"Not found")]
)
def test_the_page_of_a_share_host_is_refused_and_not_cached(
    web, tmp_path, url, direct, headers, page
):
    web[direct] = (headers, page)
    with pytest.raises(ContentKindMismatch, match="its own page"):
        graze(url, str(tmp_path))
    assert not [p for p in tmp_path.rglob("*") if p.is_file()]


def test_a_refusal_can_cross_processes(web):
    web[DROPBOX_DIRECT] = (HTML, PAGE)
    with pytest.raises(ContentKindMismatch) as refusal:
        graze(DROPBOX, {})
    copy = pickle.loads(pickle.dumps(refusal.value))
    assert str(copy) == str(refusal.value) and copy.family == "html"


def test_a_refused_page_leaves_no_file_and_keeps_the_one_there(web, tmp_path):
    web[DROPBOX_DIRECT] = (HTML, PAGE)
    target = tmp_path / "f"
    with pytest.raises(ContentKindMismatch):
        Internet().download_to_file(DROPBOX, str(target))
    assert not target.exists()
    target.write_bytes(b"earlier")
    with pytest.raises(ContentKindMismatch):
        Internet().download_to_file(DROPBOX, str(target))
    assert target.read_bytes() == b"earlier"


@pytest.mark.parametrize(
    "headers, content",
    [
        ({**HTML, **ATTACHED}, PAGE),  # the shared file is itself a web page
        (ATTACHED, b"PK\x03\x04zip"),
        ({"Content-Type": "application/binary"}, b"a,b\n1,2"),  # no header, no page
    ],
)
@pytest.mark.parametrize(
    "url, direct", [(DROPBOX, DROPBOX_DIRECT), (DRIVE, DRIVE_DIRECT)]
)
def test_a_shared_file_passes(web, url, direct, headers, content):
    web[direct] = (headers, content)
    assert graze(url, {}) == content


def test_a_page_served_on_purpose_passes(web):
    url = "https://docs.google.com/document/d/1Do/export?format=html"
    web[url] = (HTML, PAGE)
    assert graze(url, {}) == PAGE


@pytest.mark.parametrize("to_file", [False, True])
def test_drive_s_confirmation_page_is_followed(web, tmp_path, to_file):
    content = b"x" * 5000
    web[DRIVE_DIRECT] = (HTML, DRIVE_PAGE)
    web[DRIVE_CONFIRMED] = (ATTACHED, content)
    if to_file:
        target = tmp_path / "f"
        Internet().download_to_file(DRIVE, str(target))
        assert target.read_bytes() == content
    else:
        assert graze(DRIVE, str(tmp_path)) == content
    assert web.seen == [DRIVE_DIRECT, DRIVE_CONFIRMED]


def test_a_page_after_the_confirmation_is_refused(web, tmp_path):
    """What Drive answers for a file over its download quota."""
    web[DRIVE_DIRECT] = (HTML, DRIVE_PAGE)
    web[DRIVE_CONFIRMED] = (HTML, PAGE)
    with pytest.raises(ContentKindMismatch, match="its own page"):
        graze(DRIVE, str(tmp_path))
    assert web.seen == [DRIVE_DIRECT, DRIVE_CONFIRMED]


@pytest.mark.parametrize(
    "action",
    [
        b"https://example.org/download",
        b"http://drive.usercontent.google.com/download",
        b"/download",
        b"https://dl.dropboxusercontent.com/scl/fi/abc/data.csv",
        b"https://drive.google.com/file/d/1Ab/view",  # a page of Drive's, not a download
    ],
)
def test_a_form_that_leads_elsewhere_is_not_followed(web, tmp_path, action):
    page = DRIVE_PAGE.replace(b"https://drive.usercontent.google.com/download", action)
    web[DRIVE_DIRECT] = (HTML, page)
    with pytest.raises(ContentKindMismatch):
        graze(DRIVE, str(tmp_path))
    assert web.seen == [DRIVE_DIRECT]
