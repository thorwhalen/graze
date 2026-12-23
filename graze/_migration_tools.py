"""
Migration tools
"""

import errno
import os
import shutil
from collections.abc import Iterator
from random import choices
from string import ascii_lowercase

from graze.base import (
    pjoin,
    wrap_kvs,
    LocalFiles,
    psep,
    add_ipython_key_completions,
    DFLT_GRAZE_DIR,
    Files,
    LocalGrazed,
    url_to_localpath,
)
from graze.util import _ensure_dirs_of_file_exists


@add_ipython_key_completions
@wrap_kvs(
    key_decoder=lambda _id: (
        _id.replace(psep, "/").replace("https/", "https://").replace("http/", "http://")
    ),
    key_encoder=lambda k: k.replace("https://", "https/").replace("http://", "http/"),
)
class LocalGrazedVersion01(LocalFiles):
    """LocalFiles using url as keys"""


class _KeyMapVersion02:
    CONTENT_FILENAME = "grazed"
    CONTENT_PATH_SUFFIX = psep + CONTENT_FILENAME
    CONTENT_FILENAME_INDEX = -len(CONTENT_PATH_SUFFIX)

    def url_to_localpath(url: str) -> str:
        path = url.replace("https://", "https/").replace("http://", "http/")
        return pjoin(path, _KeyMapVersion02.CONTENT_FILENAME)

    def localpath_to_url(path: str) -> str:
        assert path.endswith(psep + _KeyMapVersion02.CONTENT_FILENAME), (
            f"Not a valid key: {path}"
        )
        # remove the /CONTENT_FILENAME part
        path = path[: _KeyMapVersion02.CONTENT_FILENAME_INDEX]
        path = path.replace(psep, "/")
        return path.replace("https/", "https://").replace("http/", "http://")


@add_ipython_key_completions
@wrap_kvs(
    key_decoder=_KeyMapVersion02.localpath_to_url,
    key_encoder=_KeyMapVersion02.url_to_localpath,
)
class LocalGrazedVersion02(LocalFiles):
    """LocalFiles using url as keys"""


def _middle_folders(path):
    return path.split(psep)[1:-1]


def is_a_version_3_graze_folder(rootdir):
    """Whether every folder level under ``rootdir`` ends with ``_f`` (the layout of graze version 3)."""
    from itertools import chain
    from dol import FilesReader

    return all(
        map(
            lambda x: x.endswith("_f"),
            chain.from_iterable(map(_middle_folders, FilesReader(rootdir))),
        )
    )


def _get_old_grazer(src_root=DFLT_GRAZE_DIR, old_grazer=None):
    if old_grazer is None:
        is_version_2 = {path.endswith(psep + "grazed") for path in Files(src_root)}
        if False not in is_version_2:
            return LocalGrazedVersion02
        elif not is_a_version_3_graze_folder(src_root):
            if True in is_version_2:
                raise RuntimeError(
                    f"Some files of this folder are named 'grazed', as all are in version "
                    f"2, and some are not. If it is a version 1 cache with urls that end in "
                    f"/grazed, give old_grazer=1; if not, move the files that do not "
                    f"belong: {src_root}"
                )
            return LocalGrazedVersion01
        else:
            raise RuntimeError(
                f"This folder seems to already using the newest version (3) of "
                f"url_to_filepath: {src_root}"
            )

    grazers = {1: LocalGrazedVersion01, 2: LocalGrazedVersion02}
    if old_grazer not in grazers:
        raise ValueError(
            f"old_grazer is one of {list(grazers)} or None: {old_grazer!r}"
        )
    return grazers[old_grazer]


def _names_not_taken(rootdir, taken) -> list:
    """The files, links and unreadable folders under ``rootdir`` that are not in ``taken``.

    Relative paths, the hidden ones included. A link to a folder counts as taken when
    its files are.
    """
    unreadable = []
    names = {
        os.path.join(folder, name)
        for folder, subfolders, files in os.walk(
            rootdir, onerror=lambda e: unreadable.append(e.filename)
        )
        for name in (*files, *subfolders)
        if name in files or os.path.islink(os.path.join(folder, name))
    }
    names = {os.path.relpath(path, rootdir) for path in (*names, *unreadable)}
    taken = set(taken)
    parents = {k[:i] for k in taken for i, c in enumerate(k) if c == psep}
    return sorted(names - taken - parents)


#: Errors that say nothing about a name: the disk is full, or too many files are open.
_NOT_ABOUT_A_NAME = {errno.ENOSPC, errno.EDQUOT, errno.EMFILE, errno.ENFILE}


def _mkdir_beside(root) -> tuple:
    """A new folder beside ``root``, and an empty one in it (or itself) whose path is as
    long as that of ``root``: the same paths fit in it."""
    parent, name = os.path.split(root)
    # The limit of a path counts bytes. That of a name may count letters, so a name of
    # many bytes becomes several folders.
    length = len(os.fsencode(name))
    for _ in range(100):
        letters = choices(ascii_lowercase, k=length)
        letters[199 : length - 1 : 200] = os.sep * len(range(199, length - 1, 200))
        names = "".join(letters)
        top = os.path.join(parent, names.split(os.sep)[0])
        try:
            os.mkdir(top)
        except FileExistsError:
            continue
        os.makedirs(os.path.join(parent, names), exist_ok=True)
        return top, os.path.join(parent, names)
    raise FileExistsError(f"No free name of {length} letters in {parent}")


def _obstacles(root, bak_root, keys) -> Iterator[str]:
    """Why the files of ``root``, cached for the urls ``keys``, cannot all be migrated.

    They will be read from ``bak_root``, where a path is longer.

    The new names are tried out with empty files in a folder beside ``root``, removed
    after: only the file system knows how long a name may be and which are the same to it.
    """
    for path in LocalFiles(root):
        try:
            open(os.path.join(root, path), "rb").close()
        except OSError as error:
            yield f"cannot be read ({error.strerror}): {path!a}"
        try:
            os.stat(os.path.join(bak_root, path))
        except FileNotFoundError:
            pass  # as it should be: nothing is there yet
        except OSError as error:
            yield f"cannot be read in {bak_root} ({error.strerror}): {path!a}"

    top, trial = _mkdir_beside(root)
    try:
        for key in keys:
            path = url_to_localpath(key)
            try:
                _ensure_dirs_of_file_exists(os.path.join(trial, path))
                open(os.path.join(trial, path), "xb").close()
            except (FileExistsError, NotADirectoryError, IsADirectoryError):
                yield f"needs a file or folder name another url needs too: {key!a}"
            except OSError as error:
                if error.errno in _NOT_ABOUT_A_NAME:
                    raise
                yield f"cannot be written as {path!a} ({error.strerror}): {key!a}"
    finally:
        shutil.rmtree(top)


def _migrate_versions(src_root=DFLT_GRAZE_DIR, old_grazer=None) -> None:
    if not src_root:
        raise ValueError("src_root is empty: name the folder to migrate")
    src_root = os.path.realpath(os.path.expanduser(src_root))
    if not os.path.isdir(src_root):
        raise NotADirectoryError(src_root)
    old_grazer = _get_old_grazer(src_root, old_grazer)
    keys = list(old_grazer(src_root))  # a key of another version raises here
    bak_root = src_root + "_bak"
    if os.path.lexists(bak_root):
        raise FileExistsError(f"{bak_root} is in the way: move an earlier backup first")

    obstacles = sorted(_obstacles(src_root, bak_root, keys))
    if obstacles:
        raise RuntimeError(
            f"{src_root} cannot be migrated as it is, and nothing was changed. Move or "
            f"rename these first:\n" + "\n".join(obstacles)
        )

    print(f"moving {src_root} to {bak_root}")
    os.rename(src_root, bak_root)  # whole: nothing is copied, so nothing is missed
    try:
        # Listed while src_root is not there: a link to it adds nothing on the way
        old = old_grazer(bak_root)
        keys = list(old)
        not_taken = _names_not_taken(bak_root, LocalFiles(bak_root))
        os.mkdir(src_root)
        print(
            f"Copy backup files of {bak_root} to {src_root} using current url2path mapping"
        )
        LocalGrazed(src_root).update((key, old[key]) for key in keys)
    except BaseException:
        print(
            f"The migration stopped. Every file is in {bak_root}: to go back, remove "
            f"{src_root} (if it is there) and rename {bak_root} to {src_root}"
        )
        raise

    if not_taken:
        print(
            f"{len(not_taken)} files are in the backup only (hidden, links, unreadable):"
        )
        for name in not_taken:
            print(ascii(name))
    print(
        f"Done -- check if things work, and if they do, delete the backup folder: "
        f"{bak_root}"
    )


def change_files_to_new_url_to_filepath_format(
    src_root=DFLT_GRAZE_DIR, old_grazer=None
):
    """Util function to convert existing local files to new version of
    the url_to_localpath mapping.

    Relevant issue: https://github.com/thorwhalen/graze/issues/1

    """

    return _migrate_versions(src_root, old_grazer)
