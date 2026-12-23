> built 2026-12-23 13:16 UTC from 56d9fa9 (master) · graze 0.1.64. Details: build_info.json

# index.html.md

# graze

Cache (a tiny part of) the internet. `graze` is a URL-to-bytes download cache for Python: ask for a URL and get its contents, downloaded once and kept locally, with no hand-written save-and-exists-check code. It is also a `MutableMapping`, so a cache is a dict you can list, read and delete from.

## Install

```default
pip install graze
```

## Quick example

```python
from graze import graze

url = "https://raw.githubusercontent.com/thorwhalen/graze/master/README.md"
content = graze(
    url
)  # bytes: downloaded the first time, read from the local cache after that
```

Ask for the same URL again and `graze` returns the local copy without touching the network. It’s the easiest way to separate *getting* data from the internet from *keeping* it.

Prefer a dict? `Graze` is the same thing as a `MutableMapping` of `url -> bytes`, caching under `~/.cache/graze` by default:

```python
from graze import Graze

g = Graze()
list(g)  # [] the first time: nothing cached yet
content = g[url]  # downloads and caches
type(content)  # bytes
```

A key in `g` means you have a local copy of those contents. The file path isn’t really `https://...` but `rootdir/https/...`; you only need that if you fetch the file with something other than graze.

Asking again returns the local copy without touching the internet:

```python
content_2 = g[url]
assert content_2 == content
```

For a fresh copy, delete the key, as you would from a dict:

```python
del g[url]
```

## Understanding graze: Function and Class

Now that you’ve seen `graze` in action, let’s dive deeper into how it works and what options you have to tailor it to your needs.

## The `graze()` function: The core function

At the heart of the package is the `graze()` function. It’s simple: give it a URL, and it gives you back the contents as bytes. It caches those bytes locally so the next time you ask for the same URL, you get instant access without hitting the network again.

```python
from graze import graze

# First call downloads and caches
content = graze("https://example.com/data.json")

# Second call uses cached version
content_again = graze("https://example.com/data.json")
```

### Where does it cache?

By default, `graze()` stores files in `~/.cache/graze` (honoring `$XDG_CACHE_HOME`), but you have full control over this through the `cache` parameter:

```python
# Cache to a specific folder
content = graze(url, cache="~/my_project/cache")

# Or use a specific filepath (cache defaults to None automatically)
content = graze(url, cache_key="~/data/specific_file.json")

# Or even use a dict for in-memory caching!
my_cache = {}
content = graze(url, cache=my_cache, cache_key="data.json")
```

The `cache` parameter accepts:

- `None` (default): Uses `~/.cache/graze` as the cache folder
- A string path: Any folder where you want files cached
- A `MutableMapping` (like dict or `dol.Files`): Custom storage backend

### Controlling the cache key

The `cache_key` parameter determines what key is used in your cache. By default, URLs are converted to safe filesystem paths, but you can customize this:

```python
# Auto-generated key (default)
content = graze("https://example.com/data.json")

# Explicit cache key
content = graze("https://example.com/data.json", cache_key="my_data.json")


# Use a function to generate keys
def url_to_key(url):
    return url.split("/")[-1]  # Just use filename


content = graze("https://example.com/data/file.json", cache_key=url_to_key)

# Or provide a full filepath (makes cache default to None)
content = graze("https://example.com/data.json", cache_key="~/my_data/important.json")
```

### Keeping data fresh

What if the data at your URL changes? `graze` offers two powerful refresh strategies:

**Time-based refresh with `max_age`:**

```python
# Re-download if cached data is older than 1 hour (3600 seconds)
content = graze(url, max_age=3600)

# Or for a whole day
content = graze(url, max_age=86400)
```

The age is that of the cached file, wherever your `cache` keeps it. A cache without files (a `dict`) has no ages, so nothing in it expires.

**Custom refresh logic with `refresh`:**

```python
# Always re-download
content = graze(url, refresh=True)


# Or use a function for complex logic
def should_refresh(cache_key, url):
    # Your custom logic here
    return some_condition


content = graze(url, refresh=should_refresh)
```

### Custom data sources

By default, `graze` uses `requests` to fetch URLs, but you can plug in any data source:

```python
from graze import graze, Internet


# Use a custom fetcher function
def my_fetcher(url):
    # Your custom logic (must return bytes)
    return response_bytes


content = graze(url, source=my_fetcher)

# Or use an object with __getitem__
content = graze(url, source=Internet(timeout=30))
```

### Getting notified of downloads

Want to know when `graze` is actually hitting the network?

```python
# Simple notification
content = graze(url, key_ingress=lambda k: print(f"Downloading {k}..."))

# Or get fancy with logging
import logging

logger = logging.getLogger(__name__)
content = graze(url, key_ingress=lambda k: logger.info(f"Fetching fresh data from {k}"))
```

A `key_ingress` that returns a URL changes what is downloaded; one that returns nothing, like these, does not.

### Other useful parameters

```python
# Get the cache key/filepath instead of contents
filepath = graze(url, return_key=True)
```

## The `Graze` class: The dict-like cache interface

While the `graze()` function is great for one-off fetches, the `Graze` class gives you a convenient dict-like interface to browse and manage your cached data.

```python
from graze import Graze

# Create your cache interface
g = Graze("~/my_cache")

# It's a mapping - use it like a dict!
urls = list(g)  # See what you've cached
content = g[url]  # Get contents (downloads if not cached)
url in g  # Check if cached
len(g)  # Count cached items
del g[url]  # Remove from cache
```

The beauty of `Graze` is that it makes your cache feel like a dictionary where the keys are URLs and the values are the byte contents. Under the hood, it’s using the `graze()` function for all the heavy lifting.

### Configuring your Graze instance

`Graze` accepts similar parameters to `graze()`, but they apply to all operations:

```python
from graze import Graze, Internet

g = Graze(
    rootdir="~/my_cache",  # Where to cache
    source=Internet(timeout=30),  # Custom source
    key_ingress=lambda k: print(f"Fetching {k}"),  # Download notifications
)

# Now all operations use these settings
content = g["https://example.com/data.json"]
```

### Working with filepaths

Sometimes you need the actual filepath where data is cached:

```python
# Get filepaths instead of contents
g = Graze("~/cache", return_filepaths=True)
filepath = g[url]  # Returns path string instead of bytes

# Or get filepath on demand
g = Graze("~/cache")
filepath = g.filepath_of(url)
content = g[url]  # Still gets contents normally
```

### When you need TTL (time-to-live) caching

For data that changes periodically, use `GrazeWithDataRefresh`:

```python
from graze import GrazeWithDataRefresh

# Re-fetch if data is older than 1 hour
g = GrazeWithDataRefresh(
    rootdir="~/cache",
    time_to_live=3600,  # seconds
    on_error="ignore",  # Return stale data if refresh fails
)

content = g[url]  # Fresh data (or cached if recent enough)
```

The `on_error` parameter controls what happens when refresh fails:

- `'ignore'`: Silently return stale cached data
- `'warn'`: Warn but return stale data
- `'raise'`: Raise the error
- `'warn_and_return_local'`: Warn and return stale data

### Advanced cache backends

Want to cache to something other than files? Use any `MutableMapping`:

```python
from dol import Files

# Files gives you a dict-like interface to a filesystem
cache = Files("~/cache")
g = Graze(cache)  # Now using Files instead of plain folder

# Or use an in-memory dict for temporary caching
cache = {}
g = Graze(cache)
```

## Choosing between `graze()` and `Graze`

Use the **`graze()` function** when:

- You’re fetching a single URL
- You want different settings per fetch
- You prefer a functional style

Use the **`Graze` class** when:

- You want a dict-like interface to your cache
- You’re working with multiple URLs with consistent settings
- You need to browse, count, or manage cached items
- You want to check what’s cached before fetching

## Q&A

## The pages I need to slurp need to be rendered, can I use selenium of other such engines?

Sure!

We understand that sometimes you might have special slurping needs – such
as needing to let the JS render the page fully, and/or extract something
specific, in a specific way, from the page.

Selenium is a popular choice for these needs.

`graze` doesn’t install selenium for you, but if you’ve done that, you just
need to specify a different `Internet` object for `Graze` to source from,
and to make an internet object, you just need to specify what a
`url_to_contents` function that does exactly what it says.

Note that the contents need to be returned in bytes for `Graze` to work.

If you want to use some of the default `selenium` `url_to_contents` functions
to make an `Internet` (we got Chrome, Firefox, Safari, and Opera),
you go ahead! here’s an example using the default Chrome driver
(again, you need to have the driver installed already for this to work;
see https://selenium-python.readthedocs.io/):

```python
from graze import Graze, url_to_contents, Internet

g = Graze(source=Internet(url_to_contents=url_to_contents.selenium_chrome))
```

And if you’ll be using it often, just do:

```python
from graze import Graze, url_to_contents, Internet
from functools import partial

my_graze = partial(
    Graze,
    rootdir="a_specific_root_dir_for_your_project",
    source=Internet(url_to_contents=url_to_contents.selenium_chrome),
)

# and then you can just do
g = my_graze()
# and get on with the fun...
```

## What if I want a fresh copy of the data?

Classic caching problem.
You like the convenience of having a local copy, but then how do you keep in sync with the data source if it changes?

See the “Keeping data fresh” section above for comprehensive coverage of refresh strategies. In brief:

If you KNOW the source data changed and want to sync, it’s easy. You delete the local copy
(like deleting a key from a dict: `del g[url]`)
and you try to access it again.
Since you don’t have a local copy, it will get one from the `url` source.

For automatic refresh, you have several options:

**Time-based (TTL) refresh:**

```python
from graze import graze

# Re-download if cached data is older than an hour
content_bytes = graze(url, max_age=3600)
```

**Or use `GrazeWithDataRefresh` for dict-like TTL caching:**

```python
from graze import GrazeWithDataRefresh

g = GrazeWithDataRefresh(time_to_live=3600, on_error="ignore")
content = g[url]
```

**Custom refresh logic:**

```python
# Always refresh
content = graze(url, refresh=True)


# Or use a custom function
def should_refresh(cache_key, url):
    return your_logic_here


content = graze(url, refresh=should_refresh)
```

## Can I make graze notify me when it gets a new copy of the data?

Sure! Just specify a `key_ingress` function when you make your `Graze` object, or
call `graze`. This function will be called on the key (the url) just before contents
are being downloaded from the internet. The typical function would be:

```python
key_ingress = lambda key: print(f"Getting {key} from the internet")
```

## Does graze work for dropbox (and drive, and onedrive) share links?

A *share link* is what you copy out of Dropbox or Google Drive. It is **not** a
download URL — fetching it usually gets you an HTML preview page. `graze.share_links`
turns one into a description of what it actually denotes, with no network access at all:

```python
from graze import resolve_share_url, direct_download_url

r = resolve_share_url("https://www.dropbox.com/scl/fo/q7x/AAB?rlkey=zz&dl=0")
r.provider  # 'dropbox'
r.kind  # <ShareLinkKind.ARCHIVE: 'archive'>  -- a folder, i.e. a ZIP
r.direct_url  # '...?rlkey=zz&dl=1'  (dl=1 forced; every other param kept verbatim)
```

`dl=1` is forced because `dl=0` is **User-Agent dependent** — the same folder link
served a 31 KB zip to one client and 224 KB of HTML to another. Normalizing is a
correctness requirement, not a nicety.

`graze` uses this automatically: a Dropbox link is resolved before it is fetched.

Two things worth knowing:

**A folder link is a ZIP** — dropbox sends the data as an archive, **even if there’s
only one file in it** — so `kind == 'archive'` means “expand me”, not “here’s your
asset”:

```python
def zip_store_of_dropbox_url(dropbox_url: str):
    """Get a key-value perspective of the (folder) contents
    of the zip a dropbox url gets you"""
    from graze import graze
    from dol import FilesOfZip

    return FilesOfZip(graze(dropbox_url))


def filebytes_of_dropbox_url(dropbox_url: str, assert_only_one_file=True):
    """Get the bytes of the first file in a zip that a dropbox url gives you"""
    zip_store = zip_store_of_dropbox_url(dropbox_url)
    zip_filepaths = iter(zip_store)
    first_filepath = next(zip_filepaths)
    if assert_only_one_file:
        assert next(zip_filepaths, None) is None, f"More than one file in {dropbox_url}"
    return zip_store[first_filepath]
```

**Some links have no download URL at all, and graze says so** rather than guessing —
a Google Drive *folder* needs the Drive API, a Google Workspace document has to be
exported (in a format only you can choose), and OneDrive’s contract hasn’t been
measured yet. Those raise `ShareLinkResolutionError`, carrying the reason:

```python
direct_download_url("https://drive.google.com/drive/folders/1AbCdEf")
# ShareLinkResolutionError: Cannot resolve this google_drive link ... enumerating a
# folder needs the Drive API (files.list with q="'1AbCdEf' in parents") and a credential.
```

**A page of the host’s is not taken for the file.** When Dropbox or Drive answers the link
of a file or a folder with a web page of its own (sign in, deleted, over quota), `graze` raises
`ContentKindMismatch` instead of caching the page. Drive’s “can’t scan this file for
viruses” page, which large files get, is followed to the file.

Adding a provider takes no core edits — register an adapter:

```python
from graze import add_share_link_resolver, ResolvedShareLink, ShareLinkKind


def resolve_my_host(url):
    if url.startswith("https://my.host/dl/"):
        return ResolvedShareLink(
            url=url,
            provider="my_host",
            kind=ShareLinkKind.FILE,
            direct_url=url + "?raw=1",
        )
    # returning None means "not mine" -- the next adapter gets a turn


add_share_link_resolver("my_host", resolve_my_host)
```

## Can I safely fetch a URL that someone else gave me?

Yes, with `guarded_fetch`. A URL from a user, an LLM tool call or a webhook can point at `localhost`, a private network or cloud metadata (`169.254.169.254`): a server-side request forgery. `guarded_fetch` allows only `http`/`https` on ports 80/443, resolves the host **once**, refuses it unless **every** address is public, and then connects to exactly the address it checked (the `Host` header and TLS name stay the original). A DNS answer that changes between the check and the connect (DNS rebinding) therefore changes nothing. Every redirect hop goes through the same check, and the fetch has a wall-clock budget and a byte cap. Error messages name a link by scheme, host and first path segment only (`redact_url`) and never carry a resolved address, so they are safe to show; the full `url` and the refused `address` are attributes of the exception.

```python
from graze import guarded_fetch, guarded_open, graze

body = guarded_fetch("https://example.com/data.json")  # bytes
guarded_fetch("http://169.254.169.254/latest/meta-data/")  # raises UnsafeTarget

# Stream a large body, and see where it actually came from
with guarded_open(url, max_bytes=500 * 2**20, timeout=600) as response:
    print(response.url, response.address, response.headers["Content-Type"])
    for chunk in response.iter_chunks():
        ...

# It is a fetcher like any other, so graze can cache through it
content = graze(url, source=guarded_fetch)

# Only the check, no connection: for a URL you validate when stored, or hand to another fetcher
from graze import check_target

check_target(
    "https://example.com/data.json"
)  # the checked addresses, or raises UnsafeTarget
```

Everything is a keyword argument: `allow_schemes`, `allow_ports` (`None` for any), `max_redirects`, `timeout`, `max_bytes`, and the seams `is_allowed_address` (the address policy; pass an allow-list to reach a LAN host from a self-hosted deployment), `resolver` (a fake one makes tests offline) and `ssl_context`. It uses the standard library only and ignores proxy settings on purpose, since a proxy would resolve the host itself.

## How do I use tiny_url?

`tiny_url` is a convenience utility that shortens long URLs, making them easier to work with in demos, notebooks, and testing. It’s especially useful when you’re working with GitHub raw content URLs or other lengthy URLs.

**Basic usage:**

```python
from graze import tiny_url

url = "https://raw.githubusercontent.com/thorwhalen/graze/refs/heads/master/README.md"
short_url = tiny_url(url)
print(short_url)  # Much shorter!
```

**Encoding and decoding:**

`tiny_url` works like a codec with `encode` and `decode` methods:

```python
# Encoding (shortening)
encoded_url = tiny_url.encode(url)  # Same as tiny_url(url)

# Decoding (getting original URL back)
original_url = tiny_url.decode(encoded_url)
assert original_url == url
```

This is particularly useful when:

- Working in Jupyter notebooks with long URLs
- Creating cleaner demos and examples
- Testing with URLs that would clutter your code
- Sharing code snippets where URL readability matters

# Further Notes

## New url-to-path mapping

`graze` used to have a more straightforward url-to-local_filepath mapping,
but it ended up being problematic: In a nutshell,
if you slurp `abc.com` and it goes to a file of that name,
where is `abc.com/data.zip` supposed to go (`abc.com` needs to be a folder
in that case).See [issue](https://github.com/thorwhalen/graze/issues/1).

It’s with a heavy heart that I changed the mapping to one that was still
straightforward, but has the disadvantage of mapping all files to the
same file name, without extension.

Hopefully a better solution will show up soon.

If you already have graze files from the old way, you can
use the `change_files_to_new_url_to_filepath_format` function to change these
to the new format.


# api.html.md

# API reference

| [`graze`](_autosummary/graze.html.md#module-graze)   | Getting stuff from the internet (and caching locally, automatically)   |
|-----------------------------------------------------------------------|------------------------------------------------------------------------|


# _autosummary/graze.html.md

# graze

Getting stuff from the internet (and caching locally, automatically)

### Modules

| [`base`](_autosummary/graze.base.html.md#module-graze.base)                           | Base functionality                                                                                 |
|---------------------------------------------------------------------------------------------------|----------------------------------------------------------------------------------------------------|
| [`content_kind`](_autosummary/graze.content_kind.html.md#module-graze.content_kind)           | What the bytes actually turned out to be — magic-byte sniffing and kind assertion.                 |
| [`graze_exceptional`](_autosummary/graze.graze_exceptional.html.md#module-graze.graze_exceptional) | Exceptional URLs for Graze                                                                         |
| [`guarded`](_autosummary/graze.guarded.html.md#module-graze.guarded)                     | Guarded fetch with a pinned transport — an SSRF-safe GET for caller-supplied URLs.                 |
| [`media`](_autosummary/graze.media.html.md#module-graze.media)                         | Fetch one media file from a URL someone pasted: share link resolved, fetch guarded, bytes checked. |
| [`share_links`](_autosummary/graze.share_links.html.md#module-graze.share_links)             | Pure (network-free) resolution of cloud share links to direct-download URLs.                       |
| [`util`](_autosummary/graze.util.html.md#module-graze.util)                           | Utils                                                                                              |


# _autosummary/graze.base.html.md

# graze.base

Base functionality

### Functions

| `DFLT_URL_TO_CONTENT`(url[, response_func])                                                          |                                                                                                                               |
|------------------------------------------------------------------------------------------------------|-------------------------------------------------------------------------------------------------------------------------------|
| [`graze`](_autosummary/graze.base.html.md#graze.base.graze)(url[, cache, cache_key, source, ...])         | Get the contents of the url (persisting the results in a local file or cache, for next time you'll ask for it)                |
| [`key_egress_print_downloading_message`](_autosummary/graze.base.html.md#graze.base.key_egress_print_downloading_message)(url)           | Print a message saying `url` is being downloaded, and return `url` unchanged.                                                 |
| [`key_egress_print_downloading_message_with_size`](_autosummary/graze.base.html.md#graze.base.key_egress_print_downloading_message_with_size)(url) | Like `key_egress_print_downloading_message`, also showing the content size when the server reports it.                        |
| [`localpath_to_url`](_autosummary/graze.base.html.md#graze.base.localpath_to_url)(path)                              | The URL a cached relative path stands for, whichever separator the platform lists it with.                                    |
| [`return_contents`](_autosummary/graze.base.html.md#graze.base.return_contents)(filepath, contents, url)            | Egress for `Graze`-like stores: return the `contents` (ignoring `filepath` and `url`).                                        |
| [`return_filepath`](_autosummary/graze.base.html.md#graze.base.return_filepath)(filepath, contents, url)            | Egress for `Graze`-like stores: return the `filepath` (ignoring `contents` and `url`).                                        |
| [`selenium_url_to_contents`](_autosummary/graze.base.html.md#graze.base.selenium_url_to_contents)(url[, ...])                | Function to get contents from a url, using selenium.                                                                          |
| [`url_to_file_download`](_autosummary/graze.base.html.md#graze.base.url_to_file_download)(url[, filepath, ...])          | Helper to make a url-to-file download functions (using partial).                                                              |
| [`url_to_filepath`](_autosummary/graze.base.html.md#graze.base.url_to_filepath)(url[, rootdir, download])           | Get the file path for the url.                                                                                                |
| [`url_to_localpath`](_autosummary/graze.base.html.md#graze.base.url_to_localpath)(url)                               | The relative path `url` is cached under: `/`-separated on every platform (Windows accepts it), because it is made from a URL. |

### Classes

| [`Gettable`](_autosummary/graze.base.html.md#graze.base.Gettable)(\*args, \*\*kwargs)                      | Protocol for objects with \_\_getitem_\_ method.                                                        |
|----------------------------------------------------------------------------------------------------|---------------------------------------------------------------------------------------------------------|
| [`Graze`](_autosummary/graze.base.html.md#graze.base.Graze)(self[, rootdir, source, key_ingress, ...])  | A data access object that will get data from the internet if it's not already stored locally.           |
| [`GrazeBase`](_autosummary/graze.base.html.md#graze.base.GrazeBase)([cache, source, key_ingress, ...])      | Base class for Graze that wraps the graze() function.                                                   |
| [`GrazeWithDataRefresh`](_autosummary/graze.base.html.md#graze.base.GrazeWithDataRefresh)(self[, rootdir, ...])        | A `Graze` that re-downloads a url's contents once the cached copy is older than `time_to_live` seconds. |
| [`Internet`](_autosummary/graze.base.html.md#graze.base.Internet)([url_to_contents, url_to_file_download]) | The default source of a `Graze`: gets the contents (or a file download) of a url off the internet.      |
| [`LocalFiles`](_autosummary/graze.base.html.md#graze.base.LocalFiles)([rootdir])                             | Store to read/write/delete local files, creating directories on write.                                  |
| [`LocalGrazed`](_autosummary/graze.base.html.md#graze.base.LocalGrazed)([rootdir])                            | LocalFiles using url as keys                                                                            |
| [`url_to_contents`](_autosummary/graze.base.html.md#graze.base.url_to_contents)()                                 | A place to contain url_to_contents functions.                                                           |

### Exceptions

| [`RequestFailure`](_autosummary/graze.base.html.md#graze.base.RequestFailure)   | To be used when the request to get the contents of a url failed   |
|-------------------------------------------------------------------|-------------------------------------------------------------------|

### *class* graze.base.Gettable(\*args, \*\*kwargs)

Bases: [`Protocol`](https://docs.python.org/3/library/typing.html#typing.Protocol)

Protocol for objects with \_\_getitem_\_ method.

### *class* graze.base.Graze(self, rootdir='/home/runner/.cache/graze', source=<graze.base.Internet object>, \*, key_ingress=None, return_filepaths=False)

Bases: [`GrazeBase`](_autosummary/graze.base.html.md#graze.base.GrazeBase)

A data access object that will get data from the internet if it’s not
already stored locally.

The interface of `Graze` instances is a `typing.Mapping` (i.e. `dict`-like).
When you list (or iterate over) keys, you’ll get the urls
whose contents are stored locally.
When you get a value, you’ll get the contents of the url (in bytes).
`Graze` will first look if the contents are stored locally, and return that,
if not it will get the contents from the internet and store it locally,
then return those bytes.

This class now extends GrazeBase and delegates most work to the graze() function.

#### filepath_of(url)

Get the filepath of where graze stored (or would store) the contents for a url locally.

* **Return type:**
  [`str`](https://docs.python.org/3/builtins/stdtypes.html#str)

#### filepath_of_url_downloading_if_necessary(url)

Get the file path for the url, downloading contents before hand if necessary.

Use case:

Sometimes you need to specify a filepath as a resource for some python object.
For example, some font definition file, or configuration file, or such.
You can provide the file for the user, or can tell them where they can find
such a file if needed…
Use `filepath_of_url_downloading_if_necessary` to get that local filepath,
ensuring that the data is there before hand.

### *class* graze.base.GrazeBase(cache=None, \*, source=None, key_ingress=None, url_to_cache_key=<function url_to_localpath>, cache_key_to_url=<function localpath_to_url>, refresh=False)

Bases: [`MutableMapping`](https://docs.python.org/3/library/collections.abc.html#collections.abc.MutableMapping)

Base class for Graze that wraps the graze() function.

This class provides a MutableMapping interface (dict-like) where:

- Keys are URLs
- Values are the contents of those URLs (bytes)
- Items are cached locally (in folder, Files, or dict)

The key design principle: All actual work is delegated to the graze() function.
This class just provides the Mapping interface and state management.

* **Parameters:**
  * **cache** ([`Union`](https://docs.python.org/3/library/typing.html#typing.Union)[[`str`](https://docs.python.org/3/builtins/stdtypes.html#str), [`MutableMapping`](https://docs.python.org/3/library/collections.abc.html#collections.abc.MutableMapping), [`None`](https://docs.python.org/3/builtins/constants.html#None)]) – 

    Where to cache contents. Can be:
    - str: folder path for file-based caching
    - MutableMapping: custom cache (e.g., Files, dict)
    - None: uses DFLT_GRAZE_DIR
  * **source** ([`Union`](https://docs.python.org/3/library/typing.html#typing.Union)[[`Callable`](https://docs.python.org/3/library/collections.abc.html#collections.abc.Callable), [`Gettable`](_autosummary/graze.base.html.md#graze.base.Gettable)]) – Where to get contents if not cached. Defaults to Internet().
  * **key_ingress** ([`Callable`](https://docs.python.org/3/library/collections.abc.html#collections.abc.Callable) | [`None`](https://docs.python.org/3/builtins/constants.html#None)) – Function to call on URL before downloading.
  * **url_to_cache_key** ([`Callable`](https://docs.python.org/3/library/collections.abc.html#collections.abc.Callable)[[[`str`](https://docs.python.org/3/builtins/stdtypes.html#str)], [`str`](https://docs.python.org/3/builtins/stdtypes.html#str)]) – Function to convert URL to cache key.
    Defaults to url_to_localpath.
  * **cache_key_to_url** ([`Callable`](https://docs.python.org/3/library/collections.abc.html#collections.abc.Callable)[[[`str`](https://docs.python.org/3/builtins/stdtypes.html#str)], [`str`](https://docs.python.org/3/builtins/stdtypes.html#str)]) – Function to convert cache key back to URL.
    Defaults to localpath_to_url.

### Examples

```pycon
>>> # With folder cache (default)
>>> g = GrazeBase(cache='~/my_cache')
>>> content = g['http://example.com/data.json']
```

```pycon
>>> # With Files cache
>>> from dol import Files
>>> g = GrazeBase(cache=Files('~/cache'))
```

```pycon
>>> # With dict cache (in-memory)
>>> g = GrazeBase(cache={})
```

### *class* graze.base.GrazeWithDataRefresh(self, rootdir='/home/runner/.cache/graze', source=<graze.base.Internet object>, \*, key_ingress=None, return_filepaths=False)

Bases: [`Graze`](_autosummary/graze.base.html.md#graze.base.Graze)

A `Graze` that re-downloads a url’s contents once the cached copy is older than `time_to_live` seconds.

### *class* graze.base.Internet(url_to_contents=<function url_to_contents.requests_get>, url_to_file_download=None)

Bases: [`object`](https://docs.python.org/3/builtins/functions.html#object)

The default source of a `Graze`: gets the contents (or a file download) of a url off the internet.

#### download_to_file(url, file=None)

Download the contents of the url to the given filepath

### *class* graze.base.LocalFiles(rootdir='/home/runner/.cache/graze')

Bases: `Store`

Store to read/write/delete local files, creating directories on write.

#### is_valid_key(k, \*args, \_\_name='is_valid_key', \*\*kwargs)

`is_valid_key` on the inner key – see `mk_relative_path_store`.

#### validate_key(k, \*args, \_\_name='validate_key', \*\*kwargs)

`validate_key` on the inner key – see `mk_relative_path_store`.

### *class* graze.base.LocalGrazed(rootdir='/home/runner/.cache/graze')

Bases: `Store`

LocalFiles using url as keys

#### is_valid_key(k, \*args, \_\_name='is_valid_key', \*\*kwargs)

`is_valid_key` on the inner key – see `mk_relative_path_store`.

#### validate_key(k, \*args, \_\_name='validate_key', \*\*kwargs)

`validate_key` on the inner key – see `mk_relative_path_store`.

### *exception* graze.base.RequestFailure

Bases: [`RuntimeError`](https://docs.python.org/3/builtins/exceptions.html#RuntimeError)

To be used when the request to get the contents of a url failed

### graze.base.graze(url, cache=None, `*`, cache_key=None, source=None, key_ingress=None, refresh=False, max_age=None, return_key=False, rootdir=None, return_filepaths=None)

Get the contents of the url (persisting the results in a local file or cache,
for next time you’ll ask for it)

* **Parameters:**
  * **url** ([`str`](https://docs.python.org/3/builtins/stdtypes.html#str)) – The url to download from
  * **cache** ([`Union`](https://docs.python.org/3/library/typing.html#typing.Union)[[`str`](https://docs.python.org/3/builtins/stdtypes.html#str), [`MutableMapping`](https://docs.python.org/3/library/collections.abc.html#collections.abc.MutableMapping), [`None`](https://docs.python.org/3/builtins/constants.html#None)]) – 

    Where to store the contents. Can be:
    - None: use DFLT_GRAZE_DIR as folder path (unless cache_key is full filepath)
    - str: folder path for file-based caching
    - MutableMapping: custom cache object (e.g., Files, dict)
  * **cache_key** ([`Union`](https://docs.python.org/3/library/typing.html#typing.Union)[[`str`](https://docs.python.org/3/builtins/stdtypes.html#str), [`Callable`](https://docs.python.org/3/library/collections.abc.html#collections.abc.Callable), [`None`](https://docs.python.org/3/builtins/constants.html#None)]) – 

    The key to use in the cache. Can be:
    - None: auto-generate using url_to_localpath
    - str: explicit cache key (or full filepath if starts with / or ~)
    - Callable: function to generate cache key from url
  * **source** ([`Union`](https://docs.python.org/3/library/typing.html#typing.Union)[[`Callable`](https://docs.python.org/3/library/collections.abc.html#collections.abc.Callable), [`Gettable`](_autosummary/graze.base.html.md#graze.base.Gettable)]) – 

    Where to get the contents from if not cached. Can be:
    - None: use default Internet() instance
    - Callable: function that takes url and returns contents
    - Gettable: object with \_\_getitem_\_ method
  * **key_ingress** ([`Callable`](https://docs.python.org/3/library/collections.abc.html#collections.abc.Callable) | [`None`](https://docs.python.org/3/builtins/constants.html#None)) – Function to call on the url before downloading.
    Typically used to notify user that download is happening. If it returns None
    (a print or a logger call does), the url is downloaded as it is.
  * **refresh** ([`Union`](https://docs.python.org/3/library/typing.html#typing.Union)[[`bool`](https://docs.python.org/3/builtins/functions.html#bool), [`Callable`](https://docs.python.org/3/library/collections.abc.html#collections.abc.Callable)]) – 

    Whether to re-download even if cached. Can be:
    - bool: True to always refresh, False to use cache if available
    - Callable: function(cache_key, url) -> bool to decide dynamically
  * **max_age** ([`int`](https://docs.python.org/3/builtins/functions.html#int) | [`float`](https://docs.python.org/3/builtins/functions.html#float) | [`None`](https://docs.python.org/3/builtins/constants.html#None)) – If not None, number of seconds cached data is considered fresh.
    If cached data is older, it will be re-downloaded. Cannot be used with refresh.
    The age is that of the cached file, so it has no effect on a cache without files
    (a dict): what is there never expires.
  * **return_key** ([`bool`](https://docs.python.org/3/builtins/functions.html#bool)) – If True, return the cache_key instead of contents.
  * **rootdir** ([`Optional`](https://docs.python.org/3/library/typing.html#typing.Optional)[[`str`](https://docs.python.org/3/builtins/stdtypes.html#str)]) – (DEPRECATED) Use ‘cache’ instead. Folder path for caching.
  * **return_filepaths** ([`Optional`](https://docs.python.org/3/library/typing.html#typing.Optional)[[`bool`](https://docs.python.org/3/builtins/functions.html#bool)]) – (DEPRECATED) Use ‘return_key’ instead.

### Examples

```pycon
>>> # Basic usage - caches to default directory
>>> content = graze('http://example.com/data.json')
```

```pycon
>>> # Cache to specific folder
>>> content = graze('http://example.com/data.json', cache='~/my_cache')
```

```pycon
>>> # Cache to specific file (cache defaults to None automatically)
>>> content = graze('http://example.com/data.json', cache_key='~/data/my_data.json')
```

```pycon
>>> # Use custom cache object
>>> from dol import Files
>>> my_cache = Files('~/cache')
>>> content = graze('http://example.com/data.json', cache=my_cache, cache_key='data.json')
```

```pycon
>>> # Force refresh
>>> content = graze('http://example.com/data.json', refresh=True)
```

```pycon
>>> # Conditional refresh based on age
>>> content = graze('http://example.com/data.json', max_age=3600)
```

### graze.base.key_egress_print_downloading_message(url)

Print a message saying `url` is being downloaded, and return `url` unchanged.

* **Return type:**
  [`str`](https://docs.python.org/3/builtins/stdtypes.html#str)

### graze.base.key_egress_print_downloading_message_with_size(url)

Like `key_egress_print_downloading_message`, also showing the content size when the server reports it.

* **Return type:**
  [`str`](https://docs.python.org/3/builtins/stdtypes.html#str)

### graze.base.localpath_to_url(path)

The URL a cached relative path stands for, whichever separator the platform lists it with.

A folder without the `_f` suffix keeps its name: caches written on Windows before
keys were `/`-separated have none (they are listed, but fetched again on request).

```pycon
>>> localpath_to_url('http/www.example.com_f/subdir1_f/subdir2_f/file.txt')
'http://www.example.com/subdir1/subdir2/file.txt'
>>> localpath_to_url('https://www.example.com_f/subdir1_f/subdir2_f/file.txt_f/')
'https:/www.example.com/subdir1/subdir2/file.txt/'
>>> localpath_to_url('www.example.com/subdir1_f/subdir2_f/file.txt')
'www.example.com/subdir1/subdir2/file.txt'
```

* **Return type:**
  [`str`](https://docs.python.org/3/builtins/stdtypes.html#str)

### graze.base.return_contents(filepath, contents, url)

Egress for `Graze`-like stores: return the `contents` (ignoring `filepath` and `url`).

* **Return type:**
  [`Union`](https://docs.python.org/3/library/typing.html#typing.Union)[[`bytes`](https://docs.python.org/3/builtins/stdtypes.html#bytes), [`str`](https://docs.python.org/3/builtins/stdtypes.html#str)]

### graze.base.return_filepath(filepath, contents, url)

Egress for `Graze`-like stores: return the `filepath` (ignoring `contents` and `url`).

* **Return type:**
  [`str`](https://docs.python.org/3/builtins/stdtypes.html#str)

### graze.base.selenium_url_to_contents(url, response_func=<function \_dflt_selenium_response_func>, browser='Chrome')

Function to get contents from a url, using selenium.

To work, selenium needs to be installed an setup (browser drivers (default is
Chrome)).

See: [https://selenium-python.readthedocs.io/](https://selenium-python.readthedocs.io/)

* **Parameters:**
  * **url** ([`str`](https://docs.python.org/3/builtins/stdtypes.html#str)) – The url to fetch
  * **response_func** – The function to call on browser object to return html.
    The default is attrgetter(‘page_source’) which just returns the page_source
    attribute. But a custom function can be specified to check for status first,
    or wait a number of seconds, etc.
  * **browser** – 

    If a string, will use it as a `selenium.webdriver` attribute.
    It’s the user’s responsibility to have the necessary drivers for this to
    work. When using a string, a browser is made and closed once the page is
    fetched. This is inefficient if many pages need to be fetched.
    To reuse the same browser, or a browser with specific properties, one
    can specify a already made browser.

    \`\`
    b = selenium.webdriver.Chrome(…)
    my_selenium = functools.partial(url_to_contents.selenium, browser=b)
    \`\`

    When doing so, the browser is made/opened when `b` is made, and
    won’t be closed by `url_to_contents.selenium`.
    It’s up to the user to close it (`b.close()`) when they don’t need it
    anymore.

### *class* graze.base.url_to_contents

Bases: [`object`](https://docs.python.org/3/builtins/functions.html#object)

A place to contain url_to_contents functions. Not meant to be intantiated.
The only reason for it’s existence is to make it easier for a user to choose
available url_to_contents functions using tab suggestions.

The first argument of a url_to_contents function is a URL, and is the only
argument that an Internet object, where these are used, will use.

Any extra arguments in url_to_contents functions are meant to be used with
their defaults or be set by currying (e.g. with `functools.partial`).

For example, one can use a custom `response_func` to get the data in a particular
way, and or wait for a page to load, etc.

#### *static* selenium_chrome(url, response_func=<function \_dflt_selenium_response_func>, \*, browser='Chrome')

Function to get contents from a url, using selenium.

To work, selenium needs to be installed an setup (browser drivers (default is
Chrome)).

See: [https://selenium-python.readthedocs.io/](https://selenium-python.readthedocs.io/)

* **Parameters:**
  * **url** ([`str`](https://docs.python.org/3/builtins/stdtypes.html#str)) – The url to fetch
  * **response_func** – The function to call on browser object to return html.
    The default is attrgetter(‘page_source’) which just returns the page_source
    attribute. But a custom function can be specified to check for status first,
    or wait a number of seconds, etc.
  * **browser** – 

    If a string, will use it as a `selenium.webdriver` attribute.
    It’s the user’s responsibility to have the necessary drivers for this to
    work. When using a string, a browser is made and closed once the page is
    fetched. This is inefficient if many pages need to be fetched.
    To reuse the same browser, or a browser with specific properties, one
    can specify a already made browser.

    \`\`
    b = selenium.webdriver.Chrome(…)
    my_selenium = functools.partial(url_to_contents.selenium, browser=b)
    \`\`

    When doing so, the browser is made/opened when `b` is made, and
    won’t be closed by `url_to_contents.selenium`.
    It’s up to the user to close it (`b.close()`) when they don’t need it
    anymore.

#### *static* selenium_firefox(url, response_func=<function \_dflt_selenium_response_func>, \*, browser='Firefox')

Function to get contents from a url, using selenium.

To work, selenium needs to be installed an setup (browser drivers (default is
Chrome)).

See: [https://selenium-python.readthedocs.io/](https://selenium-python.readthedocs.io/)

* **Parameters:**
  * **url** ([`str`](https://docs.python.org/3/builtins/stdtypes.html#str)) – The url to fetch
  * **response_func** – The function to call on browser object to return html.
    The default is attrgetter(‘page_source’) which just returns the page_source
    attribute. But a custom function can be specified to check for status first,
    or wait a number of seconds, etc.
  * **browser** – 

    If a string, will use it as a `selenium.webdriver` attribute.
    It’s the user’s responsibility to have the necessary drivers for this to
    work. When using a string, a browser is made and closed once the page is
    fetched. This is inefficient if many pages need to be fetched.
    To reuse the same browser, or a browser with specific properties, one
    can specify a already made browser.

    \`\`
    b = selenium.webdriver.Chrome(…)
    my_selenium = functools.partial(url_to_contents.selenium, browser=b)
    \`\`

    When doing so, the browser is made/opened when `b` is made, and
    won’t be closed by `url_to_contents.selenium`.
    It’s up to the user to close it (`b.close()`) when they don’t need it
    anymore.

#### *static* selenium_opera(url, response_func=<function \_dflt_selenium_response_func>, \*, browser='Opera')

Function to get contents from a url, using selenium.

To work, selenium needs to be installed an setup (browser drivers (default is
Chrome)).

See: [https://selenium-python.readthedocs.io/](https://selenium-python.readthedocs.io/)

* **Parameters:**
  * **url** ([`str`](https://docs.python.org/3/builtins/stdtypes.html#str)) – The url to fetch
  * **response_func** – The function to call on browser object to return html.
    The default is attrgetter(‘page_source’) which just returns the page_source
    attribute. But a custom function can be specified to check for status first,
    or wait a number of seconds, etc.
  * **browser** – 

    If a string, will use it as a `selenium.webdriver` attribute.
    It’s the user’s responsibility to have the necessary drivers for this to
    work. When using a string, a browser is made and closed once the page is
    fetched. This is inefficient if many pages need to be fetched.
    To reuse the same browser, or a browser with specific properties, one
    can specify a already made browser.

    \`\`
    b = selenium.webdriver.Chrome(…)
    my_selenium = functools.partial(url_to_contents.selenium, browser=b)
    \`\`

    When doing so, the browser is made/opened when `b` is made, and
    won’t be closed by `url_to_contents.selenium`.
    It’s up to the user to close it (`b.close()`) when they don’t need it
    anymore.

#### *static* selenium_safari(url, response_func=<function \_dflt_selenium_response_func>, \*, browser='Safari')

Function to get contents from a url, using selenium.

To work, selenium needs to be installed an setup (browser drivers (default is
Chrome)).

See: [https://selenium-python.readthedocs.io/](https://selenium-python.readthedocs.io/)

* **Parameters:**
  * **url** ([`str`](https://docs.python.org/3/builtins/stdtypes.html#str)) – The url to fetch
  * **response_func** – The function to call on browser object to return html.
    The default is attrgetter(‘page_source’) which just returns the page_source
    attribute. But a custom function can be specified to check for status first,
    or wait a number of seconds, etc.
  * **browser** – 

    If a string, will use it as a `selenium.webdriver` attribute.
    It’s the user’s responsibility to have the necessary drivers for this to
    work. When using a string, a browser is made and closed once the page is
    fetched. This is inefficient if many pages need to be fetched.
    To reuse the same browser, or a browser with specific properties, one
    can specify a already made browser.

    \`\`
    b = selenium.webdriver.Chrome(…)
    my_selenium = functools.partial(url_to_contents.selenium, browser=b)
    \`\`

    When doing so, the browser is made/opened when `b` is made, and
    won’t be closed by `url_to_contents.selenium`.
    It’s up to the user to close it (`b.close()`) when they don’t need it
    anymore.

### graze.base.url_to_file_download(url, filepath=None, \*, url_to_contents=<function url_to_contents.requests_get>, write_contents_to_file=<function \_write_to_file>, url_to_path=<function url_to_localpath>, overwrite=True, url_egress=None, rootdir='/home/runner/.cache/graze', ensure_dirs=True, read_contents_of_file=<function \_read_file>, return_func=<function return_contents>)

Helper to make a url-to-file download functions (using partial).

* **Parameters:**
  * **url** – The url to download from
  * **filepath** – The local file path to download to. If None, will be derived from url
  * **url_to_contents** ([`Callable`](https://docs.python.org/3/library/collections.abc.html#collections.abc.Callable)[[[`str`](https://docs.python.org/3/builtins/stdtypes.html#str)], [`Union`](https://docs.python.org/3/library/typing.html#typing.Union)[[`bytes`](https://docs.python.org/3/builtins/stdtypes.html#bytes), [`str`](https://docs.python.org/3/builtins/stdtypes.html#str)]]) – The function to get the contents from the url
  * **write_contents_to_file** ([`Callable`](https://docs.python.org/3/library/collections.abc.html#collections.abc.Callable)[[[`Union`](https://docs.python.org/3/library/typing.html#typing.Union)[[`bytes`](https://docs.python.org/3/builtins/stdtypes.html#bytes), [`str`](https://docs.python.org/3/builtins/stdtypes.html#str)], [`str`](https://docs.python.org/3/builtins/stdtypes.html#str)], [`Any`](https://docs.python.org/3/library/typing.html#typing.Any)]) – The function to write the contents to a file
  * **url_to_path** ([`Callable`](https://docs.python.org/3/library/collections.abc.html#collections.abc.Callable)) – The function to get the local file path from the url
  * **overwrite** ([`bool`](https://docs.python.org/3/builtins/functions.html#bool) | [`Callable`](https://docs.python.org/3/library/collections.abc.html#collections.abc.Callable)[[[`str`](https://docs.python.org/3/builtins/stdtypes.html#str), [`str`](https://docs.python.org/3/builtins/stdtypes.html#str)], [`bool`](https://docs.python.org/3/builtins/functions.html#bool)]) – Whether to overwrite the file if it exists.
    Can be a boolean, or a function that takes a LocalPath and Url and returns
    a boolean. For example, one can use this to only redownload and overwrite
    the data if the file hasn’t been modified for X days (i.e. stale contents).
  * **url_egress** ([`Callable`](https://docs.python.org/3/library/collections.abc.html#collections.abc.Callable)[[[`str`](https://docs.python.org/3/builtins/stdtypes.html#str)], [`str`](https://docs.python.org/3/builtins/stdtypes.html#str)] | [`None`](https://docs.python.org/3/builtins/constants.html#None)) – The function to call on the url before getting the contents from it.
    This can, for example, be used to notify the user that data is being
    downloaded, or to modify the url before fetching the contents.
    Note you do NOT need it to normalize share links: `graze.share_links`
    already resolves those (Dropbox’s `dl=1` among them) on the way in.
  * **rootdir** ([`str`](https://docs.python.org/3/builtins/stdtypes.html#str)) – The root directory where the file will be stored
  * **ensure_dirs** ([`bool`](https://docs.python.org/3/builtins/functions.html#bool)) – Whether to ensure the directories of the file exist
  * **read_contents_of_file** ([`Callable`](https://docs.python.org/3/library/collections.abc.html#collections.abc.Callable)[[[`str`](https://docs.python.org/3/builtins/stdtypes.html#str)], [`Union`](https://docs.python.org/3/library/typing.html#typing.Union)[[`bytes`](https://docs.python.org/3/builtins/stdtypes.html#bytes), [`str`](https://docs.python.org/3/builtins/stdtypes.html#str)]]) – The function to read the contents of a file
  * **return_func** ([`Callable`](https://docs.python.org/3/library/collections.abc.html#collections.abc.Callable)[[[`str`](https://docs.python.org/3/builtins/stdtypes.html#str), [`Union`](https://docs.python.org/3/library/typing.html#typing.Union)[[`bytes`](https://docs.python.org/3/builtins/stdtypes.html#bytes), [`str`](https://docs.python.org/3/builtins/stdtypes.html#str)], [`str`](https://docs.python.org/3/builtins/stdtypes.html#str)], [`Any`](https://docs.python.org/3/library/typing.html#typing.Any)]) – The function that determines what to return.
    The default is to return the contents, but could be any function of
    filepath, contents and url.

A few recipes:

Download in chunks, and possibly to multiple files in a directory?
You can make `url_to_contents` return the url itself, and `write_contents_to_file`
do the work of opening url and filepath, and launch a get-chunk-write-chunk
process.

Need to decide how to download the url based on some characteristics of the url?
Put this in the url_to_contents logic – or, for a *provider* rule (this is a
Dropbox folder link, so it needs dl=1 and comes back as a ZIP), register an
adapter with `graze.add_share_link_resolver` and let `special_url_routes`
dispatch to it.

### graze.base.url_to_filepath(url, rootdir='/home/runner/.cache/graze', `*`, download=None)

Get the file path for the url.

* **Parameters:**
  * **rootdir** ([`str`](https://docs.python.org/3/builtins/stdtypes.html#str)) – Where to store the contents locally.
  * **download** ([`bool`](https://docs.python.org/3/builtins/functions.html#bool) | [`None`](https://docs.python.org/3/builtins/constants.html#None)) – Controls when to download the file.
    If None (default), will download only if “necessary”

```pycon
>>> filepath = url_to_filepath(url_of_resource)
```

Use case:

Sometimes you need to specify a filepath as a resource for some python object.
For example, some font definition file, or configuration file, or such.
You can provide the file for the user, or can tell them where they can find
such a file if needed… or you can use the following for the best of both worlds.

```pycon
>>> filepath = url_to_filepath(url_of_resource, download=None)
```

If you want to download the file whether it’s there or not, use:

```pycon
>>> filepath = url_to_filepath(url_of_resource, download=True)
```

### graze.base.url_to_localpath(url)

The relative path `url` is cached under: `/`-separated on every platform
(Windows accepts it), because it is made from a URL.

```pycon
>>> url_to_localpath('http://www.example.com/subdir1/subdir2/file.txt')
'http/www.example.com_f/subdir1_f/subdir2_f/file.txt'
>>> url_to_localpath('https://www.example.com/subdir1/subdir2/file.txt/')
'https/www.example.com_f/subdir1_f/subdir2_f/file.txt'
>>> url_to_localpath('www.example.com/subdir1/subdir2/file.txt')
'www.example.com/subdir1_f/subdir2_f/file.txt'
```

* **Return type:**
  [`str`](https://docs.python.org/3/builtins/stdtypes.html#str)


# _autosummary/graze.content_kind.html.md

# graze.content_kind

What the bytes actually turned out to be — magic-byte sniffing and kind assertion.

[`graze.share_links`](_autosummary/graze.share_links.html.md#module-graze.share_links) answers *what does this link denote* before a fetch. This module
answers the question one step later: **what did these bytes turn out to be**, and is that
what the caller asked for. Together they close the gap that makes cloud share links
treacherous — a share URL commonly answers `HTTP 200` with a *web page* (a sign-in
interstitial, a preview, a virus-scan warning), so an unguarded fetch “succeeds” and
stores an HTML document as if it were media.

Three things, in increasing order of usefulness:

```pycon
>>> sniff_content_family(b'\xff\xd8\xff\xe0')      # what is it?
'image'
```

```pycon
>>> assert_content_kind(b'<!doctype html><html>', expect_kind='video')
Traceback (most recent call last):
    ...
graze.content_kind.ContentKindMismatch: expected video bytes, got an HTML page...
```

```pycon
>>> list(kind_checked([b'\x89PNG\r\n\x1a\n', b'rest'], expect_kind='image'))
[b'\x89PNG\r\n\x1a\nrest']
```

[`kind_checked()`](_autosummary/graze.content_kind.html.md#graze.content_kind.kind_checked) is the one to reach for: it asserts a stream’s head \*\*before any
chunk escapes\*\*, so the guard holds for a consumer that writes incrementally, not only for
one that buffers.

Two deliberate design choices, both of which trade a missed catch for never refusing
something genuine:

- **Unknown is permissive by default.** An unrecognised payload passes. An
  exotic-but-legitimate codec must not be refused merely because this table has not heard
  of it. A caller handing the bytes to something that *interprets* unknown formats (a
  media demuxer opens playlists that name other files) passes `strict=True` instead.
- **Audio and video are not distinguished** (unless `strict`: name both to accept both). Magic bytes identify a *container*, and
  ISO-BMFF, Matroska and Ogg all carry audio-only and video streams alike — an audio-only
  `.mp4` opens with an `ftyp` a table cannot tell from a video’s. Deciding needs the
  track list. Refusing on that evidence would reject real audio, which is strictly worse
  than declining to catch a mislabelled kind. Images are *not* in that pair; their
  signatures are unambiguous.

This module is dependency-free and network-free, like [`graze.share_links`](_autosummary/graze.share_links.html.md#module-graze.share_links).

### Module Attributes

| [`SNIFF_BYTES`](_autosummary/graze.content_kind.html.md#graze.content_kind.SNIFF_BYTES)   | How many leading bytes are enough to classify a payload.   |
|----------------------------------------------------------------|------------------------------------------------------------|

### Functions

| [`sniff_content_family`](_autosummary/graze.content_kind.html.md#graze.content_kind.sniff_content_family)(head)                        | Classify the leading bytes of a payload, or `None` when unrecognised.                                              |
|----------------------------------------------------------------------------------------------------|--------------------------------------------------------------------------------------------------------------------|
| [`is_markup`](_autosummary/graze.content_kind.html.md#graze.content_kind.is_markup)(head)                                   | True iff the payload is text that opens with a tag (SVG, HTML, any XML).                                           |
| [`assert_content_kind`](_autosummary/graze.content_kind.html.md#graze.content_kind.assert_content_kind)(head, \*, expect_kind[, ...]) | Raise [`ContentKindMismatch`](_autosummary/graze.content_kind.html.md#graze.content_kind.ContentKindMismatch) unless `head` looks like `expect_kind`. |
| [`kind_checked`](_autosummary/graze.content_kind.html.md#graze.content_kind.kind_checked)(chunks, \*, expect_kind[, url, ...]) | Wrap a byte stream so its head is asserted **before any chunk escapes**.                                           |

### Exceptions

| [`ContentKindMismatch`](_autosummary/graze.content_kind.html.md#graze.content_kind.ContentKindMismatch)([message, family, ...])   | The fetched bytes are not the kind of thing that was asked for.   |
|------------------------------------------------------------------------------------------------|-------------------------------------------------------------------|

### *exception* graze.content_kind.ContentKindMismatch(message='', `*`, family=None, expect_kind=None)

Bases: [`ValueError`](https://docs.python.org/3/builtins/exceptions.html#ValueError)

The fetched bytes are not the kind of thing that was asked for.

A caller that has to act on *what* arrived reads `family` (what
[`sniff_content_family()`](_autosummary/graze.content_kind.html.md#graze.content_kind.sniff_content_family) returned: `'html'`, `'archive'`, a media
family) and `expect_kind` instead of matching the message text. Both
are `None` when the error was raised without them.

```pycon
>>> try:
...     assert_content_kind(b'<!doctype html><html>', expect_kind='audio')
... except ContentKindMismatch as e:
...     e.family, e.expect_kind
('html', 'audio')
```

### graze.content_kind.SNIFF_BYTES *= 512*

How many leading bytes are enough to classify a payload. Every signature this module
knows lives well inside the first 64; the margin absorbs a BOM plus leading whitespace
on a text-shaped payload.

### graze.content_kind.assert_content_kind(head, `*`, expect_kind, url=None, strict=False, allow_markup=None)

Raise [`ContentKindMismatch`](_autosummary/graze.content_kind.html.md#graze.content_kind.ContentKindMismatch) unless `head` looks like `expect_kind`.

The rule, branch by branch:

- an **HTML** payload is refused for every kind — this is the exact shape of the
  silent corruption a share link produces (`HTTP 200`, `text/html`, a couple of
  hundred KB of sign-in page);
- an **archive** is refused with a message naming it, because that is what a *folder*
  share link resolves to (see [`graze.share_links.ShareLinkKind`](_autosummary/graze.share_links.html.md#graze.share_links.ShareLinkKind) `ARCHIVE`);
- a recognised media family that **disagrees** with `expect_kind` is refused — the
  assertion is against what was asked for, not merely against “not a web page”;
- **except audio against video**, allowed both ways unless `strict` (see the module
  docstring);
- an **unrecognised** payload passes, unless `strict`.

* **Parameters:**
  * **head** ([`bytes`](https://docs.python.org/3/builtins/stdtypes.html#bytes)) – The leading bytes of the payload (see [`SNIFF_BYTES`](_autosummary/graze.content_kind.html.md#graze.content_kind.SNIFF_BYTES)).
  * **expect_kind** ([`Union`](https://docs.python.org/3/library/typing.html#typing.Union)[[`str`](https://docs.python.org/3/builtins/stdtypes.html#str), [`Iterable`](https://docs.python.org/3/library/typing.html#typing.Iterable)[[`str`](https://docs.python.org/3/builtins/stdtypes.html#str)]]) – The declared kind — typically image/video/audio/json — or several,
    any one of which will do.
  * **url** ([`Optional`](https://docs.python.org/3/library/typing.html#typing.Optional)[[`str`](https://docs.python.org/3/builtins/stdtypes.html#str)]) – Included in the message when given, so an operator can tell *which* fetch was
    refused without correlating logs.
  * **strict** ([`bool`](https://docs.python.org/3/builtins/functions.html#bool)) – Refuse what is not recognised (an empty payload included), and do not
    take audio for video or video for audio: name both to accept both. This
    checks the head only and does not bind a demuxer, so a caller of ffmpeg
    should still restrict its formats and protocols.
  * **allow_markup** ([`Optional`](https://docs.python.org/3/library/typing.html#typing.Optional)[[`bool`](https://docs.python.org/3/builtins/functions.html#bool)]) – Accept a text-based image (SVG) as an `image`. Defaults to
    `not strict`.
* **Return type:**
  [`None`](https://docs.python.org/3/builtins/constants.html#None)

```pycon
>>> assert_content_kind(b'\x89PNG\r\n\x1a\n', expect_kind='image')  # passes
>>> assert_content_kind(b'\x00\x00\x00\x18ftypisom', expect_kind='audio')  # ambiguous, passes
>>> assert_content_kind(b'PK\x03\x04', expect_kind='video')
Traceback (most recent call last):
    ...
graze.content_kind.ContentKindMismatch: expected video bytes, got an archive...
```

```pycon
>>> assert_content_kind(b'#EXTM3U', expect_kind=('image', 'video'), strict=True)
Traceback (most recent call last):
    ...
graze.content_kind.ContentKindMismatch: expected image or video bytes, got unrecognised bytes...
```

### graze.content_kind.is_markup(head)

True iff the payload is text that opens with a tag (SVG, HTML, any XML).

Tells a text-based image from a binary one: both are family `'image'`, but an SVG
can reference other files.

```pycon
>>> is_markup(b'<svg xmlns="http://www.w3.org/2000/svg">')
True
>>> is_markup(b'\x89PNG\r\n\x1a\n')
False
```

* **Return type:**
  [`bool`](https://docs.python.org/3/builtins/functions.html#bool)

### graze.content_kind.kind_checked(chunks, `*`, expect_kind, url=None, strict=False, allow_markup=None)

Wrap a byte stream so its head is asserted **before any chunk escapes**.

The keyword arguments are [`assert_content_kind()`](_autosummary/graze.content_kind.html.md#graze.content_kind.assert_content_kind)’s.

Buffers until it holds at least [`SNIFF_BYTES`](_autosummary/graze.content_kind.html.md#graze.content_kind.SNIFF_BYTES), runs [`assert_content_kind()`](_autosummary/graze.content_kind.html.md#graze.content_kind.assert_content_kind),
and only then starts yielding. Checking before yielding — rather than after the stream
drains — is what makes the guard independent of the consumer: it holds even for one
that writes incrementally.

**On memory**: the buffer is bounded by [`SNIFF_BYTES`](_autosummary/graze.content_kind.html.md#graze.content_kind.SNIFF_BYTES) *plus one producer chunk* —
the length is checked after appending, so a producer that hands over one enormous chunk
has it held whole. That is not avoidable (the bytes are already in memory by then) and
is harmless for the chunked readers this is meant for, but it means the bound is a
function of the producer’s chunk size, not of [`SNIFF_BYTES`](_autosummary/graze.content_kind.html.md#graze.content_kind.SNIFF_BYTES) alone. A stream whose
*total* is under [`SNIFF_BYTES`](_autosummary/graze.content_kind.html.md#graze.content_kind.SNIFF_BYTES) is likewise drained completely.

The bytes are preserved exactly; only the *chunking* changes, since the head is
re-emitted as one buffered piece:

```pycon
>>> list(kind_checked([b'\x89PNG\r\n\x1a\n', b'rest'], expect_kind='image'))
[b'\x89PNG\r\n\x1a\nrest']
```

A bad stream raises before anything is yielded, so a partial file is never written:

```pycon
>>> next(kind_checked([b'<html><body>nope'], expect_kind='video'))
Traceback (most recent call last):
    ...
graze.content_kind.ContentKindMismatch: expected video bytes, got an HTML page...
```

* **Return type:**
  [`Iterator`](https://docs.python.org/3/library/typing.html#typing.Iterator)[[`bytes`](https://docs.python.org/3/builtins/stdtypes.html#bytes)]

### graze.content_kind.sniff_content_family(head)

Classify the leading bytes of a payload, or `None` when unrecognised.

Returns one of `'image'`, `'video'`, `'audio'`, `'json'`, `'html'`,
`'archive'` — or `None`, which means *unknown*, not *bad*.

```pycon
>>> sniff_content_family(b'\xff\xd8\xff\xe0')
'image'
>>> sniff_content_family(b'\x00\x00\x00\x18ftypmp42')
'video'
>>> sniff_content_family(b'\x00\x00\x00\x18ftypM4A ')
'audio'
>>> sniff_content_family(b'RIFF\x24\x08\x00\x00WAVE')
'audio'
>>> sniff_content_family(b'  \n<!DOCTYPE HTML PUBLIC>')
'html'
>>> sniff_content_family(b'PK\x03\x04\x14\x00')
'archive'
>>> sniff_content_family(b'{"a": 1}')
'json'
>>> sniff_content_family(b'\x00\x01\x02\x03') is None
True
```

* **Return type:**
  [`Optional`](https://docs.python.org/3/library/typing.html#typing.Optional)[[`str`](https://docs.python.org/3/builtins/stdtypes.html#str)]


# _autosummary/graze.graze_exceptional.html.md

# graze.graze_exceptional

Exceptional URLs for Graze

Lightweight support for pre-existing cached data. Uses `_exceptions.json` convention
in cache directory to map URLs to existing files.

Quick start:

```pycon
>>> from graze.graze_exceptional import graze_cache, add_exception
>>>
>>> # Add an exception
>>> add_exception('~/graze', 'http://example.com/data', '/local/data.txt')
>>>
>>> # Use cache (auto-discovers _exceptions.json)
>>> cache = graze_cache('~/graze')
>>> data = cache['http://example.com/data']  # Uses /local/data.txt
```

Module Contents:

graze_exceptional.py
├── \_load_exceptions_from_path()      # Load JSON
├── \_discover_exceptions()            # Auto-discover for Files
├── \_make_exception_getter()          # Create wrapper function
├── \_wrap_with_exceptions()           # Wrap cache
├── graze_cache()                     # Main API
├── add_exception()                   # Management
└── list_exceptions()                 # Management

For more info on design and implementation, see:
[https://github.com/thorwhalen/graze/issues/8](https://github.com/thorwhalen/graze/issues/8)

### Functions

| [`graze_cache`](_autosummary/graze.graze_exceptional.html.md#graze.graze_exceptional.graze_cache)(cache_or_rootdir, \*[, ...])           | Create or wrap a cache with exceptional URL support.   |
|-----------------------------------------------------------------------------------------------------|--------------------------------------------------------|
| [`add_exception`](_autosummary/graze.graze_exceptional.html.md#graze.graze_exceptional.add_exception)(cache_or_rootdir, url, filepath, \*) | Add an exceptional URL to the cache's exceptions file. |
| [`list_exceptions`](_autosummary/graze.graze_exceptional.html.md#graze.graze_exceptional.list_exceptions)(cache_or_rootdir, \*[, ...])       | List exceptional URLs in a cache.                      |

### graze.graze_exceptional.add_exception(cache_or_rootdir, url, filepath, `*`, exceptions_filename='_exceptions.json')

Add an exceptional URL to the cache’s exceptions file.

* **Parameters:**
  * **cache_or_rootdir** ([`Union`](https://docs.python.org/3/library/typing.html#typing.Union)[[`MutableMapping`](https://docs.python.org/3/library/collections.abc.html#collections.abc.MutableMapping), [`str`](https://docs.python.org/3/builtins/stdtypes.html#str)]) – Cache or rootdir string
  * **url** ([`str`](https://docs.python.org/3/builtins/stdtypes.html#str)) – URL to map
  * **filepath** ([`str`](https://docs.python.org/3/builtins/stdtypes.html#str)) – Path to existing file
  * **exceptions_filename** ([`str`](https://docs.python.org/3/builtins/stdtypes.html#str)) – Name of exceptions file in cache directory
* **Return type:**
  [`None`](https://docs.python.org/3/builtins/constants.html#None)

### Examples

```pycon
>>> import tempfile
>>> cache_dir = tempfile.mkdtemp()
>>> data_fd, data_path = tempfile.mkstemp()
>>> os.close(data_fd)
>>>
>>> add_exception(cache_dir, 'http://example.com/data', data_path)
>>>
>>> # Verify
>>> exceptions_path = Path(cache_dir) / '_exceptions.json'
>>> exceptions = json.loads(exceptions_path.read_text())
>>> # The stored path should be the resolved absolute path
>>> stored_path = exceptions['http://example.com/data']
>>> Path(stored_path).resolve() == Path(data_path).resolve()
True
>>>
>>> # Cleanup
>>> os.unlink(exceptions_path)
>>> os.unlink(data_path)
>>> os.rmdir(cache_dir)
```

### graze.graze_exceptional.graze_cache(cache_or_rootdir, `*`, exceptions=None, url_to_cache_key=None)

Create or wrap a cache with exceptional URL support.

* **Parameters:**
  * **cache_or_rootdir** ([`Union`](https://docs.python.org/3/library/typing.html#typing.Union)[[`MutableMapping`](https://docs.python.org/3/library/collections.abc.html#collections.abc.MutableMapping), [`str`](https://docs.python.org/3/builtins/stdtypes.html#str)]) – Either a cache (MutableMapping) to wrap, or a rootdir string for Files
  * **exceptions** ([`Union`](https://docs.python.org/3/library/typing.html#typing.Union)[[`None`](https://docs.python.org/3/builtins/constants.html#None), [`str`](https://docs.python.org/3/builtins/stdtypes.html#str), [`Dict`](https://docs.python.org/3/library/typing.html#typing.Dict)[[`str`](https://docs.python.org/3/builtins/stdtypes.html#str), [`str`](https://docs.python.org/3/builtins/stdtypes.html#str)]]) – 
    - None (default): auto-discover from {rootdir}/_exceptions.json
    - str: path to exceptions JSON file
    - dict: explicit URL -> filepath mapping
  * **url_to_cache_key** ([`Callable`](https://docs.python.org/3/library/typing.html#typing.Callable)[[[`str`](https://docs.python.org/3/builtins/stdtypes.html#str)], [`str`](https://docs.python.org/3/builtins/stdtypes.html#str)]) – Function to convert URLs to cache keys.
    Only needed if exceptions use URLs and cache uses transformed keys.
* **Return type:**
  [`MutableMapping`](https://docs.python.org/3/library/collections.abc.html#collections.abc.MutableMapping)
* **Returns:**
  Cache with exceptional URL support

### Examples

```pycon
>>> # Auto-discover exceptions
>>> cache = graze_cache('~/graze')
```

```pycon
>>> # Explicit exceptions
>>> cache = graze_cache('~/graze', exceptions={'http://example.com/data': '/local.txt'})
```

```pycon
>>> # Wrap existing cache
>>> from dol import Files
>>> cache = graze_cache(Files('~/graze'))
```

```pycon
>>> # Custom cache (dict example)
>>> my_cache = {'url1': b'data'}
>>> exceptions = {'url2': '/path/to/file.txt'}
>>> cache = graze_cache(my_cache, exceptions=exceptions)
```

### graze.graze_exceptional.list_exceptions(cache_or_rootdir, `*`, exceptions_filename='_exceptions.json', show_paths=False)

List exceptional URLs in a cache.

* **Parameters:**
  * **cache_or_rootdir** ([`Union`](https://docs.python.org/3/library/typing.html#typing.Union)[[`MutableMapping`](https://docs.python.org/3/library/collections.abc.html#collections.abc.MutableMapping), [`str`](https://docs.python.org/3/builtins/stdtypes.html#str)]) – Cache or rootdir string
  * **exceptions_filename** ([`str`](https://docs.python.org/3/builtins/stdtypes.html#str)) – Name of exceptions file
  * **show_paths** ([`bool`](https://docs.python.org/3/builtins/functions.html#bool)) – If True, return (url, filepath) tuples
* **Returns:**
  List of URLs or list of (url, filepath) tuples

### Examples

```pycon
>>> import tempfile
>>> cache_dir = tempfile.mkdtemp()
>>> data_fd, data_path = tempfile.mkstemp()
>>> os.close(data_fd)
>>>
>>> add_exception(cache_dir, 'http://example.com/data', data_path)
>>> urls = list_exceptions(cache_dir)
>>> urls
['http://example.com/data']
>>>
>>> urls_with_paths = list_exceptions(cache_dir, show_paths=True)
>>> len(urls_with_paths)
1
>>>
>>> # Cleanup
>>> os.unlink(Path(cache_dir) / '_exceptions.json')
>>> os.unlink(data_path)
>>> os.rmdir(cache_dir)
```


# _autosummary/graze.guarded.html.md

# graze.guarded

Guarded fetch with a pinned transport — an SSRF-safe GET for caller-supplied URLs.

Fetching a URL that someone else handed you is a server-side request forgery hole: the
URL can point at `localhost`, at a private network, or at cloud metadata
(`169.254.169.254`). The usual guard — resolve the host, check the addresses, then let
an HTTP client connect — has two gaps:

- **DNS rebinding.** The client resolves the host *again* when it connects, and an
  attacker’s DNS answers “public” to the check and `127.0.0.1` to the connect.
- **Redirects.** A public URL answers `302 Location: http://169.254.169.254/`, and a
  client that follows redirects by itself never shows the hop to the guard.

This module closes both by owning the transport. Each hop’s host is resolved **once**,
**every** resolved address is checked, and the socket is opened to exactly the address
that was checked — while the request still carries the original `Host` header and the
TLS handshake still sends the original name (SNI) and verifies the certificate against
it. Redirects are never followed by a library; each `Location` goes back through the
same check.

```pycon
>>> body = guarded_fetch('https://example.com/data.json')
>>> guarded_fetch('http://169.254.169.254/latest/meta-data/')
Traceback (most recent call last):
    ...
graze.guarded.UnsafeTarget: refusing http://169.254.169.254/latest/…: its address is not allowed
>>> guarded_fetch('file:///etc/passwd')
Traceback (most recent call last):
    ...
graze.guarded.UnsafeTarget: refusing (a link): scheme 'file' is not allowed (allowed: https, http)
```

[`guarded_fetch()`](_autosummary/graze.guarded.html.md#graze.guarded.guarded_fetch) returns the body as bytes. [`guarded_open()`](_autosummary/graze.guarded.html.md#graze.guarded.guarded_open) returns a
[`GuardedResponse`](_autosummary/graze.guarded.html.md#graze.guarded.GuardedResponse) to stream from (`iter_chunks`) when the body is large, and
exposes the final URL, the status, the headers, and the address actually connected to.

`timeout` is a **wall-clock** budget for the whole fetch — resolution, connection, TLS
handshake, redirects, headers and body. A per-read socket timeout alone is not one: a
server trickling a byte just inside it can hold a worker for as long as it likes. So on
top of the socket timeouts, a watchdog shuts the socket down when the budget runs out.

The seams, all keyword-only:

- `is_allowed_address` — the address policy. [`default_public_only()`](_autosummary/graze.guarded.html.md#graze.guarded.default_public_only) by default;
  pass an allow-list for tests or for a self-hosted deployment that must reach a LAN host.
- `resolver` — host name to addresses. [`system_resolver()`](_autosummary/graze.guarded.html.md#graze.guarded.system_resolver) (`getaddrinfo`) by
  default; a fake one makes rebinding testable offline.
- `connector` and `ssl_context` — how the pinned socket is opened and wrapped.

Like [`graze.share_links`](_autosummary/graze.share_links.html.md#module-graze.share_links) and [`graze.content_kind`](_autosummary/graze.content_kind.html.md#module-graze.content_kind), this module uses the
standard library only (`http.client`, `ssl`, `socket`, `ipaddress`). It reads no
proxy settings from the environment, on purpose: a proxy would resolve the host itself,
and the pin would be meaningless.

### Module Attributes

| [`DFLT_ALLOWED_PORTS`](_autosummary/graze.guarded.html.md#graze.guarded.DFLT_ALLOWED_PORTS)        | Ports a fetch may target.                                                       |
|----------------------------------------------------------------------------|---------------------------------------------------------------------------------|
| [`DFLT_TIMEOUT_S`](_autosummary/graze.guarded.html.md#graze.guarded.DFLT_TIMEOUT_S)            | Wall-clock budget for the whole fetch, redirects and body included, in seconds. |
| [`CROSS_ORIGIN_SAFE_HEADERS`](_autosummary/graze.guarded.html.md#graze.guarded.CROSS_ORIGIN_SAFE_HEADERS) | The only caller headers that follow a redirect to a different origin.           |

### Functions

| [`guarded_fetch`](_autosummary/graze.guarded.html.md#graze.guarded.guarded_fetch)(url, \*[, method, headers, ...])   | The body of `url` as bytes, fetched through the guard.                        |
|---------------------------------------------------------------------------------------------------|-------------------------------------------------------------------------------|
| [`guarded_open`](_autosummary/graze.guarded.html.md#graze.guarded.guarded_open)(url, \*[, method, headers, ...])    | Open `url` through the guard and return the response, body not yet read.      |
| [`check_target`](_autosummary/graze.guarded.html.md#graze.guarded.check_target)(url, \*[, allow_schemes, ...])      | The guard's check on `url` alone, without connecting: its resolved addresses. |
| [`default_public_only`](_autosummary/graze.guarded.html.md#graze.guarded.default_public_only)(ip)                          | True iff `ip` is a globally routable unicast address.                         |
| [`system_resolver`](_autosummary/graze.guarded.html.md#graze.guarded.system_resolver)(host, port)                      | Every address `host` resolves to, via the system's `getaddrinfo`.             |

### Classes

| [`GuardedResponse`](_autosummary/graze.guarded.html.md#graze.guarded.GuardedResponse)(url, status, reason, ...[, ...])   | An open response from [`guarded_open()`](_autosummary/graze.guarded.html.md#graze.guarded.guarded_open), with its budgets still enforced.   |
|-----------------------------------------------------------------------------------------------------|---------------------------------------------------------------------------------------------------------------------------|

### Exceptions

| [`GuardedFetchError`](_autosummary/graze.guarded.html.md#graze.guarded.GuardedFetchError)([message, url, address])   | Base class of everything [`guarded_fetch()`](_autosummary/graze.guarded.html.md#graze.guarded.guarded_fetch) raises on purpose.   |
|-----------------------------------------------------------------------------------------------|----------------------------------------------------------------------------------------------------------------|
| [`UnsafeTarget`](_autosummary/graze.guarded.html.md#graze.guarded.UnsafeTarget)([message, url, address])        | The URL, or a redirect hop of it, points somewhere a fetch must not go.                                        |
| [`FetchLimitExceeded`](_autosummary/graze.guarded.html.md#graze.guarded.FetchLimitExceeded)([message, url, address])  | The fetch ran over its byte, time, or redirect budget.                                                         |
| [`FetchFailed`](_autosummary/graze.guarded.html.md#graze.guarded.FetchFailed)([message, url, address])         | The target was allowed but the network part failed (refused, reset, TLS...).                                   |
| [`HTTPStatusError`](_autosummary/graze.guarded.html.md#graze.guarded.HTTPStatusError)(message, \*, status, url)    | The server answered with an error status (4xx or 5xx).                                                         |

### graze.guarded.CROSS_ORIGIN_SAFE_HEADERS *= frozenset({'accept', 'accept-encoding', 'accept-language', 'content-type', 'if-modified-since', 'if-none-match', 'if-range', 'range', 'user-agent'})*

The only caller headers that follow a redirect to a different origin. Anything else
(`Authorization`, `Cookie`, an `X-Api-Key`…) was meant for the first origin.

### graze.guarded.DFLT_ALLOWED_PORTS *= (443, 80)*

Ports a fetch may target. `None` (passed as `allow_ports`) allows any port.

### graze.guarded.DFLT_TIMEOUT_S *= 30.0*

Wall-clock budget for the whole fetch, redirects and body included, in seconds.
Raise it with `max_bytes`: the defaults together assume about 1.7 MB/s.

### *exception* graze.guarded.FetchFailed(message='', `*`, url=None, address=None)

Bases: [`GuardedFetchError`](_autosummary/graze.guarded.html.md#graze.guarded.GuardedFetchError), [`OSError`](https://docs.python.org/3/builtins/exceptions.html#OSError)

The target was allowed but the network part failed (refused, reset, TLS…).

### *exception* graze.guarded.FetchLimitExceeded(message='', `*`, url=None, address=None)

Bases: [`GuardedFetchError`](_autosummary/graze.guarded.html.md#graze.guarded.GuardedFetchError)

The fetch ran over its byte, time, or redirect budget.

### *exception* graze.guarded.GuardedFetchError(message='', `*`, url=None, address=None)

Bases: [`Exception`](https://docs.python.org/3/builtins/exceptions.html#Exception)

Base class of everything [`guarded_fetch()`](_autosummary/graze.guarded.html.md#graze.guarded.guarded_fetch) raises on purpose.

Messages name a link by `redact_url()` only and never carry a resolved address:
share links carry bearer secrets, and an address in a message lets a web surface that
echoes it be used to probe the server’s network. The detail is on the attributes
`url` (the full URL the failure concerns) and `address` (the refused address, as
a string), either of which is `None` when it does not apply.

### *class* graze.guarded.GuardedResponse(url, status, reason, headers, address, max_bytes, \_response, \_connection, \_watchdog, \_bytes_read=0)

Bases: [`object`](https://docs.python.org/3/builtins/functions.html#object)

An open response from [`guarded_open()`](_autosummary/graze.guarded.html.md#graze.guarded.guarded_open), with its budgets still enforced.

Use it as a context manager, and read it with [`iter_chunks()`](_autosummary/graze.guarded.html.md#graze.guarded.GuardedResponse.iter_chunks) (streaming) or
[`read()`](_autosummary/graze.guarded.html.md#graze.guarded.GuardedResponse.read) (everything). Reading past `max_bytes` or past the deadline raises
[`FetchLimitExceeded`](_autosummary/graze.guarded.html.md#graze.guarded.FetchLimitExceeded). `max_bytes` counts bytes as they arrive, so a caller
who overrides `Accept-Encoding` caps the compressed size. The time budget keeps
running while the caller handles a chunk, so a slow consumer (writing to a slow
disk, say) should ask for a `timeout` that covers its own work too.

#### address *: [str](https://docs.python.org/3/builtins/stdtypes.html#str)*

the IP the socket was actually connected to

#### *property* is_attachment *: [bool](https://docs.python.org/3/builtins/functions.html#bool)*

Did the server send the body as `Content-Disposition: attachment`?

#### iter_chunks(chunk_size=65536)

Yield the body in chunks of at most `chunk_size` bytes, within budget.

* **Return type:**
  [`Iterator`](https://docs.python.org/3/library/typing.html#typing.Iterator)[[`bytes`](https://docs.python.org/3/builtins/stdtypes.html#bytes)]

#### read()

The whole (remaining) body.

* **Return type:**
  [`bytes`](https://docs.python.org/3/builtins/stdtypes.html#bytes)

#### url *: [str](https://docs.python.org/3/builtins/stdtypes.html#str)*

the final URL, after redirects

### *exception* graze.guarded.HTTPStatusError(message, `*`, status, url)

Bases: [`GuardedFetchError`](_autosummary/graze.guarded.html.md#graze.guarded.GuardedFetchError)

The server answered with an error status (4xx or 5xx).

### *exception* graze.guarded.UnsafeTarget(message='', `*`, url=None, address=None)

Bases: [`GuardedFetchError`](_autosummary/graze.guarded.html.md#graze.guarded.GuardedFetchError), [`ValueError`](https://docs.python.org/3/builtins/exceptions.html#ValueError)

The URL, or a redirect hop of it, points somewhere a fetch must not go.

### graze.guarded.check_target(url, \*, allow_schemes=('https', 'http'), allow_ports=(443, 80), timeout=30.0, is_allowed_address=<function default_public_only>, resolver=<function system_resolver>)

The guard’s check on `url` alone, without connecting: its resolved addresses.

For callers that hand the URL to another fetcher (so cannot pin) or that validate a
URL when it is stored. It is the very check [`guarded_open()`](_autosummary/graze.guarded.html.md#graze.guarded.guarded_open) makes on its first
hop, so “allowed target” has one definition and its defaults cannot drift. Only that
hop, and this is a validation of the *URL*, not a safe fetch: the other fetcher
resolves the host again (DNS rebinding) and follows redirects unchecked. Pin the
returned addresses if it lets you. Because that fetcher may parse the URL differently
from [`urllib.parse.urlsplit()`](https://docs.python.org/3/library/urllib.parse.html#urllib.parse.urlsplit), a URL with userinfo (`@`), a backslash,
whitespace or control characters is refused outright.

Raises [`UnsafeTarget`](_autosummary/graze.guarded.html.md#graze.guarded.UnsafeTarget) for a bad scheme, port, host or address,
[`FetchFailed`](_autosummary/graze.guarded.html.md#graze.guarded.FetchFailed) if the host does not resolve, and [`FetchLimitExceeded`](_autosummary/graze.guarded.html.md#graze.guarded.FetchLimitExceeded)
if resolving takes longer than `timeout`.

```pycon
>>> check_target('http://169.254.169.254/')
Traceback (most recent call last):
    ...
graze.guarded.UnsafeTarget: refusing http://169.254.169.254/…: its address is not allowed
>>> check_target('https://example.com/', resolver=lambda host, port: ['93.184.216.34'])
[IPv4Address('93.184.216.34')]
```

* **Return type:**
  [`list`](https://docs.python.org/3/builtins/stdtypes.html#list)[[`IPv4Address`](https://docs.python.org/3/library/ipaddress.html#ipaddress.IPv4Address) | [`IPv6Address`](https://docs.python.org/3/library/ipaddress.html#ipaddress.IPv6Address)]

### graze.guarded.default_public_only(ip)

True iff `ip` is a globally routable unicast address.

Refuses loopback, private, link-local (cloud metadata lives there), carrier-grade
NAT, reserved, unspecified and multicast addresses. An IPv6 address that embeds an
IPv4 one (`::ffff:127.0.0.1`, 6to4, Teredo, NAT64, SIIT) is judged by the embedded
address too — explicitly, because `ipaddress` only learned to look through
IPv4-mapped addresses in CPython 3.10.14 / 3.11.9 / 3.12.3 (CVE-2024-4032).

```pycon
>>> default_public_only(ipaddress.ip_address('93.184.216.34'))
True
>>> [default_public_only(ipaddress.ip_address(a)) for a in
...  ('127.0.0.1', '10.0.0.1', '169.254.169.254', '::1', '::ffff:127.0.0.1')]
[False, False, False, False, False]
```

* **Return type:**
  [`bool`](https://docs.python.org/3/builtins/functions.html#bool)

### graze.guarded.guarded_fetch(url, \*, method='GET', headers=None, body=None, allow_schemes=('https', 'http'), allow_ports=(443, 80), max_redirects=5, timeout=30.0, max_bytes=52428800, is_allowed_address=<function default_public_only>, resolver=<function system_resolver>, connector=<function \_default_connector>, ssl_context=None, raise_for_status=True, untrusted=False)

The body of `url` as bytes, fetched through the guard.

Takes the same keyword arguments as [`guarded_open()`](_autosummary/graze.guarded.html.md#graze.guarded.guarded_open), which is the one to use
for a large body (stream it with `iter_chunks`) or to see the final URL, status
and headers.

* **Return type:**
  [`bytes`](https://docs.python.org/3/builtins/stdtypes.html#bytes)

### graze.guarded.guarded_open(url, \*, method='GET', headers=None, body=None, allow_schemes=('https', 'http'), allow_ports=(443, 80), max_redirects=5, timeout=30.0, max_bytes=52428800, is_allowed_address=<function default_public_only>, resolver=<function system_resolver>, connector=<function \_default_connector>, ssl_context=None, raise_for_status=True, untrusted=False)

Open `url` through the guard and return the response, body not yet read.

Every hop — the URL and each redirect — is checked: scheme in `allow_schemes`,
port in `allow_ports` (`None` allows any), host resolved once by `resolver`,
every address accepted by `is_allowed_address`, and the socket opened to one of
exactly those addresses. `timeout` is a wall-clock budget for the whole fetch,
including reading the body; `max_bytes` caps the body.

Redirects follow browser rules (303, and 301/302 after a POST, become a GET without
a body). When a redirect leaves the original origin, only the caller headers in
[`CROSS_ORIGIN_SAFE_HEADERS`](_autosummary/graze.guarded.html.md#graze.guarded.CROSS_ORIGIN_SAFE_HEADERS) go with it.

Set `untrusted` when whoever supplied `url` will see the error: a host that does not
resolve is then refused exactly as a forbidden one, so the answer does not tell which
internal names exist.

* **Return type:**
  [`GuardedResponse`](_autosummary/graze.guarded.html.md#graze.guarded.GuardedResponse)

### graze.guarded.system_resolver(host, port)

Every address `host` resolves to, via the system’s `getaddrinfo`.

* **Return type:**
  [`list`](https://docs.python.org/3/builtins/stdtypes.html#list)[[`str`](https://docs.python.org/3/builtins/stdtypes.html#str)]


# _autosummary/graze.media.html.md

# graze.media

Fetch one media file from a URL someone pasted: share link resolved, fetch guarded, bytes checked.

Three graze modules each answer one question about a caller-supplied URL;
[`fetch_media()`](_autosummary/graze.media.html.md#graze.media.fetch_media) asks them in order, so an app does not keep its own copy of the
glue (graze#18):

1. [`graze.share_links`](_autosummary/graze.share_links.html.md#module-graze.share_links) – *what does the link denote?* A Dropbox or Google Drive
   share link becomes its direct-download URL; a folder link, or a link with no known
   rule (OneDrive, a Google Doc), is refused with the reason, before any network.
2. [`graze.guarded`](_autosummary/graze.guarded.html.md#module-graze.guarded) – *is it safe to fetch?* Every hop is checked against the
   address policy (no localhost, private networks or cloud metadata), within a byte
   and a wall-clock budget.
3. [`graze.content_kind`](_autosummary/graze.content_kind.html.md#module-graze.content_kind) – *did we get the thing?* The share host’s sign-in or
   preview page, and a ZIP where one file was meant, are refused instead of being kept
   as media.

```pycon
>>> media = fetch_media('https://www.dropbox.com/scl/fi/a1/memo.m4a?rlkey=z&dl=0',
...                     expect_kind='audio')
>>> media.filename, media.provider
('memo.m4a', 'dropbox')
```

What it raises is one of [`FETCH_MEDIA_ERRORS`](_autosummary/graze.media.html.md#graze.media.FETCH_MEDIA_ERRORS), each with a message meant for the
person who pasted the link:

```pycon
>>> fetch_media('https://drive.google.com/drive/folders/1AbC')
Traceback (most recent call last):
    ...
graze.share_links.ShareLinkResolutionError: That google_drive link is a folder; share the single file instead...
```

Messages from this module, and from [`graze.guarded`](_autosummary/graze.guarded.html.md#module-graze.guarded), name a link by [`redact_url()`](_autosummary/graze.media.html.md#graze.media.redact_url)
only (scheme, host, first path segment): share links carry bearer secrets in their path and
query, and these messages are meant to be shown. The full URL and any refused address are on
the exceptions’ `url` and `address` attributes.

A provider whose download URL cannot be computed from the link, only asked for (iCloud’s
CloudKit `records/resolve`), plugs in as a *lookup* (`lookups={'icloud': fn}`). The lookup
gets the unresolved link and an `opener` that is `guarded_open()` with this call’s options,
so its request has the same address policy, byte and time budgets and test connector as the file’s
own fetch; it returns a resolved `ResolvedShareLink`. Without a lookup nothing changes.

Every keyword argument of [`graze.guarded.guarded_open()`](_autosummary/graze.guarded.html.md#graze.guarded.guarded_open) passes through (`max_bytes`,
`timeout`, `is_allowed_address`, `connector`…), so tests and self-hosted setups
use the same seams.

### Module Attributes

| [`ShareLinkLookup`](_autosummary/graze.media.html.md#graze.media.ShareLinkLookup)    | the unresolved link and an opener in, the resolved link out.                                                          |
|---------------------------------------------------------------------|-----------------------------------------------------------------------------------------------------------------------|
| [`FETCH_MEDIA_ERRORS`](_autosummary/graze.media.html.md#graze.media.FETCH_MEDIA_ERRORS) | What [`fetch_media()`](_autosummary/graze.media.html.md#graze.media.fetch_media) raises on purpose; catch this tuple at a surface. |
| [`DFLT_REFUSE`](_autosummary/graze.media.html.md#graze.media.DFLT_REFUSE)        | a web page is the share host's sign-in or preview page, an archive is a folder link's ZIP.                            |

### Functions

| [`fetch_media`](_autosummary/graze.media.html.md#graze.media.fetch_media)(url, \*[, expect_kind, refuse, ...])   | Fetch the one file `url` points at (a share link or a plain URL).                                                                                           |
|-----------------------------------------------------------------------------------------------------|-------------------------------------------------------------------------------------------------------------------------------------------------------------|
| [`redact_url`](_autosummary/graze.media.html.md#graze.media.redact_url)(url)                                    | The URL with what can carry a secret removed: scheme, host and first path segment, the segment cut short when it is long (some URLs carry the token there). |
| [`clean_filename`](_autosummary/graze.media.html.md#graze.media.clean_filename)(name)                               | A file name safe to keep and show: no path, no control or format characters, bounded.                                                                       |

### Classes

| [`FetchedMedia`](_autosummary/graze.media.html.md#graze.media.FetchedMedia)(data, filename, content_type, ...)   | The bytes of one fetched file, and what is known about them.   |
|----------------------------------------------------------------------------------------------------|----------------------------------------------------------------|

### graze.media.DFLT_REFUSE *= ('html', 'archive')*

a web page is the share host’s
sign-in or preview page, an archive is a folder link’s ZIP.

* **Type:**
  Content families refused whatever `expect_kind` is

### graze.media.FETCH_MEDIA_ERRORS *= (<class 'graze.share_links.ShareLinkResolutionError'>, <class 'graze.content_kind.ContentKindMismatch'>, <class 'graze.guarded.GuardedFetchError'>)*

What [`fetch_media()`](_autosummary/graze.media.html.md#graze.media.fetch_media) raises on purpose; catch this tuple at a surface.

### *class* graze.media.FetchedMedia(data, filename, content_type, url, provider, streamed_size=None)

Bases: [`object`](https://docs.python.org/3/builtins/functions.html#object)

The bytes of one fetched file, and what is known about them.

#### content_type *: [str](https://docs.python.org/3/builtins/stdtypes.html#str)*

as the server declared it (’’ if it did not)

#### data *: [bytes](https://docs.python.org/3/builtins/stdtypes.html#bytes)*

the body; empty when it was streamed to a `sink`

#### filename *: [str](https://docs.python.org/3/builtins/stdtypes.html#str)*

from Content-Disposition, else the URL’s last path segment (’’ if none)

#### provider *: [str](https://docs.python.org/3/builtins/stdtypes.html#str)*

the share-link provider (‘dropbox’, ‘google_drive’…) or ‘http’

#### streamed_size *: [Optional](https://docs.python.org/3/library/typing.html#typing.Optional)[[int](https://docs.python.org/3/builtins/functions.html#int)]* *= None*

bytes written to the `sink`, when given

#### url *: [str](https://docs.python.org/3/builtins/stdtypes.html#str)*

the final URL, after redirects

### graze.media.ShareLinkLookup

the unresolved link and an opener in, the resolved link out. The opener is
`guarded_open` fixed to this call’s policy and budgets (it takes only `method`,
`headers`, `body`, `raise_for_status`) and closes what it opened when the lookup ends.
The lookup raises, or returns a link still unresolved, to refuse.

* **Type:**
  A lookup

alias of `Callable`[[[`ResolvedShareLink`](_autosummary/graze.share_links.html.md#graze.share_links.ResolvedShareLink), `Callable`[[…], [`GuardedResponse`](_autosummary/graze.guarded.html.md#graze.guarded.GuardedResponse)]], [`ResolvedShareLink`](_autosummary/graze.share_links.html.md#graze.share_links.ResolvedShareLink)]

### graze.media.clean_filename(name)

A file name safe to keep and show: no path, no control or format characters, bounded.

```pycon
>>> clean_filename('../../etc/passwd'), clean_filename('..'), clean_filename('a\x07b.mp3')
('passwd', '', 'ab.mp3')
```

* **Return type:**
  [`str`](https://docs.python.org/3/builtins/stdtypes.html#str)

### graze.media.fetch_media(url, `*`, expect_kind=None, refuse=('html', 'archive'), resolvers=None, lookups=None, sink=None, \*\*guarded_open_options)

Fetch the one file `url` points at (a share link or a plain URL).

* **Parameters:**
  * **url** ([`str`](https://docs.python.org/3/builtins/stdtypes.html#str)) – What the person pasted. Surrounding whitespace is ignored.
  * **expect_kind** ([`Optional`](https://docs.python.org/3/library/typing.html#typing.Optional)[[`str`](https://docs.python.org/3/builtins/stdtypes.html#str)]) – `'audio'`, `'video'`, `'image'`… when given, recognised bytes
    of another family are refused (audio and video containers pass for each other,
    see [`graze.content_kind`](_autosummary/graze.content_kind.html.md#module-graze.content_kind)); unrecognised bytes pass.
  * **refuse** ([`Iterable`](https://docs.python.org/3/library/typing.html#typing.Iterable)[[`str`](https://docs.python.org/3/builtins/stdtypes.html#str)]) – Content families refused in any case (default [`DFLT_REFUSE`](_autosummary/graze.media.html.md#graze.media.DFLT_REFUSE)).
  * **resolvers** ([`Optional`](https://docs.python.org/3/library/typing.html#typing.Optional)[[`dict`](https://docs.python.org/3/builtins/stdtypes.html#dict)[[`str`](https://docs.python.org/3/builtins/stdtypes.html#str), [`Callable`](https://docs.python.org/3/library/typing.html#typing.Callable)[[[`str`](https://docs.python.org/3/builtins/stdtypes.html#str)], [`Optional`](https://docs.python.org/3/library/typing.html#typing.Optional)[[`ResolvedShareLink`](_autosummary/graze.share_links.html.md#graze.share_links.ResolvedShareLink)]]]]) – Share-link adapters (default: [`graze.share_links.share_link_resolvers`](_autosummary/graze.share_links.html.md#graze.share_links.share_link_resolvers)).
  * **lookups** ([`Optional`](https://docs.python.org/3/library/typing.html#typing.Optional)[[`Mapping`](https://docs.python.org/3/library/typing.html#typing.Mapping)[[`str`](https://docs.python.org/3/builtins/stdtypes.html#str), [`Callable`](https://docs.python.org/3/library/typing.html#typing.Callable)[[[`ResolvedShareLink`](_autosummary/graze.share_links.html.md#graze.share_links.ResolvedShareLink), [`Callable`](https://docs.python.org/3/library/typing.html#typing.Callable)[[`...`](https://docs.python.org/3/builtins/constants.html#Ellipsis), [`GuardedResponse`](_autosummary/graze.guarded.html.md#graze.guarded.GuardedResponse)]], [`ResolvedShareLink`](_autosummary/graze.share_links.html.md#graze.share_links.ResolvedShareLink)]]]) – Per provider, a [`ShareLinkLookup`](_autosummary/graze.media.html.md#graze.media.ShareLinkLookup) that turns a link the resolvers
    could not (`direct_url is None`) into one that can be fetched, through the
    same guard as the file itself. Folder links never reach it.
  * **sink** ([`Optional`](https://docs.python.org/3/library/typing.html#typing.Optional)[[`BinaryIO`](https://docs.python.org/3/library/typing.html#typing.BinaryIO)]) – A binary file-like (a `SpooledTemporaryFile`, an open file): the body is
    written to it in chunks, after the first bytes have passed the content checks, so
    a large file never sits in memory. `FetchedMedia.data` is then `b''` (test
    `streamed_size is not None`, not `data`) and `size` counts the bytes written.
    A failure part-way (a budget, the network, the sink’s own `OSError`) leaves the
    partial write in the sink: it is the caller’s to discard.
  * **\*\*guarded_open_options** – Passed to [`graze.guarded.guarded_open()`](_autosummary/graze.guarded.html.md#graze.guarded.guarded_open). `untrusted`
    is `True` unless given: the messages are meant for whoever pasted the link.
* **Return type:**
  [`FetchedMedia`](_autosummary/graze.media.html.md#graze.media.FetchedMedia)

An HTML page and an empty body are always refused when `expect_kind` is given (that is
[`graze.content_kind.assert_content_kind()`](_autosummary/graze.content_kind.html.md#graze.content_kind.assert_content_kind)’s rule); `refuse` adds families refused
in any case.

Raises one of [`FETCH_MEDIA_ERRORS`](_autosummary/graze.media.html.md#graze.media.FETCH_MEDIA_ERRORS).

### graze.media.redact_url(url)

The URL with what can carry a secret removed: scheme, host and first path segment,
the segment cut short when it is long (some URLs carry the token there).

```pycon
>>> redact_url('https://www.dropbox.com/scl/fi/a1b2/clip.mp4?rlkey=SECRET&dl=0')
'https://www.dropbox.com/scl/…'
>>> redact_url('https://bit.ly/SECRETTOKEN')
'https://bit.ly/…'
>>> redact_url('https://api.telegram.org/bot123456:AAEhBP0av28/getFile')
'https://api.telegram.org/bot1…/…'
>>> redact_url('http://[::1]/a/b')
'http://[::1]/a/…'
>>> redact_url('not a url')
'(a link)'
```

* **Return type:**
  [`str`](https://docs.python.org/3/builtins/stdtypes.html#str)


# _autosummary/graze.share_links.html.md

# graze.share_links

Pure (network-free) resolution of cloud share links to direct-download URLs.

A *share link* is what a person copies out of Dropbox / Google Drive / OneDrive.
It is **not** a download URL: fetching it usually gets you an HTML preview page,
and — worse — what you get can depend on your `User-Agent` rather than on the
link. This module maps a pasted share link to a description of what it actually
denotes:

```default
share link  ->  ResolvedShareLink(provider, kind, direct_url, reason,
                                  download_endpoint)
```

Everything here is a `str -> description` mapping. \*\*No function in this module
opens a socket\*\*, which is the whole point: resolution is deterministic and
testable offline, while fetching (redirect policy, byte caps, content-type
assertions, SSRF protection) is a separate concern that belongs to the transport
layer, and archive expansion (a folder link is a ZIP, see [`ShareLinkKind`](_autosummary/graze.share_links.html.md#graze.share_links.ShareLinkKind))
belongs to the caller.

The two things a caller needs to know before fetching:

- **the direct URL** — or, honestly, that there isn’t one (some links genuinely
  need a provider API, and this module refuses rather than guess);
- **the kind** — a *file* and a *folder* are different operations. A Dropbox
  folder link downloads as a single ZIP that must be expanded into N assets.

Simple use — give me something I can fetch, or tell me why not:

```pycon
>>> direct_download_url('https://www.dropbox.com/scl/fi/a1b2/clip.mp4?rlkey=zz&dl=0')
'https://www.dropbox.com/scl/fi/a1b2/clip.mp4?rlkey=zz&dl=1'
```

```pycon
>>> direct_download_url('https://drive.google.com/drive/folders/1AbCdEf')
Traceback (most recent call last):
    ...
graze.share_links.ShareLinkResolutionError: Cannot resolve this google_drive link...
```

Full use — the whole description, including what kind of thing it is:

```pycon
>>> r = resolve_share_url('https://www.dropbox.com/scl/fo/x9/y?rlkey=zz&dl=0')
>>> r.provider, r.kind.value, r.resolved
('dropbox', 'archive', True)
>>> r.direct_url
'https://www.dropbox.com/scl/fo/x9/y?rlkey=zz&dl=1'
```

`kind == 'archive'` is the signal that the bytes are a ZIP of many members,
not one asset – `dol.FilesOfZip` is the tool for that half.

A URL that is nobody’s share link passes through unchanged:

```pycon
>>> r = resolve_share_url('https://example.com/video.mp4')
>>> r.provider, r.direct_url
('http', 'https://example.com/video.mp4')
```

Adding a provider is open-closed – register an adapter, no core edits:

```pycon
>>> def resolve_my_host(url):
...     if url.startswith('https://my.host/dl/'):
...         return ResolvedShareLink(
...             url=url, provider='my_host', kind=ShareLinkKind.FILE,
...             direct_url=url + '?raw=1',
...         )
>>> add_share_link_resolver('my_host', resolve_my_host)
>>> resolve_share_url('https://my.host/dl/thing').direct_url
'https://my.host/dl/thing?raw=1'
>>> del share_link_resolvers['my_host']  # (cleaning up after the example)
```

#### NOTE
this module is **not** a security boundary. It will happily hand back a URL
pointing anywhere; validating scheme/port/address and re-validating every redirect
hop is the transport layer’s job.

### Module Attributes

| [`ShareLinkResolver`](_autosummary/graze.share_links.html.md#graze.share_links.ShareLinkResolver)          | given a URL, return its resolution, or `None` for "not mine".                                                                                  |
|-----------------------------------------------------------------------------|------------------------------------------------------------------------------------------------------------------------------------------------|
| [`DROPBOX_CONTENT_HOST`](_autosummary/graze.share_links.html.md#graze.share_links.DROPBOX_CONTENT_HOST)       | The content host every share link redirects to (`dl.` itself, or a `<token>.dl.` subdomain).                                                   |
| [`DROPBOX_INLINE_PATH_PREFIX`](_autosummary/graze.share_links.html.md#graze.share_links.DROPBOX_INLINE_PATH_PREFIX) | Preview renditions on the content host (`/cd/0/inline/`, `/cd/0/inline2/`): served `Content-Disposition: inline`, so not attachment endpoints. |
| [`DROPBOX_PATH_KINDS`](_autosummary/graze.share_links.html.md#graze.share_links.DROPBOX_PATH_KINDS)         | Share-link path prefixes -> what they denote.                                                                                                  |
| [`share_link_resolvers`](_autosummary/graze.share_links.html.md#graze.share_links.share_link_resolvers)       | Provider adapters, tried in order; the first non-`None` result wins.                                                                           |
| [`PASSTHROUGH_SCHEMES`](_autosummary/graze.share_links.html.md#graze.share_links.PASSTHROUGH_SCHEMES)        | this module describes *fetchable web resources*, and unknown schemes are not that.                                                             |

### Functions

| [`add_share_link_resolver`](_autosummary/graze.share_links.html.md#graze.share_links.add_share_link_resolver)(provider, resolver)   | Register (or replace) a provider adapter.                                                                      |
|------------------------------------------------------------------------------------------------|----------------------------------------------------------------------------------------------------------------|
| [`direct_download_url`](_autosummary/graze.share_links.html.md#graze.share_links.direct_download_url)(url, \*[, resolvers])     | The URL to actually fetch, or raise [`ShareLinkResolutionError`](_autosummary/graze.share_links.html.md#graze.share_links.ShareLinkResolutionError). |
| [`is_attachment`](_autosummary/graze.share_links.html.md#graze.share_links.is_attachment)(headers)                        | Whether response `headers` say the body is a file download.                                                    |
| [`is_host_page`](_autosummary/graze.share_links.html.md#graze.share_links.is_host_page)(resolved, headers)               | Whether the response is the share host's own page, not the shared content.                                     |
| [`resolve_dropbox`](_autosummary/graze.share_links.html.md#graze.share_links.resolve_dropbox)(url)                          | Resolve a Dropbox share link by forcing `dl=1`.                                                                |
| [`resolve_google_drive`](_autosummary/graze.share_links.html.md#graze.share_links.resolve_google_drive)(url)                     | Resolve a Google Drive / Google Workspace URL.                                                                 |
| [`resolve_onedrive`](_autosummary/graze.share_links.html.md#graze.share_links.resolve_onedrive)(url)                         | Recognise a OneDrive / SharePoint share link, and refuse it.                                                   |
| [`resolve_share_url`](_autosummary/graze.share_links.html.md#graze.share_links.resolve_share_url)(url, \*[, resolvers])       | Describe what a share URL denotes and how (or whether) to fetch it.                                            |

### Classes

| [`ResolvedShareLink`](_autosummary/graze.share_links.html.md#graze.share_links.ResolvedShareLink)(url, provider, kind[, ...])   | What a share URL denotes, and how (or whether) to fetch it.            |
|--------------------------------------------------------------------------------------------------|------------------------------------------------------------------------|
| [`ShareLinkKind`](_autosummary/graze.share_links.html.md#graze.share_links.ShareLinkKind)(\*values)                         | What a share link denotes -- a file, an archive, a folder, or unknown. |

### Exceptions

| [`ShareLinkResolutionError`](_autosummary/graze.share_links.html.md#graze.share_links.ShareLinkResolutionError)([message, url, ...])   | Raised when a share link cannot be resolved to a direct-download URL.   |
|--------------------------------------------------------------------------------------------------|-------------------------------------------------------------------------|

### graze.share_links.DROPBOX_CONTENT_HOST *= 'dl.dropboxusercontent.com'*

The content host every share link redirects to (`dl.` itself, or a
`<token>.dl.` subdomain). A URL here *is* the download: never rewritten.

### graze.share_links.DROPBOX_INLINE_PATH_PREFIX *= '/cd/0/inline'*

Preview renditions on the content host (`/cd/0/inline/`, `/cd/0/inline2/`):
served `Content-Disposition: inline`, so not attachment endpoints.

### graze.share_links.DROPBOX_PATH_KINDS *= (('/scl/fi/', ShareLinkKind.FILE), ('/scl/fo/', ShareLinkKind.ARCHIVE), ('/s/', ShareLinkKind.FILE), ('/sh/', ShareLinkKind.ARCHIVE))*

Share-link path prefixes -> what they denote. `/s/` + `/sh/` are the legacy
forms; `/scl/fi/` + `/scl/fo/` are the ones Dropbox issues today.

### graze.share_links.PASSTHROUGH_SCHEMES *= ('http', 'https')*

this module
describes *fetchable web resources*, and unknown schemes are not that.

* **Type:**
  Schemes a plain URL may pass through with. Anything else is refused

### *class* graze.share_links.ResolvedShareLink(url, provider, kind, direct_url=None, reason=None, download_endpoint=False, filename=None)

Bases: [`object`](https://docs.python.org/3/builtins/functions.html#object)

What a share URL denotes, and how (or whether) to fetch it.

* **Parameters:**
  * **url** ([`str`](https://docs.python.org/3/builtins/stdtypes.html#str)) – The share URL as given (stripped of surrounding whitespace).
  * **provider** ([`str`](https://docs.python.org/3/builtins/stdtypes.html#str)) – Provider slug, e.g. `'dropbox'`, `'google_drive'`,
    `'onedrive'`, `'http'` (a plain URL that is nobody’s share link),
    or `'unknown'`.
  * **kind** ([`ShareLinkKind`](_autosummary/graze.share_links.html.md#graze.share_links.ShareLinkKind)) – See [`ShareLinkKind`](_autosummary/graze.share_links.html.md#graze.share_links.ShareLinkKind).
  * **direct_url** ([`Optional`](https://docs.python.org/3/library/typing.html#typing.Optional)[[`str`](https://docs.python.org/3/builtins/stdtypes.html#str)]) – A URL whose response body is the content – or `None` when
    the link cannot be resolved without a provider API.
  * **reason** ([`Optional`](https://docs.python.org/3/library/typing.html#typing.Optional)[[`str`](https://docs.python.org/3/builtins/stdtypes.html#str)]) – Why `direct_url` is `None`. Required whenever it is.
  * **download_endpoint** ([`bool`](https://docs.python.org/3/builtins/functions.html#bool)) – `direct_url` is the provider’s raw-download
    endpoint (Drive `uc?export=download`, Dropbox `dl=1`,
    `dl.dropboxusercontent.com`) rather than a page the provider serves
    on purpose (Docs `/pub`, `/export`, or any plain URL). On a
    download endpoint an HTML body is almost never the content: it is the
    sign-in, preview or virus-scan page (the exception is a shared file
    that is itself `.html`). Set by the adapter, which knows
    the forms; `False` means “not known to be one”, not “is a page”.
  * **filename** ([`Optional`](https://docs.python.org/3/library/typing.html#typing.Optional)[[`str`](https://docs.python.org/3/builtins/stdtypes.html#str)]) – The file’s name when the link carries it outside the download’s
    own headers (iCloud keeps it in the `#fragment`); `fetch_media` uses it
    when the response names none.

`direct_url` and `kind` are independent: a Google Workspace document is a
`FILE` that still has no resolvable download URL.

```pycon
>>> r = ResolvedShareLink('https://x/y', 'http', ShareLinkKind.FILE, 'https://x/y')
>>> r.resolved
True
```

An unresolved link must say why – an adapter that refuses silently is a bug:

```pycon
>>> ResolvedShareLink('https://x/y', 'nope', ShareLinkKind.UNKNOWN)
Traceback (most recent call last):
    ...
ValueError: An unresolved ResolvedShareLink must carry a reason (url: https://x/…)
```

#### *property* resolved *: [bool](https://docs.python.org/3/builtins/functions.html#bool)*

True when there is a direct URL to fetch.

### *class* graze.share_links.ShareLinkKind(\*values)

Bases: [`str`](https://docs.python.org/3/builtins/stdtypes.html#str), [`Enum`](https://docs.python.org/3/library/enum.html#enum.Enum)

What a share link denotes – a file, an archive, a folder, or unknown.

`ARCHIVE` is a refinement of `FILE`: the URL still resolves to one blob,
but that blob is a ZIP the caller must expand into N assets. Providers render
*folder* links this way (Dropbox does so even for a single-file folder).

`FOLDER` is the honest answer when a link denotes a folder and the provider
offers **no** URL that downloads it – listing it needs an API credential.

```pycon
>>> ShareLinkKind.ARCHIVE.value
'archive'
>>> ShareLinkKind('folder') is ShareLinkKind.FOLDER
True
```

### *exception* graze.share_links.ShareLinkResolutionError(message='', `*`, url=None, provider=None)

Bases: [`ValueError`](https://docs.python.org/3/builtins/exceptions.html#ValueError)

Raised when a share link cannot be resolved to a direct-download URL.

The message names the link by `redact_url()` only (share links
carry bearer secrets, and a message is what a surface echoes); the full URL is on
`url` and the provider on `provider`.

### graze.share_links.ShareLinkResolver

given a URL, return its resolution, or `None` for “not mine”.

* **Type:**
  An adapter

alias of `Callable`[[[`str`](https://docs.python.org/3/builtins/stdtypes.html#str)], [`ResolvedShareLink`](_autosummary/graze.share_links.html.md#graze.share_links.ResolvedShareLink) | [`None`](https://docs.python.org/3/builtins/constants.html#None)]

### graze.share_links.add_share_link_resolver(provider, resolver)

Register (or replace) a provider adapter.

`resolver` takes a URL and returns a [`ResolvedShareLink`](_autosummary/graze.share_links.html.md#graze.share_links.ResolvedShareLink), or `None`
to mean “not mine, try the next one”. Replacing an existing provider keeps its
position in the try-order; a new one is appended (so it is tried last).

Set `download_endpoint=True` on what your adapter returns when its
`direct_url` is the provider’s raw download: the default, `False`, tells
a host that an HTML body there may be the content.

* **Return type:**
  [`None`](https://docs.python.org/3/builtins/constants.html#None)

### graze.share_links.direct_download_url(url, `*`, resolvers=None)

The URL to actually fetch, or raise [`ShareLinkResolutionError`](_autosummary/graze.share_links.html.md#graze.share_links.ShareLinkResolutionError).

```pycon
>>> direct_download_url('https://drive.google.com/file/d/1AbC/view')
'https://drive.google.com/uc?export=download&id=1AbC'
>>> direct_download_url('https://1drv.ms/u/s!AbCd')
Traceback (most recent call last):
    ...
graze.share_links.ShareLinkResolutionError: Cannot resolve this onedrive link...
```

* **Return type:**
  [`str`](https://docs.python.org/3/builtins/stdtypes.html#str)

### graze.share_links.is_attachment(headers)

Whether response `headers` say the body is a file download.

True for `Content-Disposition: attachment` (any case, with or without a
`filename`); header names are matched case-insensitively.

```pycon
>>> is_attachment({'content-disposition': 'attachment; filename="a.mp3"'})
True
>>> is_attachment({'Content-Disposition': 'inline'}), is_attachment({})
(False, False)
```

* **Return type:**
  [`bool`](https://docs.python.org/3/builtins/functions.html#bool)

### graze.share_links.is_host_page(resolved, headers)

Whether the response is the share host’s own page, not the shared content.

A share host sends a file as an attachment and never sends its own pages
(sign-in, preview, virus scan) that way, so a response from a \*\*download
endpoint\*\* (`ResolvedShareLink.download_endpoint`) that did not come as
`Content-Disposition: attachment` is the host’s page, whatever its bytes
look like. That also keeps a shared `.html` or Markdown file ingestible
where the URL carries no file name (Drive `uc?id=`). Pure: it takes the
response headers (`GuardedResponse.headers`) and opens nothing. A link that
is not a download endpoint is never judged a host page here.

```pycon
>>> drive = resolve_share_url('https://drive.google.com/file/d/abc123/view')
>>> is_host_page(drive, {'Content-Type': 'text/html'})
True
>>> is_host_page(drive, {'Content-Disposition': 'attachment; filename="n.html"'})
False
>>> is_host_page(resolve_share_url('https://example.com/a.html'), {})
False
```

* **Return type:**
  [`bool`](https://docs.python.org/3/builtins/functions.html#bool)

### graze.share_links.resolve_dropbox(url)

Resolve a Dropbox share link by forcing `dl=1`.

Both the modern `/scl/` forms and the legacy `/s/` + `/sh/` forms; every
other query parameter (notably `rlkey`, which is a bearer secret) is kept
byte-for-byte.

```pycon
>>> r = resolve_dropbox('https://www.dropbox.com/s/a1/data.csv?dl=0')
>>> r.kind.value, r.direct_url
('file', 'https://www.dropbox.com/s/a1/data.csv?dl=1')
```

A folder link is an *archive* – one ZIP holding N members:

```pycon
>>> r = resolve_dropbox('https://www.dropbox.com/scl/fo/q7/z?rlkey=abc&st=t1')
>>> r.kind.value, r.direct_url
('archive', 'https://www.dropbox.com/scl/fo/q7/z?rlkey=abc&st=t1&dl=1')
```

Every resolved Dropbox link is the raw download, and so is a link pasted
already on the content host, which passes through untouched:

```pycon
>>> r.download_endpoint
True
>>> u = 'https://uc4a.dl.dropboxusercontent.com/cd/0/get/Ab/file'
>>> r = resolve_dropbox(u)
>>> r.direct_url == u, r.download_endpoint
(True, True)
```

The content host also serves *preview* renditions under `/cd/0/inline*/`
(`Content-Disposition: inline`). Those are the shared file itself, so they
pass through too, but are not asserted to be an attachment endpoint – else
[`is_host_page()`](_autosummary/graze.share_links.html.md#graze.share_links.is_host_page) would reject the file as Dropbox’s own page:

```pycon
>>> u = 'https://uc4a.dl.dropboxusercontent.com/cd/0/inline2/Ab/file'
>>> r = resolve_dropbox(u)
>>> r.direct_url == u, r.download_endpoint
(True, False)
```

Non-share Dropbox URLs are not this adapter’s business:

```pycon
>>> resolve_dropbox('https://www.dropbox.com/home') is None
True
>>> resolve_dropbox('https://example.com/s/a1/data.csv?dl=0') is None
True
```

* **Return type:**
  [`Optional`](https://docs.python.org/3/library/typing.html#typing.Optional)[[`ResolvedShareLink`](_autosummary/graze.share_links.html.md#graze.share_links.ResolvedShareLink)]

### graze.share_links.resolve_google_drive(url)

Resolve a Google Drive / Google Workspace URL.

Files resolve; **folders and Workspace documents are refused**, because
neither has a plain-URL download and pretending otherwise is how a folder id
ends up in a file-download URL.

```pycon
>>> resolve_google_drive('https://drive.google.com/file/d/1AbC/view').direct_url
'https://drive.google.com/uc?export=download&id=1AbC'
```

So does an account-indexed link (`/u/<n>/`, from a multi-account browser),
and the result is Drive’s raw-download endpoint:

```pycon
>>> r = resolve_google_drive('https://drive.google.com/u/1/file/d/1AbC/view')
>>> r.direct_url, r.download_endpoint
('https://drive.google.com/uc?export=download&id=1AbC', True)
```

A `resourcekey` (required by link-shared files created before 2021) is kept:

```pycon
>>> r = resolve_google_drive('https://drive.google.com/file/d/1AbC/view?resourcekey=0-x')
>>> r.direct_url
'https://drive.google.com/uc?export=download&id=1AbC&resourcekey=0-x'
```

A folder is a folder – refused, with the reason and the id to hand:

```pycon
>>> r = resolve_google_drive('https://drive.google.com/drive/folders/1FoLd')
>>> r.kind.value, r.direct_url is None
('folder', True)
>>> print(r.reason)
Google Drive folder links have no direct-download URL...
```

So is a native Google doc – a file, but not a downloadable one:

```pycon
>>> r = resolve_google_drive('https://docs.google.com/spreadsheets/d/1Sh/edit')
>>> r.kind.value, r.direct_url is None
('file', True)
```

…\*unless\* the caller already chose a format, which is the only thing the
refusal above was ever about:

```pycon
>>> u = 'https://docs.google.com/spreadsheets/d/1Sh/export?format=csv&gid=0'
>>> resolve_google_drive(u).direct_url == u
True
```

An export or published page is served on purpose, so it is *not* a download
endpoint – an HTML body there may be the document itself:

```pycon
>>> resolve_google_drive(u).download_endpoint
False
```

```pycon
>>> resolve_google_drive('https://example.com/file/d/1AbC/view') is None
True
```

* **Return type:**
  [`Optional`](https://docs.python.org/3/library/typing.html#typing.Optional)[[`ResolvedShareLink`](_autosummary/graze.share_links.html.md#graze.share_links.ResolvedShareLink)]

### graze.share_links.resolve_onedrive(url)

Recognise a OneDrive / SharePoint share link, and refuse it.

```pycon
>>> r = resolve_onedrive('https://1drv.ms/f/s!AbCd')
>>> r.provider, r.kind.value, r.direct_url is None
('onedrive', 'folder', True)
```

```pycon
>>> r = resolve_onedrive('https://contoso-my.sharepoint.com/:v:/g/personal/x/EaB')
>>> r.provider, r.kind.value
('onedrive', 'unknown')
```

An ordinary SharePoint document path is not a share link:

```pycon
>>> resolve_onedrive('https://contoso.sharepoint.com/sites/x/clip.mp4') is None
True
```

* **Return type:**
  [`Optional`](https://docs.python.org/3/library/typing.html#typing.Optional)[[`ResolvedShareLink`](_autosummary/graze.share_links.html.md#graze.share_links.ResolvedShareLink)]

### graze.share_links.resolve_share_url(url, `*`, resolvers=None)

Describe what a share URL denotes and how (or whether) to fetch it.

* **Parameters:**
  * **url** ([`str`](https://docs.python.org/3/builtins/stdtypes.html#str)) – The URL as a user pasted it. Surrounding whitespace is stripped.
  * **resolvers** ([`Optional`](https://docs.python.org/3/library/typing.html#typing.Optional)[[`dict`](https://docs.python.org/3/builtins/stdtypes.html#dict)[[`str`](https://docs.python.org/3/builtins/stdtypes.html#str), [`Callable`](https://docs.python.org/3/library/typing.html#typing.Callable)[[[`str`](https://docs.python.org/3/builtins/stdtypes.html#str)], [`Optional`](https://docs.python.org/3/library/typing.html#typing.Optional)[[`ResolvedShareLink`](_autosummary/graze.share_links.html.md#graze.share_links.ResolvedShareLink)]]]]) – Adapters to try, in order. Defaults to
    [`share_link_resolvers`](_autosummary/graze.share_links.html.md#graze.share_links.share_link_resolvers); pass your own to test in isolation.
* **Return type:**
  [`ResolvedShareLink`](_autosummary/graze.share_links.html.md#graze.share_links.ResolvedShareLink)
* **Returns:**
  A [`ResolvedShareLink`](_autosummary/graze.share_links.html.md#graze.share_links.ResolvedShareLink). Never raises for an unresolvable link –
  the refusal is in the return value (`direct_url is None` plus a
  `reason`). Use [`direct_download_url()`](_autosummary/graze.share_links.html.md#graze.share_links.direct_download_url) when you want the raise.

```pycon
>>> resolve_share_url('  https://www.dropbox.com/s/a1/x.csv?dl=0  ').direct_url
'https://www.dropbox.com/s/a1/x.csv?dl=1'
>>> resolve_share_url('https://example.com/a.mp4').provider
'http'
>>> resolve_share_url('ftp://example.com/a.mp4').resolved
False
```

### graze.share_links.share_link_resolvers *: [dict](https://docs.python.org/3/builtins/stdtypes.html#dict)[[str](https://docs.python.org/3/builtins/stdtypes.html#str), [Callable](https://docs.python.org/3/library/typing.html#typing.Callable)[[[str](https://docs.python.org/3/builtins/stdtypes.html#str)], [Optional](https://docs.python.org/3/library/typing.html#typing.Optional)[[ResolvedShareLink](_autosummary/graze.share_links.html.md#graze.share_links.ResolvedShareLink)]]]* *= {'dropbox': <function resolve_dropbox>, 'google_drive': <function resolve_google_drive>, 'onedrive': <function resolve_onedrive>}*

Provider adapters, tried in order; the first non-`None` result wins. Open-closed:
extend it with [`add_share_link_resolver()`](_autosummary/graze.share_links.html.md#graze.share_links.add_share_link_resolver) instead of editing this module.


# _autosummary/graze.util.html.md

# graze.util

Utils

### Functions

| [`add_special_url_route`](_autosummary/graze.util.html.md#graze.util.add_special_url_route)(condition, ...)             | Add a special url route, i.e. a function that downloads a url's contents for a specific condition on the url.   |
|----------------------------------------------------------------------------------------------------|-----------------------------------------------------------------------------------------------------------------|
| [`chks_of_url_contents`](_autosummary/graze.util.html.md#graze.util.chks_of_url_contents)(url, \*[, chk_size, ...])    | Yield chunks of a url's contents.                                                                               |
| [`clog`](_autosummary/graze.util.html.md#graze.util.clog)(condition, \*args[, log_func])               | Conditional log                                                                                                 |
| [`download_from_google_drive`](_autosummary/graze.util.html.md#graze.util.download_from_google_drive)(url[, file, ...])      | Download a file from a Google Drive URL.                                                                        |
| [`download_from_share_link`](_autosummary/graze.util.html.md#graze.util.download_from_share_link)(url[, file, ...])        | Resolve a share link to its direct-download URL, then download that.                                            |
| [`download_from_special_url`](_autosummary/graze.util.html.md#graze.util.download_from_special_url)(url[, file, ...])       | Download a url's contents, using a special url route.                                                           |
| [`download_url_contents`](_autosummary/graze.util.html.md#graze.util.download_url_contents)(url[, file, chk_size, ...]) | Download url contents into a `file` object, or return bytes if `file` is None.                                  |
| [`get_content_size`](_autosummary/graze.util.html.md#graze.util.get_content_size)(url, \*[, default])              | Get the content size of a url, if available, without downloading the content.                                   |
| [`google_drive_download_url`](_autosummary/graze.util.html.md#graze.util.google_drive_download_url)(url)                    | Get the direct-download url of a Google Drive FILE url.                                                         |
| [`handle_missing_dir`](_autosummary/graze.util.html.md#graze.util.handle_missing_dir)(dirpath[, prefix_msg, ...])    | Make `dirpath` (`~` expanded) if it is missing, asking the user first if `ask_first`.                           |
| [`human_readable_bytes`](_autosummary/graze.util.html.md#graze.util.human_readable_bytes)(num_of_bytes, \*[, ...])     | Convert a number of bytes into a human-readable format with units.                                              |
| [`inner_most`](_autosummary/graze.util.html.md#graze.util.inner_most)(store, arg, method)                    | The last (innermost) translation of `arg` by `method` in a stack of wrapped stores.                             |
| [`is_dropbox_url`](_autosummary/graze.util.html.md#graze.util.is_dropbox_url)(url)                               | Whether `url` is a dropbox share link.                                                                          |
| [`is_google_drive_url`](_autosummary/graze.util.html.md#graze.util.is_google_drive_url)(url)                          | Whether `url` is a google_drive share link.                                                                     |
| [`is_onedrive_url`](_autosummary/graze.util.html.md#graze.util.is_onedrive_url)(url)                              | Whether `url` is a onedrive share link.                                                                         |
| [`is_share_url_of`](_autosummary/graze.util.html.md#graze.util.is_share_url_of)(provider)                         | Make a predicate: "is this URL a share link of `provider`?".                                                    |
| [`is_special_url`](_autosummary/graze.util.html.md#graze.util.is_special_url)(url)                               | Check if a url is a special url, i.e. if it has a special url route.                                            |
| [`last_element`](_autosummary/graze.util.html.md#graze.util.last_element)(iterable, \*[, default])             | Returns the last element of an iterable, or a default if the iterable is empty.                                 |
| [`original_url_of_tiny_url`](_autosummary/graze.util.html.md#graze.util.original_url_of_tiny_url)(tiny_url)                | Expands a short URL by making a HEAD request and following the redirection.                                     |
| [`store_trans_path`](_autosummary/graze.util.html.md#graze.util.store_trans_path)(store, arg, method)              | Yield the successive translations of `arg` by `method` through a stack of wrapped stores.                       |
| [`tiny_url`](_autosummary/graze.util.html.md#graze.util.tiny_url)(long_url)                                | Shortens a long URL by directly calling the TinyURL API endpoint.                                               |
| [`url_with_virus_scan_confirmation_token`](_autosummary/graze.util.html.md#graze.util.url_with_virus_scan_confirmation_token)(url, ...)  | The url that confirms the download `page_html` (Google Drive's virus-scan page) asks about.                     |

### graze.util.add_special_url_route(condition, url_download_func)

Add a special url route, i.e. a function that downloads a url’s contents
for a specific condition on the url.

* **Return type:**
  [`None`](https://docs.python.org/3/builtins/constants.html#None)

### graze.util.bytes_of_url_content(url, `*`, file=None, chk_size=1024, user_agent='Wget/1.16 (linux-gnu)', check_response=None)

Download url contents into a `file` object, or return bytes if `file` is None.

Nothing is written, and no file is made, before the first bytes are there and
`check_response` (see `chks_of_url_contents`) has let them pass.

### graze.util.chks_of_url_contents(url, `*`, chk_size=1024, user_agent='Wget/1.16 (linux-gnu)', check_response=None)

Yield chunks of a url’s contents.

`check_response(response, head)` is called with the first bytes before any is
yielded: it raises to refuse the response.

### graze.util.clog(condition, \*args, log_func=<built-in function print>, \*\*kwargs)

Conditional log

```pycon
>>> clog(False, "logging this")
>>> clog(True, "logging this")
logging this
```

One common usage is when there’s a verbose flag that allows the user to specify
whether they want to log or not. Instead of having to litter your code with
`if verbose:` statements you can just do this:

```pycon
>>> verbose = True  # say versbose is True
>>> _clog = clog(verbose)  # makes a clog with a fixed condition
>>> _clog("logging this")
logging this
```

You can also choose a different log function:

```pycon
>>> _clog = clog(True, log_func=lambda x: print(f"hello {x}"))
>>> _clog("logging this")
hello logging this
```

### graze.util.download_from_google_drive(url, file=None, `*`, chk_size=1024, user_agent='Wget/1.16 (linux-gnu)', skip_virus_scan_confirmation_page=False)

Download a file from a Google Drive URL.
Will write the downloaded contents bytes to `file`, which can be a local file path
or file-like object.
If `file=None`, returns the bytes of the contents of the url.

Only FILE urls (`...drive.google.com/file/d/{file_id}...`, `/open?id=`, and the
already-direct `/uc?...id=` and `drive.usercontent.google.com/download?id=` forms)
can be downloaded. A *folder* url, or a Google Workspace document (docs, sheets,
slides, forms), raises `ShareLinkResolutionError` – see
`google_drive_download_url`.

For a file too large for its virus scan, Drive answers with a page asking to confirm.
With `skip_virus_scan_confirmation_page=True` (what `graze` uses) the confirmation is
followed, and any other page of Drive’s (sign in, over quota) raises
`ContentKindMismatch`. By default you get whatever Drive answers, page included.

### graze.util.download_from_share_link(url, file=None, `*`, chk_size=1024, user_agent='Wget/1.16 (linux-gnu)')

Resolve a share link to its direct-download URL, then download that.

Raises `ShareLinkResolutionError` (a `ValueError`) when the link cannot be
resolved without a provider API – deliberately, in preference to fetching the
share URL itself and silently storing an HTML preview page as if it were the
asset. For the same reason, raises `ContentKindMismatch` (also a `ValueError`) when
the host answers with a page of its own instead of the file.

Note that what comes back may be an *archive*: a Dropbox folder link downloads
as a single ZIP holding every member. Check
`resolve_share_url(url).kind == ShareLinkKind.ARCHIVE` and expand it (e.g. with
`dol.FilesOfZip`) rather than treating those bytes as one asset.

### graze.util.download_from_special_url(url, file=None, chk_size=1024, user_agent='Wget/1.16 (linux-gnu)')

Download a url’s contents, using a special url route.

### graze.util.download_url_contents(url, file=None, `*`, chk_size=1024, user_agent='Wget/1.16 (linux-gnu)', check_response=None)

Download url contents into a `file` object, or return bytes if `file` is None.

Nothing is written, and no file is made, before the first bytes are there and
`check_response` (see `chks_of_url_contents`) has let them pass.

### graze.util.get_content_size(url, `*`, default=None)

Get the content size of a url, if available, without downloading the content.

### graze.util.google_drive_download_url(url)

Get the direct-download url of a Google Drive FILE url.

Raises `ShareLinkResolutionError` for a *folder* URL (enumerating one needs the
Drive API) and for a Google Workspace document (those must be exported, and the
format is a caller decision) – rather than build a file-download URL out of a
folder id, which is what graze used to do.

```pycon
>>> google_drive_download_url('https://drive.google.com/file/d/1Ab/view')
'https://drive.google.com/uc?export=download&id=1Ab'
```

### graze.util.handle_missing_dir(dirpath, prefix_msg='', ask_first=True, verbose=True)

Make `dirpath` (`~` expanded) if it is missing, asking the user first if `ask_first`.

* **Return type:**
  [`None`](https://docs.python.org/3/builtins/constants.html#None)

### graze.util.human_readable_bytes(num_of_bytes, `*`, approx_marker='~', n_digits=4, base=1000, units=('B', 'KB', 'MB', 'GB', 'TB', 'PB'))

Convert a number of bytes into a human-readable format with units.

* **Parameters:**
  * **num_of_bytes** ([`int`](https://docs.python.org/3/builtins/functions.html#int)) – The number of bytes.
  * **approx_marker** ([*str*](https://docs.python.org/3/builtins/stdtypes.html#str) *,* *optional*) – Marker indicating approximation. Defaults to “~”.
  * **n_digits** ([*int*](https://docs.python.org/3/builtins/functions.html#int) *,* *optional*) – Number of significant digits in the output. Defaults to 4.
  * **base** ([*int*](https://docs.python.org/3/builtins/functions.html#int) *,* *optional*) – Conversion base, 1024 or 1000. Defaults to 1000.
  * **units** ([*tuple*](https://docs.python.org/3/builtins/stdtypes.html#tuple) *,* *optional*) – Units for conversion. Defaults to (‘B’, ‘KB’, ‘MB’, ‘GB’, ‘TB’, ‘PB’).
* **Returns:**
  Human-readable string representing the number of bytes.
* **Return type:**
  [`str`](https://docs.python.org/3/builtins/stdtypes.html#str)

### Examples

```pycon
>>> human_readable_bytes(123456)
'~123.456KB'
>>> human_readable_bytes(123456789)
'~123.457MB'
```

Using `base=1000` (default) is the International System of Units (SI) standard.
But base=1024 is a common practice in computing.

```pycon
>>> human_readable_bytes(123456789, base=1024)
'~117.738MB'
```

```pycon
>>> human_readable_bytes(1234567890123)
'~1.235TB'
```

#### TIP
Use `functools.partial` to customize the function to your needs.

```pycon
>>> from functools import partial
>>> readable = partial(
...     human_readable_bytes,
...     approx_marker='approximately ',
...     units=(' bytes', ' kilobytes')
... )
>>> readable(123456)
'approximately 123.456 kilobytes'
```

Note how the function starts using the scientific notation when it runs out of
units.

```pycon
>>> readable(123456789)
'approximately 1.235e+08 kilobytes'
```

### graze.util.inner_most(store, arg, method)

The last (innermost) translation of `arg` by `method` in a stack of wrapped stores.

### graze.util.inner_most_key(store, arg, `*`, method='_id_of_key')

The last (innermost) translation of `arg` by `method` in a stack of wrapped stores.

### graze.util.is_dropbox_url(url)

Whether `url` is a dropbox share link.

* **Return type:**
  [`bool`](https://docs.python.org/3/builtins/functions.html#bool)

### graze.util.is_google_drive_url(url)

Whether `url` is a google_drive share link.

* **Return type:**
  [`bool`](https://docs.python.org/3/builtins/functions.html#bool)

### graze.util.is_onedrive_url(url)

Whether `url` is a onedrive share link.

* **Return type:**
  [`bool`](https://docs.python.org/3/builtins/functions.html#bool)

### graze.util.is_share_url_of(provider)

Make a predicate: “is this URL a share link of `provider`?”.

```pycon
>>> is_dropbox = is_share_url_of('dropbox')
>>> is_dropbox('https://www.dropbox.com/scl/fo/q7/z?rlkey=abc&dl=0')
True
>>> is_dropbox('https://example.com/data.csv')
False
```

* **Return type:**
  [`Callable`](https://docs.python.org/3/library/collections.abc.html#collections.abc.Callable)[[[`str`](https://docs.python.org/3/builtins/stdtypes.html#str)], [`bool`](https://docs.python.org/3/builtins/functions.html#bool)]

### graze.util.is_special_url(url)

Check if a url is a special url, i.e. if it has a special url route.

* **Return type:**
  [`bool`](https://docs.python.org/3/builtins/functions.html#bool)

### graze.util.last_element(iterable, `*`, default=None)

Returns the last element of an iterable, or a default if the iterable is empty.

### graze.util.original_url_of_tiny_url(tiny_url)

Expands a short URL by making a HEAD request and following the redirection.

* **Parameters:**
  **tiny_url** ([*str*](https://docs.python.org/3/builtins/stdtypes.html#str)) – The shortened TinyURL.
* **Returns:**
  The original long URL, or an error message if expansion fails.
* **Return type:**
  [*str*](https://docs.python.org/3/builtins/stdtypes.html#str)

### graze.util.store_trans_path(store, arg, method)

Yield the successive translations of `arg` by `method` through a stack of wrapped stores.

### graze.util.tiny_url(long_url)

Shortens a long URL by directly calling the TinyURL API endpoint.

* **Parameters:**
  **long_url** ([*str*](https://docs.python.org/3/builtins/stdtypes.html#str)) – The URL to be shortened.
* **Returns:**
  The shortened TinyURL, or an error message.
* **Return type:**
  [*str*](https://docs.python.org/3/builtins/stdtypes.html#str)

### graze.util.unravel_key(store, arg, `*`, method='_id_of_key')

Yield the successive translations of `arg` by `method` through a stack of wrapped stores.

### graze.util.url_with_virus_scan_confirmation_token(url, page_html)

The url that confirms the download `page_html` (Google Drive’s virus-scan page) asks about.

It is where the page’s form leads, or `url` with the page’s `confirm` token appended.


# about-this-build.html.md

# About this build

This documentation was built on **2026-12-23 13:16 UTC** from commit 56d9fa9 on branch master, for **graze 0.1.64** (from pyproject.toml).

#### WARNING
The documentation and the package may be misaligned:

- The documented version (0.1.64) is behind the latest release on PyPI (0.1.65): `pip install graze` gives newer code than these docs describe.

## Source

|                     |                                          |
|---------------------|------------------------------------------|
| Commit              | 56d9fa9e1164f54938e1220b78f7b613ae7c8620 |
| Branch              | master                                   |
| Tags at this commit | none                                     |
| Working tree        | clean                                    |
| Remote              | https://github.com/thorwhalen/graze      |

## Continuous integration

|              |                                                                               |
|--------------|-------------------------------------------------------------------------------|
| Repository   | thorwhalen/graze                                                              |
| Run          | 51341251892                                                                   |
| Ref          | refs/heads/master                                                             |
| Event commit | 56d9fa9e1164f54938e1220b78f7b613ae7c8620 (in the history of the built commit) |

## Tools

|          |         |
|----------|---------|
| epythet  | 0.2.26  |
| Sphinx   | 9.1.1   |
| docutils | 0.22.4  |
| Python   | 3.12.16 |

## Configuration as resolved

|               |                           |
|---------------|---------------------------|
| theme         | auto (Sphinx theme furo)  |
| accent        | #006096                   |
| api_generator | autosummary               |
| ignore        | tests/, scrap/, examples/ |
| agent_outputs | true                      |
| aggregates    | md                        |
| ai_artifacts  | true                      |

## Package on PyPI

Latest release: 0.1.65, newer than the documented version (0.1.64).

## Reproduce

```bash
git clone https://github.com/thorwhalen/graze && cd graze
git checkout 56d9fa9e1164f54938e1220b78f7b613ae7c8620
pip install "epythet==0.2.26"
epythet quickstart . --ignore tests/ scrap/ examples/
```

The same data, for machines: build_info.json (schema version 1).


