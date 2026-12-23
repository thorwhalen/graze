"""Utils"""

from typing import Union
from collections.abc import Callable
from functools import partial
import os
import urllib
import re
from html.parser import HTMLParser
from io import BytesIO
from urllib.parse import urlencode

from graze.content_kind import (
    SNIFF_BYTES,
    ContentKindMismatch,
    sniff_content_family,
)
from graze.guarded import redact_url
from graze.share_links import (
    ShareLinkResolutionError,
    direct_download_url,
    is_host_page,
    resolve_share_url,
)

Filepath = str


def last_element(iterable, *, default=None):
    """
    Returns the last element of an iterable, or a default if the iterable is empty.
    """
    x = default
    for x in iterable:
        pass
    return x


def store_trans_path(store, arg, method):
    """Yield the successive translations of ``arg`` by ``method`` through a stack of wrapped stores."""
    f = getattr(store, method, None)
    if f is not None:
        trans_arg = f(arg)
        yield trans_arg
        if hasattr(store, "store"):
            yield from unravel_key(store.store, trans_arg)


unravel_key = partial(store_trans_path, method="_id_of_key")


def inner_most(store, arg, method):
    """The last (innermost) translation of ``arg`` by ``method`` in a stack of wrapped stores."""
    return last_element(store_trans_path(store, arg, method))


# The only raison d'être of everything above is to define inner_most_key:
# TODO: Write a standalone for inner_most_key? (Came originally from py2store.dig)
inner_most_key = partial(inner_most, method="_id_of_key")


# --------------------- General ---------------------


def tiny_url(long_url):
    """
    Shortens a long URL by directly calling the TinyURL API endpoint.

    Args:
        long_url (str): The URL to be shortened.

    Returns:
        str: The shortened TinyURL, or an error message.
    """
    import requests

    TINYURL_API_ENDPOINT = "http://tinyurl.com/api-create.php"

    try:
        # The TinyURL API accepts the long URL as a query parameter
        response = requests.get(TINYURL_API_ENDPOINT, params={"url": long_url})

        # The API returns the short URL as plain text in the response body (200 OK)
        if response.status_code == 200:
            return response.text
        else:
            return f"API request failed with status code: {response.status_code}"

    except requests.exceptions.RequestException as e:
        # Handle network or request errors
        return f"Network or request error: {e}"


def original_url_of_tiny_url(tiny_url):
    """
    Expands a short URL by making a HEAD request and following the redirection.

    Args:
        tiny_url (str): The shortened TinyURL.

    Returns:
        str: The original long URL, or an error message if expansion fails.
    """
    import requests

    try:
        # Use a HEAD request, which is faster as it only asks for the headers,
        # not the entire page content. Allow redirects (allow_redirects=True).
        response = requests.head(tiny_url, allow_redirects=True, timeout=10)

        # The URL that the request finally lands on after all redirects
        # is stored in response.url
        return response.url

    except requests.exceptions.RequestException as e:
        return f"Error expanding URL: {e}"


tiny_url.encode = tiny_url
tiny_url.decode = original_url_of_tiny_url


def _ensure_dirs_of_file_exists(filepath: str):
    """Recursively ensure all dirs necessary for filepath exist.
    Return filepath (useful for pipelines)"""
    dirpath = os.path.dirname(filepath)
    os.makedirs(dirpath, exist_ok=True)  # TODO: REALLY don't like this here.
    return filepath


def clog(condition: bool, *args, log_func: Callable = print, **kwargs):
    """Conditional log

    >>> clog(False, "logging this")
    >>> clog(True, "logging this")
    logging this

    One common usage is when there's a verbose flag that allows the user to specify
    whether they want to log or not. Instead of having to litter your code with
    `if verbose:` statements you can just do this:

    >>> verbose = True  # say versbose is True
    >>> _clog = clog(verbose)  # makes a clog with a fixed condition
    >>> _clog("logging this")
    logging this

    You can also choose a different log function:

    >>> _clog = clog(True, log_func=lambda x: print(f"hello {x}"))
    >>> _clog("logging this")
    hello logging this

    """
    if not args and not kwargs:
        import functools

        return functools.partial(clog, condition, log_func=log_func)
    if condition:
        return log_func(*args, **kwargs)


def handle_missing_dir(
    dirpath: str, prefix_msg="", ask_first=True, verbose=True
) -> None:
    """Make ``dirpath`` (``~`` expanded) if it is missing, asking the user first if ``ask_first``."""
    _clog = clog(verbose)
    if dirpath.startswith("~"):
        dirpath = os.path.expanduser(dirpath)
    if not os.path.isdir(dirpath):
        if ask_first:
            _clog(prefix_msg)
            _clog(f"This directory doesn't exist: {dirpath}")
            answer = input("Should I make that directory for you? ([Y]/n)?") or "Y"
            if next(iter(answer.strip().lower()), None) != "y":
                return
        _clog(f"Making {dirpath}...")
        os.mkdir(dirpath)


def get_content_size(url: str, *, default=None):
    """Get the content size of a url, if available, without downloading the content."""
    request = urllib.request.Request(url, method="HEAD")
    with urllib.request.urlopen(request) as response:
        content_length = response.getheader("Content-Length")
        if content_length is not None:
            return int(content_length)
        else:
            return default


# Note: General util
# TODO: Consider moving general util (to lkj?)
def human_readable_bytes(
    num_of_bytes: int,
    *,
    approx_marker="~",
    n_digits=4,
    base=1000,
    units=("B", "KB", "MB", "GB", "TB", "PB"),
) -> str:
    """
    Convert a number of bytes into a human-readable format with units.

    Args:
        num_of_bytes (int): The number of bytes.
        approx_marker (str, optional): Marker indicating approximation. Defaults to "~".
        n_digits (int, optional): Number of significant digits in the output. Defaults to 4.
        base (int, optional): Conversion base, 1024 or 1000. Defaults to 1000.
        units (tuple, optional): Units for conversion. Defaults to ('B', 'KB', 'MB', 'GB', 'TB', 'PB').

    Returns:
        str: Human-readable string representing the number of bytes.

    Examples:
    >>> human_readable_bytes(123456)
    '~123.456KB'
    >>> human_readable_bytes(123456789)
    '~123.457MB'

    Using `base=1000` (default) is the International System of Units (SI) standard.
    But base=1024 is a common practice in computing.

    >>> human_readable_bytes(123456789, base=1024)
    '~117.738MB'

    >>> human_readable_bytes(1234567890123)
    '~1.235TB'

    Tip: Use `functools.partial` to customize the function to your needs.

    >>> from functools import partial
    >>> readable = partial(
    ...     human_readable_bytes,
    ...     approx_marker='approximately ',
    ...     units=(' bytes', ' kilobytes')
    ... )
    >>> readable(123456)
    'approximately 123.456 kilobytes'

    Note how the function starts using the scientific notation when it runs out of
    units.

    >>> readable(123456789)
    'approximately 1.235e+08 kilobytes'

    """
    factor = 1
    for unit in units:
        if num_of_bytes < factor * base:
            return f"{approx_marker}{num_of_bytes / factor:.{n_digits - 1}f}{unit}"
        factor *= base
    return f"{approx_marker}{num_of_bytes:.{n_digits - 1}e}{units[-1]}"


DFLT_USER_AGENT = "Wget/1.16 (linux-gnu)"
DFLT_CHK_SIZE = 1024


def _first_bytes(src, n_bytes=None):
    """Get the first n_bytes of a src: a bytes object, a file path or a file-like object.

    Peeking: a seekable file-like object is left at the position it had, so the caller
    can still read the whole content afterwards.
    """
    if isinstance(src, bytes):
        return src[slice(0, n_bytes)]
    elif isinstance(src, str):
        with open(src, "rb") as file:
            return file.read(n_bytes)
    else:  # assume it's a file-like object
        seekable = getattr(src, "seekable", None)
        if seekable is not None and seekable():
            position = src.tell()
            try:
                return src.read(n_bytes)
            finally:
                src.seek(position)
        return src.read(n_bytes)


def chks_of_url_contents(
    url,
    *,
    chk_size=DFLT_CHK_SIZE,
    user_agent=DFLT_USER_AGENT,
    check_response: Callable | None = None,
):
    """Yield chunks of a url's contents.

    `check_response(response, head)` is called with the first bytes before any is
    yielded: it raises to refuse the response.
    """
    req = urllib.request.Request(url)
    req.add_header("user-agent", user_agent)
    with urllib.request.urlopen(req) as response:
        if check_response is not None:
            head = response.read(SNIFF_BYTES)
            check_response(response, head)
            if head:
                yield head
        while True:
            chk = response.read(chk_size)
            if len(chk) > 0:
                yield chk
            else:
                break


def download_url_contents(
    url,
    file=None,
    *,
    chk_size=DFLT_CHK_SIZE,
    user_agent=DFLT_USER_AGENT,
    check_response: Callable | None = None,
):
    """
    Download url contents into a `file` object, or return bytes if `file` is None.

    Nothing is written, and no file is made, before the first bytes are there and
    `check_response` (see `chks_of_url_contents`) has let them pass.
    """
    chks = chks_of_url_contents(
        url, chk_size=chk_size, user_agent=user_agent, check_response=check_response
    )
    first_chk = next(chks, b"")

    def iter_content_and_copy_to(file) -> None:
        file.write(first_chk)
        for chk in chks:
            file.write(chk)

    if file is None:
        # TODO: Might there be a way to avoid the double buffering?
        #      (i.e. avoid the need to copy the bytes from the BytesIO to the file)
        #      (maybe using itertools.chain?)
        #      (maybe by using a memory-mapped file?)
        #      (or maybe by using a file-like object that can be seeked and read from?)
        # from itertools import chain
        # return bytes(chain.from_iterable(chks_of_url_contents(url)))
        with BytesIO() as file:
            iter_content_and_copy_to(file)
            file.seek(0)  # rewind
            return file.read()  # read bytes from the beginning
    elif isinstance(file, str):
        _ensure_dirs_of_file_exists(file)  # TODO: Make optional?
        with open(file, "wb") as _target_file:
            iter_content_and_copy_to(_target_file)
        return file
    else:
        iter_content_and_copy_to(file)
        return file


bytes_of_url_content = partial(download_url_contents, file=None)


# --------------------- Share links ---------------------
#
# Recognising a share link and turning it into a direct-download URL is a *pure*
# concern -- no sockets, no redirects, no byte caps -- so it lives in its own module,
# `graze.share_links`, where it is testable offline. Everything below is the thin
# I/O half: resolve first, then download whatever the resolution points at.


def is_share_url_of(provider: str) -> Callable[[str], bool]:
    """Make a predicate: "is this URL a share link of `provider`?".

    >>> is_dropbox = is_share_url_of('dropbox')
    >>> is_dropbox('https://www.dropbox.com/scl/fo/q7/z?rlkey=abc&dl=0')
    True
    >>> is_dropbox('https://example.com/data.csv')
    False
    """

    def _is_provider_url(url: str) -> bool:
        return resolve_share_url(url).provider == provider

    _is_provider_url.__name__ = f"is_{provider}_url"
    _is_provider_url.__qualname__ = _is_provider_url.__name__
    _is_provider_url.__doc__ = f"Whether `url` is a {provider} share link."
    return _is_provider_url


MAX_HOST_PAGE_BYTES = 1_000_000


class _HostPage(ContentKindMismatch):
    """A share host answered with its own `page` (bytes) instead of the shared file."""

    def __init__(self, message: str = "", *, page: bytes = b"") -> None:
        super().__init__(message, family="html")
        self.page = page


def _refuse_host_page_of(url: str) -> Callable:
    """Make a `check_response` that refuses the web pages of the host of share link `url`.

    Such a page (sign in, deleted, over quota) comes with status 200, so without this it
    would be stored as if it were the file. A shared file that is itself a web page comes
    as an attachment, and passes.
    """
    resolved = resolve_share_url(url)

    def check_response(response, head: bytes) -> None:
        if not is_host_page(resolved, response.headers):
            return
        headers = {k.lower(): v for k, v in response.headers.items()}
        declared = headers.get("content-type", "").strip().lower()
        if declared.startswith("text/html") or sniff_content_family(head) == "html":
            raise _HostPage(
                f"That {resolved.provider} link ({redact_url(url)}) answered with its "
                "own page, not the file: it is probably not shared publicly, deleted, "
                "or over its download quota.",
                page=head + response.read(MAX_HOST_PAGE_BYTES),
            )

    return check_response


def download_from_share_link(
    url: str, file=None, *, chk_size=DFLT_CHK_SIZE, user_agent=DFLT_USER_AGENT
):
    """Resolve a share link to its direct-download URL, then download that.

    Raises `ShareLinkResolutionError` (a `ValueError`) when the link cannot be
    resolved without a provider API -- deliberately, in preference to fetching the
    share URL itself and silently storing an HTML preview page as if it were the
    asset. For the same reason, raises `ContentKindMismatch` (also a `ValueError`) when
    the host answers with a page of its own instead of the file.

    Note that what comes back may be an *archive*: a Dropbox folder link downloads
    as a single ZIP holding every member. Check
    `resolve_share_url(url).kind == ShareLinkKind.ARCHIVE` and expand it (e.g. with
    `dol.FilesOfZip`) rather than treating those bytes as one asset.
    """
    return download_url_contents(
        direct_download_url(url),
        file,
        chk_size=chk_size,
        user_agent=user_agent,
        check_response=_refuse_host_page_of(url),
    )


# --------------------- Dropbox ---------------------

# Note to the developer: in Dropbox share links, the query parameter `dl` controls what
# the link serves:
# * dl=0: intended as a preview page -- but what you get is User-Agent dependent
#   (measured: a wget UA got the archive, a browser UA got 224 KB of HTML).
# * dl=1: a direct download, deterministic across clients.
# Which is why `graze.share_links.resolve_dropbox` forces dl=1 -- correctness, not
# convenience. Note also that a *folder* link downloads as a ZIP, even when the folder
# holds a single file.

is_dropbox_url = is_share_url_of("dropbox")

# --------------------- Google Drive ---------------------

is_google_drive_url = is_share_url_of("google_drive")


def google_drive_download_url(url):
    """Get the direct-download url of a Google Drive FILE url.

    Raises `ShareLinkResolutionError` for a *folder* URL (enumerating one needs the
    Drive API) and for a Google Workspace document (those must be exported, and the
    format is a caller decision) -- rather than build a file-download URL out of a
    folder id, which is what graze used to do.

    >>> google_drive_download_url('https://drive.google.com/file/d/1Ab/view')
    'https://drive.google.com/uc?export=download&id=1Ab'
    """
    resolved = resolve_share_url(url)
    if resolved.provider != "google_drive":
        raise ValueError(f"Not a Google Drive url: {redact_url(url)}")
    if resolved.direct_url is None:
        raise ShareLinkResolutionError(
            f"Cannot resolve this Google Drive url ({redact_url(url)}). "
            f"{resolved.reason}",
            url=url,
            provider=resolved.provider,
        )
    return resolved.direct_url


def _is_html_doc(src: bytes | Filepath):
    """Check if the src is an html document."""
    html_prefix = b"<!DOCTYPE html>"
    first_bytes = _first_bytes(src, len(html_prefix))
    return first_bytes == html_prefix


def download_from_google_drive(
    url: str,
    file=None,
    *,
    chk_size=DFLT_CHK_SIZE,
    user_agent=DFLT_USER_AGENT,
    skip_virus_scan_confirmation_page=False,
):
    """
    Download a file from a Google Drive URL.
    Will write the downloaded contents bytes to `file`, which can be a local file path
    or file-like object.
    If `file=None`, returns the bytes of the contents of the url.

    Only FILE urls (`...drive.google.com/file/d/{file_id}...`, `/open?id=`, and the
    already-direct `/uc?...id=` and `drive.usercontent.google.com/download?id=` forms)
    can be downloaded. A *folder* url, or a Google Workspace document (docs, sheets,
    slides, forms), raises `ShareLinkResolutionError` -- see
    `google_drive_download_url`.

    For a file too large for its virus scan, Drive answers with a page asking to confirm.
    With `skip_virus_scan_confirmation_page=True` (what `graze` uses) the confirmation is
    followed, and any other page of Drive's (sign in, over quota) raises
    `ContentKindMismatch`. By default you get whatever Drive answers, page included.
    """
    _download_kwargs = dict(chk_size=chk_size, user_agent=user_agent)
    download_url = google_drive_download_url(url)
    if not skip_virus_scan_confirmation_page:
        return download_url_contents(download_url, file, **_download_kwargs)

    _download_kwargs["check_response"] = _refuse_host_page_of(url)
    try:
        return download_url_contents(download_url, file, **_download_kwargs)
    except _HostPage as refusal:
        page_html = refusal.page.decode("utf-8", "replace")
        try:
            confirmed_url = url_with_virus_scan_confirmation_token(
                download_url, page_html
            )
        except ValueError:  # not the confirmation page
            raise refusal from None
    return download_url_contents(confirmed_url, file, **_download_kwargs)


class _DownloadForm(HTMLParser):
    """The `action` and the input `fields` of the "Download anyway" form of Drive's page."""

    def __init__(self, page_html: str) -> None:
        super().__init__()
        self.action, self.fields, self._inside = "", {}, False
        self.feed(page_html)

    def handle_starttag(self, tag, attrs) -> None:
        """Read the form, and the inputs in it."""
        attrs = dict(attrs)
        if tag == "form" and attrs.get("id") == "download-form":
            self.action, self._inside = attrs.get("action") or "", True
        elif tag == "input" and self._inside and attrs.get("name"):
            self.fields[attrs["name"]] = attrs.get("value") or ""

    def handle_endtag(self, tag) -> None:
        """Stop at the end of the form."""
        if tag == "form":
            self._inside = False


def _url_of_confirmation_form(page_html: str) -> str | None:
    """Where the "Download anyway" form of Drive's page leads; None if not to Drive."""
    form = _DownloadForm(page_html)
    url = f"{form.action}?{urlencode(form.fields)}"
    if not url.startswith("https://"):
        return None
    resolved = resolve_share_url(url)
    is_download = resolved.download_endpoint and resolved.direct_url == url
    return url if is_download and resolved.provider == "google_drive" else None


def url_with_virus_scan_confirmation_token(url, page_html):
    """The url that confirms the download ``page_html`` (Google Drive's virus-scan page) asks about.

    It is where the page's form leads, or ``url`` with the page's ``confirm`` token appended.
    """
    confirmed_url = _url_of_confirmation_form(page_html)
    if confirmed_url is not None:
        return confirmed_url

    # Use regular expressions to find the confirmation token
    confirm_token_match = re.search(r"confirm=([0-9A-Za-z_\-]+)&", page_html)
    if not confirm_token_match:
        raise ValueError(
            "Could not find the confirmation token for the virus scan page of url: "
            f" {redact_url(url)}."
        )

    confirmation_token = confirm_token_match.group(1)

    # Construct the URL with the confirmation token
    return url + "&confirm=" + confirmation_token


# --------------------- OneDrive ---------------------

is_onedrive_url = is_share_url_of("onedrive")


# --------------------- Special URLS ---------------------

# Note: Add/edit default special url routes here.
# The predicates come from the `graze.share_links` registry -- that module is the single
# place a provider is described, so adding one there is enough to recognise it here.
# `download_from_share_link` covers every provider whose resolution is "rewrite the URL,
# then GET it"; providers needing more (Google Drive's virus-scan interstitial) get their
# own downloader. OneDrive is routed on purpose even though graze cannot resolve it: the
# route raises a message saying so, where falling through to a plain GET would silently
# store a login page as if it were the asset.
special_url_routes = {
    is_dropbox_url: download_from_share_link,
    is_google_drive_url: partial(
        download_from_google_drive, skip_virus_scan_confirmation_page=True
    ),
    is_onedrive_url: download_from_share_link,
}


def add_special_url_route(condition, url_download_func) -> None:
    """
    Add a special url route, i.e. a function that downloads a url's contents
    for a specific condition on the url.
    """
    special_url_routes.update({condition: url_download_func})


def is_special_url(url: str) -> bool:
    """Check if a url is a special url, i.e. if it has a special url route."""
    for _is_special_url in special_url_routes:
        if _is_special_url(url):
            return True
    return False


def download_from_special_url(
    url: str, file=None, chk_size=DFLT_CHK_SIZE, user_agent=DFLT_USER_AGENT
):
    """Download a url's contents, using a special url route."""
    kwargs = dict(chk_size=chk_size, user_agent=user_agent)
    for is_special_url, download_func in special_url_routes.items():
        if is_special_url(url):
            return download_func(url, file, **kwargs)
    raise ValueError(f"Unsupported url: {url}")
