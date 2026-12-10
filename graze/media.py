"""Fetch one media file from a URL someone pasted: share link resolved, fetch guarded, bytes checked.

Three graze modules each answer one question about a caller-supplied URL;
:func:`fetch_media` asks them in order, so an app does not keep its own copy of the
glue (graze#18):

1. :mod:`graze.share_links` -- *what does the link denote?* A Dropbox or Google Drive
   share link becomes its direct-download URL; a folder link, or a link with no known
   rule (OneDrive, a Google Doc), is refused with the reason, before any network.
2. :mod:`graze.guarded` -- *is it safe to fetch?* Every hop is checked against the
   address policy (no localhost, private networks or cloud metadata), within a byte
   and a wall-clock budget.
3. :mod:`graze.content_kind` -- *did we get the thing?* The share host's sign-in or
   preview page, and a ZIP where one file was meant, are refused instead of being kept
   as media.

>>> media = fetch_media('https://www.dropbox.com/scl/fi/a1/memo.m4a?rlkey=z&dl=0',
...                     expect_kind='audio')  # doctest: +SKIP
>>> media.filename, media.provider  # doctest: +SKIP
('memo.m4a', 'dropbox')

What it raises is one of :data:`FETCH_MEDIA_ERRORS`, each with a message meant for the
person who pasted the link:

>>> fetch_media('https://drive.google.com/drive/folders/1AbC')
Traceback (most recent call last):
    ...
graze.share_links.ShareLinkResolutionError: That google_drive link is a folder; share the single file instead...

Messages from this module, and from :mod:`graze.guarded`, name a link by :func:`redact_url`
only (scheme, host, first path segment): share links carry bearer secrets in their path and
query, and these messages are meant to be shown. The full URL and any refused address are on
the exceptions' ``url`` and ``address`` attributes.

A provider whose download URL cannot be computed from the link, only asked for (iCloud's
CloudKit ``records/resolve``), plugs in as a *lookup* (``lookups={'icloud': fn}``). The lookup
gets the unresolved link and an ``opener`` that is :func:`guarded_open` with this call's options,
so its request has the same address policy, byte and time budgets and test connector as the file's
own fetch; it returns a resolved :class:`ResolvedShareLink`. Without a lookup nothing changes.

Every keyword argument of :func:`graze.guarded.guarded_open` passes through (``max_bytes``,
``timeout``, ``is_allowed_address``, ``connector``...), so tests and self-hosted setups
use the same seams.
"""

from __future__ import annotations

import posixpath
import unicodedata
from dataclasses import dataclass, field, replace
from typing import BinaryIO, Callable, Iterable, Mapping, Optional
from urllib.parse import unquote, urlsplit

from graze.content_kind import (
    SNIFF_BYTES,
    ContentKindMismatch,
    assert_content_kind,
    sniff_content_family,
)
from graze.guarded import (
    GuardedFetchError,
    GuardedResponse,
    HTTPStatusError,
    guarded_open,
    redact_url,
)
from graze.share_links import (
    ResolvedShareLink,
    ShareLinkKind,
    ShareLinkResolutionError,
    ShareLinkResolver,
    is_host_page,
    resolve_share_url,
)

__all__ = [
    "FetchedMedia",
    "ShareLinkLookup",
    "fetch_media",
    "FETCH_MEDIA_ERRORS",
    "DFLT_REFUSE",
    "redact_url",
    "clean_filename",
]

#: A lookup: the unresolved link and an opener in, the resolved link out. The opener is
#: ``guarded_open`` fixed to this call's policy and budgets (it takes only ``method``,
#: ``headers``, ``body``, ``raise_for_status``) and closes what it opened when the lookup ends.
#: The lookup raises, or returns a link still unresolved, to refuse.
ShareLinkLookup = Callable[
    [ResolvedShareLink, Callable[..., GuardedResponse]], ResolvedShareLink
]
#: Bytes per write when streaming to a ``sink``.
SINK_CHUNK_BYTES = 1 << 16
#: What :func:`fetch_media` raises on purpose; catch this tuple at a surface.
FETCH_MEDIA_ERRORS = (ShareLinkResolutionError, ContentKindMismatch, GuardedFetchError)
#: Content families refused whatever ``expect_kind`` is: a web page is the share host's
#: sign-in or preview page, an archive is a folder link's ZIP.
DFLT_REFUSE = ("html", "archive")
_NOT_PUBLIC_STATUSES = frozenset({401, 403})
#: Declared types that mean "a page or a message", not media, when the bytes say nothing.
_TEXT_TYPES = frozenset({"text/html", "application/xhtml+xml", "text/plain"})
MAX_FILENAME_CHARS = 255


def clean_filename(name: str) -> str:
    """A file name safe to keep and show: no path, no control or format characters, bounded.

    >>> clean_filename('../../etc/passwd'), clean_filename('..'), clean_filename('a\\x07b.mp3')
    ('passwd', '', 'ab.mp3')
    """
    name = posixpath.basename(name.replace("\\", "/"))
    name = "".join(
        c for c in name if unicodedata.category(c) not in ("Cc", "Cf")
    ).strip()
    if name in (".", ".."):
        return ""
    if len(name) > MAX_FILENAME_CHARS:
        stem, dot, ext = name.rpartition(".")
        keep = (
            MAX_FILENAME_CHARS - len(dot + ext)
            if dot and len(ext) <= 16
            else MAX_FILENAME_CHARS
        )
        name = (stem[:keep] + dot + ext) if dot and len(ext) <= 16 else name[:keep]
    return name


@dataclass(frozen=True)
class FetchedMedia:
    """The bytes of one fetched file, and what is known about them."""

    data: bytes = field(
        repr=False
    )  #: the body; empty when it was streamed to a ``sink``
    filename: (
        str  #: from Content-Disposition, else the URL's last path segment ('' if none)
    )
    content_type: str  #: as the server declared it ('' if it did not)
    url: str  #: the final URL, after redirects
    provider: str  #: the share-link provider ('dropbox', 'google_drive'...) or 'http'
    streamed_size: Optional[int] = None  #: bytes written to the ``sink``, when given

    @property
    def size(self) -> int:
        return len(self.data) if self.streamed_size is None else self.streamed_size


def _filename(headers, *urls: str, link_name: str = "") -> str:
    """The server's name (RFC 6266, ``filename*`` included), else the link's own, else the URL's."""
    name = (
        clean_filename(headers.get_filename() or "")
        if hasattr(headers, "get_filename")
        else ""
    )
    if name:
        return name
    if link_name := clean_filename(link_name):
        return link_name
    for url in urls:
        segment = clean_filename(unquote(urlsplit(url).path))
        if "." in segment:
            return segment
    return ""


def _content_type(headers: Mapping[str, str]) -> str:
    value = headers.get("Content-Type") or ""
    return value.split(";", 1)[0].strip().lower()


def _first_bytes(chunks, wanted: int) -> bytes:
    """Read from ``chunks`` until ``wanted`` bytes or the end; any surplus stays in the result."""
    head = b""
    for chunk in chunks:
        head += chunk
        if len(head) >= wanted:
            break
    return head


def _look_up(
    resolved: ResolvedShareLink, lookup: ShareLinkLookup, options: dict
) -> ResolvedShareLink:
    """Run a provider's lookup through a guarded opener; what it raises becomes a declared error.

    The opener takes the request keywords only (``method``, ``headers``, ``body``,
    ``raise_for_status``): the address policy, ports, budgets and connector are this call's and
    a lookup cannot loosen them. Whatever it opens is closed when the lookup ends. The lookup's
    own :class:`ShareLinkResolutionError` is shown as it is (its message is meant for the
    person); the guard's errors, which carry the full URL and address, are worded here.
    """
    opened: list[GuardedResponse] = []

    def opener(url, *, method="GET", headers=None, body=None, raise_for_status=True):
        response = guarded_open(
            url,
            method=method,
            headers=headers,
            body=body,
            raise_for_status=raise_for_status,
            **options,
        )
        opened.append(response)
        return response

    shown = redact_url(resolved.url)
    try:
        found = lookup(resolved, opener)
    except ShareLinkResolutionError:
        raise
    except HTTPStatusError as error:
        if error.status in _NOT_PUBLIC_STATUSES:
            raise ShareLinkResolutionError(
                f"That {resolved.provider} link is not public (HTTP {error.status}): set it "
                f"to 'anyone with the link' and try again.",
                url=resolved.url,
                provider=resolved.provider,
            ) from error
        raise ShareLinkResolutionError(
            f"Could not look up that {resolved.provider} link ({shown}): HTTP {error.status}.",
            url=resolved.url,
            provider=resolved.provider,
        ) from error
    except Exception as error:
        raise ShareLinkResolutionError(
            f"Could not look up that {resolved.provider} link ({shown}): "
            f"{type(error).__name__}.",
            url=resolved.url,
            provider=resolved.provider,
        ) from error
    finally:
        for response in opened:
            response.close()
    if not isinstance(found, ResolvedShareLink):
        raise ShareLinkResolutionError(
            f"Could not look up that {resolved.provider} link ({shown}): the lookup "
            f"returned {type(found).__name__}, not a ResolvedShareLink.",
            url=resolved.url,
            provider=resolved.provider,
        )
    # the provider stays the one the link was recognised as
    return replace(found, provider=resolved.provider)


def _refuse_folder(resolved: ResolvedShareLink) -> None:
    if resolved.kind in (ShareLinkKind.FOLDER, ShareLinkKind.ARCHIVE):
        raise ShareLinkResolutionError(
            f"That {resolved.provider} link is a folder; share the single file instead "
            f"({redact_url(resolved.url)}).",
            url=resolved.url,
            provider=resolved.provider,
        )


def fetch_media(
    url: str,
    *,
    expect_kind: Optional[str] = None,
    refuse: Iterable[str] = DFLT_REFUSE,
    resolvers: Optional[dict[str, ShareLinkResolver]] = None,
    lookups: Optional[Mapping[str, ShareLinkLookup]] = None,
    sink: Optional[BinaryIO] = None,
    **guarded_open_options,
) -> FetchedMedia:
    """Fetch the one file ``url`` points at (a share link or a plain URL).

    Args:
        url: What the person pasted. Surrounding whitespace is ignored.
        expect_kind: ``'audio'``, ``'video'``, ``'image'``... when given, recognised bytes
            of another family are refused (audio and video containers pass for each other,
            see :mod:`graze.content_kind`); unrecognised bytes pass.
        refuse: Content families refused in any case (default :data:`DFLT_REFUSE`).
        resolvers: Share-link adapters (default: :data:`graze.share_links.share_link_resolvers`).
        lookups: Per provider, a :data:`ShareLinkLookup` that turns a link the resolvers
            could not (``direct_url is None``) into one that can be fetched, through the
            same guard as the file itself. Folder links never reach it.
        sink: A binary file-like (a ``SpooledTemporaryFile``, an open file): the body is
            written to it in chunks, after the first bytes have passed the content checks, so
            a large file never sits in memory. ``FetchedMedia.data`` is then ``b''`` (test
            ``streamed_size is not None``, not ``data``) and ``size`` counts the bytes written.
            A failure part-way (a budget, the network, the sink's own ``OSError``) leaves the
            partial write in the sink: it is the caller's to discard.
        **guarded_open_options: Passed to :func:`graze.guarded.guarded_open`. ``untrusted``
            is ``True`` unless given: the messages are meant for whoever pasted the link.

    An HTML page and an empty body are always refused when ``expect_kind`` is given (that is
    :func:`graze.content_kind.assert_content_kind`'s rule); ``refuse`` adds families refused
    in any case.

    Raises one of :data:`FETCH_MEDIA_ERRORS`.
    """
    if isinstance(refuse, str):
        raise TypeError(f"refuse takes families, not a string: refuse=({refuse!r},)")
    refuse = frozenset(refuse)
    guarded_open_options.setdefault("untrusted", True)
    try:
        resolved = resolve_share_url(url.strip(), resolvers=resolvers)
    except ShareLinkResolutionError:
        raise
    except (
        Exception
    ) as error:  # a malformed URL (urlsplit), or a resolver's own failure
        raise ShareLinkResolutionError(
            f"That is not a link that can be fetched ({type(error).__name__})."
        ) from error
    _refuse_folder(resolved)
    if resolved.direct_url is None and lookups and resolved.provider in lookups:
        resolved = _look_up(resolved, lookups[resolved.provider], guarded_open_options)
        _refuse_folder(resolved)
    shown = redact_url(resolved.url)
    if resolved.direct_url is None:
        raise ShareLinkResolutionError(
            f"Cannot fetch this {resolved.provider} link ({shown}). {resolved.reason}",
            url=resolved.url,
            provider=resolved.provider,
        )
    try:
        response = guarded_open(resolved.direct_url, **guarded_open_options)
    except HTTPStatusError as error:
        if resolved.provider != "http" and error.status in _NOT_PUBLIC_STATUSES:
            raise ShareLinkResolutionError(
                f"That {resolved.provider} link is not public (HTTP {error.status}): set it "
                f"to 'anyone with the link' and try again.",
                url=resolved.url,
                provider=resolved.provider,
            ) from error
        raise
    with response:
        if is_host_page(resolved, response.headers):
            raise ContentKindMismatch(
                f"That {resolved.provider} link ({shown}) answered with its own page, not the file: "
                f"it is probably not shared publicly (or the file is too large to download "
                f"without signing in).",
                family="html",
                expect_kind=expect_kind,
            )
        if sink is None:
            data = response.read()
            chunks = ()
        else:  # read enough to sniff, write only once the checks pass
            chunks = response.iter_chunks(SINK_CHUNK_BYTES)
            data = _first_bytes(chunks, SNIFF_BYTES)
        declared = _content_type(response.headers)
        if not data:
            raise ContentKindMismatch(
                f"{shown} answered with an empty file.",
                family=None,
                expect_kind=expect_kind,
            )
        head = data[:SNIFF_BYTES]
        family = sniff_content_family(head)
        if family is None and declared in _TEXT_TYPES:
            family = (
                "html"  # a page or a message the sniffer could not place: not media
            )
        if family in refuse or (expect_kind and family == "html"):
            # assert_content_kind words the html and archive cases for the person
            if family == "html":
                head = b"<!doctype html>"
            assert_content_kind(head, expect_kind=expect_kind or "media", url=shown)
            raise ContentKindMismatch(
                f"got {family} bytes from {shown}",
                family=family,
                expect_kind=expect_kind,
            )
        if expect_kind:
            assert_content_kind(head, expect_kind=expect_kind, url=shown)
        streamed = None
        if sink is not None:
            streamed = len(data)
            sink.write(data)
            for chunk in chunks:
                streamed += len(chunk)
                sink.write(chunk)
            data = b""
        return FetchedMedia(
            data=data,
            streamed_size=streamed,
            filename=_filename(
                response.headers,
                response.url,
                resolved.direct_url,
                resolved.url,
                link_name=resolved.filename or "",
            ),
            content_type=declared,
            url=response.url,
            provider=resolved.provider,
        )
