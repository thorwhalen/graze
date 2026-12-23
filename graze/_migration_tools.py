"""
Migration tools
"""

import os
from graze.base import (
    pjoin,
    wrap_kvs,
    LocalFiles,
    psep,
    add_ipython_key_completions,
    DFLT_GRAZE_DIR,
    Files,
    LocalGrazed,
)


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
                    f"Some files of this folder are named 'grazed' (version 2) and some "
                    f"are not: move those that do not belong, or give old_grazer: {src_root}"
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


def _migrate_versions(src_root=DFLT_GRAZE_DIR, old_grazer=None) -> None:
    if not src_root:
        raise ValueError("src_root is empty: name the folder to migrate")
    src_root = os.path.realpath(os.path.expanduser(src_root))
    if not os.path.isdir(src_root):
        raise NotADirectoryError(src_root)
    old_grazer = _get_old_grazer(src_root, old_grazer)
    list(old_grazer(src_root))  # a key of another version raises here, not halfway
    bak_root = src_root + "_bak"
    if os.path.lexists(bak_root):
        raise FileExistsError(f"{bak_root} is in the way: move an earlier backup first")

    print(f"moving {src_root} to {bak_root}")
    os.rename(src_root, bak_root)  # whole: nothing is copied, so nothing is missed
    try:
        os.mkdir(src_root)
        not_taken = _names_not_taken(bak_root, LocalFiles(bak_root))
        print(
            f"Copy backup files of {bak_root} to {src_root} using current url2path mapping"
        )
        LocalGrazed(src_root).update(old_grazer(bak_root))
    except BaseException:
        print(
            f"The migration stopped. Every file is in {bak_root}: to go back, remove "
            f"{src_root} and rename {bak_root} to {src_root}"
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
