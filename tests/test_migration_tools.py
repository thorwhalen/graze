"""The migration of an old cache folder: every file is kept, however the folder is spelled."""

import errno
import os
from pathlib import Path

import pytest

from graze import _migration_tools
from graze.base import LocalGrazed
from graze._migration_tools import change_files_to_new_url_to_filepath_format

CONTENTS = {
    "http://www.example.com/data/one.csv": b"a,b",
    "https://example.org/two": b"2",
}


@pytest.fixture
def old_cache(tmp_path, monkeypatch):
    """A version 2 cache (``.../<url path>/grazed``) in ``tmp_path/cache``; prompts answered yes."""
    monkeypatch.setattr("builtins.input", lambda *_: "Y")
    monkeypatch.chdir(tmp_path)
    monkeypatch.setenv("HOME", str(tmp_path))
    monkeypatch.setenv("USERPROFILE", str(tmp_path))
    root = tmp_path / "cache"
    for url, content in CONTENTS.items():
        file = root / url.replace("://", "/") / "grazed"
        file.parent.mkdir(parents=True)
        file.write_bytes(content)
    return root


def _link(link, target):
    link.parent.mkdir(exist_ok=True)
    try:
        link.symlink_to(target, target_is_directory=target.is_dir())
    except OSError:
        pytest.skip("this system makes no symlinks")
    return str(link)


SPELLINGS = {
    "plain": lambda root: str(root),
    "slash": lambda root: str(root) + os.sep,
    "slashes": lambda root: str(root) + os.sep * 3,
    "dot": lambda root: os.path.join(str(root), "."),
    "relative": lambda root: "cache" + os.sep,
    "through a link": lambda root: _link(root.parent / "link", root),
    "home": lambda root: os.path.join("~", "cache", ""),
}
if os.name != "nt":  # Windows drops ".." from the text, so this names another folder there
    SPELLINGS["beside a link"] = lambda root: os.path.join(
        _link(root.parent / "elsewhere" / "link", root), "..", "cache"
    )


@pytest.mark.parametrize("spelling", SPELLINGS)
def test_migration_keeps_every_file(old_cache, spelling):
    change_files_to_new_url_to_filepath_format(SPELLINGS[spelling](old_cache), 2)
    assert dict(LocalGrazed(str(old_cache))) == CONTENTS
    backup = old_cache.with_name("cache_bak")
    kept = sorted(p.read_bytes() for p in backup.rglob("*") if p.is_file())
    assert kept == sorted(CONTENTS.values())


def _files(root):
    return {p.relative_to(root): p.read_bytes() for p in root.rglob("*") if p.is_file()}


def test_what_the_new_cache_does_not_take_is_named_and_kept_in_the_backup(old_cache, capsys):
    hidden = old_cache / "https" / "example.org" / ".hidden" / "y" / "grazed"
    hidden.parent.mkdir(parents=True)
    hidden.write_bytes(b"h")
    (old_cache / ".meta").write_bytes(b"m")
    before = _files(old_cache)
    change_files_to_new_url_to_filepath_format(str(old_cache), 2)
    assert dict(LocalGrazed(str(old_cache))) == CONTENTS
    assert _files(old_cache.with_name("cache_bak")) == before
    said = capsys.readouterr().out
    assert "2 files are in the backup only" in said
    assert "'.meta'" in said and ascii(str(hidden.relative_to(old_cache))) in said


@pytest.mark.parametrize("in_the_way", ["folder", "link", "dangling link"])
def test_an_earlier_backup_is_not_touched(old_cache, in_the_way):
    backup = old_cache.with_name("cache_bak")
    if in_the_way == "folder":
        backup.mkdir()
        (backup / "earlier").write_bytes(b"e")
    else:
        _link(backup, old_cache if in_the_way == "link" else old_cache / "nowhere")
    before = _files(old_cache.parent)
    with pytest.raises(FileExistsError, match="cache_bak"):
        change_files_to_new_url_to_filepath_format(str(old_cache), 2)
    assert _files(old_cache.parent) == before


@pytest.mark.parametrize(
    "folder, version, error",
    [("", 2, ValueError), ("nowhere", 2, NotADirectoryError), ("cache", 7, ValueError), ("cache", "2", ValueError)],
)
def test_a_call_that_cannot_be_right_changes_nothing(old_cache, folder, version, error):
    before = _files(old_cache.parent)
    with pytest.raises(error):
        change_files_to_new_url_to_filepath_format(folder, version)
    assert _files(old_cache.parent) == before


@pytest.mark.parametrize("version", [1, None])
def test_a_version_1_cache_is_migrated(tmp_path, old_cache, version):
    first = tmp_path / "first"
    for url, content in CONTENTS.items():
        file = first / url.replace("://", "/")
        file.parent.mkdir(parents=True)
        file.write_bytes(content)
    change_files_to_new_url_to_filepath_format(str(first), version)
    assert dict(LocalGrazed(str(first))) == CONTENTS


@pytest.mark.parametrize("version", [2, None])
def test_a_file_of_another_version_stops_it_before_it_starts(old_cache, version):
    (old_cache / "notes.txt").write_bytes(b"n")
    before = _files(old_cache.parent)
    with pytest.raises((AssertionError, RuntimeError), match="notes.txt|do not belong"):
        change_files_to_new_url_to_filepath_format(str(old_cache), version)
    assert _files(old_cache.parent) == before


def test_when_it_stops_halfway_it_says_where_the_files_are(old_cache, monkeypatch, capsys):
    before = _files(old_cache)

    def stop(self, *_):
        raise KeyboardInterrupt

    monkeypatch.setattr(LocalGrazed, "update", stop)
    with pytest.raises(KeyboardInterrupt):
        change_files_to_new_url_to_filepath_format(str(old_cache), 2)
    assert _files(old_cache.with_name("cache_bak")) == before
    said = capsys.readouterr().out
    assert "cache_bak" in said and "to go back" in said and "Done" not in said


def test_links_are_named_unless_their_files_are_taken(old_cache, capsys):
    outside = old_cache.parent / "outside"
    (outside / "z").mkdir(parents=True)
    (outside / "z" / "grazed").write_bytes(b"z")
    _link(old_cache / "https" / "folder", outside)
    _link(old_cache / "https" / "into" / "grazed", old_cache / "https" / "example.org" / "two" / "grazed")
    change_files_to_new_url_to_filepath_format(str(old_cache), 2)
    taken = dict(LocalGrazed(str(old_cache)))
    assert taken == {**CONTENTS, "https://folder/z": b"z"}
    said = capsys.readouterr().out
    assert "1 files are in the backup only" in said
    assert ascii(os.path.join("https", "into", "grazed")) in said


def _add(root, path, content=b"x"):
    file = root / path
    file.parent.mkdir(parents=True, exist_ok=True)
    file.write_bytes(content)
    return file


def _refused_unchanged(root, version, match):
    before = _files(root.parent)
    with pytest.raises(RuntimeError, match=match) as refusal:
        change_files_to_new_url_to_filepath_format(str(root), version)
    assert _files(root.parent) == before
    return str(refusal.value)


def test_a_name_needed_as_a_file_and_as_a_folder_stops_it_before_it_starts(old_cache):
    # .../a/b_f (a file) and .../a/b/c (in the folder b_f)
    _add(old_cache, "https/example.org/a/b_f/grazed")
    _add(old_cache, "https/example.org/a/b/c/grazed")
    said = _refused_unchanged(old_cache, 2, "cannot be migrated as it is")
    assert "https://example.org/a/b_f" in said or "https://example.org/a/b/c" in said


@pytest.mark.parametrize("name", ["B", "e\u0301"])
def test_names_that_are_one_to_the_file_system_stop_it_too(tmp_path, old_cache, name):
    other = {"B": "b", "e\u0301": "\u00e9"}[name]
    _add(old_cache, f"https/example.org/a/{name}_f/grazed")
    _add(old_cache, f"https/example.org/a/{other}/c/grazed")
    (tmp_path / name).touch()
    if (tmp_path / other).exists():  # this file system does not tell them apart
        _refused_unchanged(old_cache, 2, "cannot be migrated as it is")
    else:
        change_files_to_new_url_to_filepath_format(str(old_cache), 2)
        assert len(LocalGrazed(str(old_cache))) == len(CONTENTS) + 2


def test_a_name_that_becomes_too_long_stops_it_before_it_starts(old_cache):
    if os.name == "nt":
        pytest.skip("Windows limits the whole path, not one name")
    long_name = "n" * 254  # as a folder it takes two characters more
    _add(old_cache, f"https/example.org/{long_name}/x/grazed")
    _refused_unchanged(old_cache, 2, "too long")


def _add_a_path_as_long_as_can_be(root, *, less=0, start="https/example.org"):
    if os.name == "nt":
        pytest.skip("depends on a setting of Windows")
    longest = os.pathconf(root, "PC_PATH_MAX") - 1 - less  # one is for the final zero
    path = start
    room = longest - len(os.fsencode(root)) - 1 - len(path) - len("/grazed")
    while room > 0:  # folders of 100 letters, and one of what is left (2 to 101)
        letters = 100 if room > 102 else room - 1
        path, room = f"{path}/{'n' * letters}", room - 1 - letters
    path += "/grazed"
    try:
        _add(root, path)
    except OSError:
        pytest.skip("the file system stops before its own limit")


@pytest.mark.parametrize("name", ["cache", "\u30ad\u30e3\u30c3\u30b7\u30e5" * 4])
def test_a_path_that_becomes_too_long_stops_it_before_it_starts(old_cache, name):
    root = old_cache.rename(old_cache.with_name(name))
    _add_a_path_as_long_as_can_be(root, less=5)
    _refused_unchanged(root, 2, "cannot be written .*too long")


def test_a_path_too_long_for_the_backup_stops_it_before_it_starts(tmp_path):
    """The new path fits (two letters more), the one in the backup does not (four more)."""
    if os.name == "nt":
        pytest.skip("depends on a setting of Windows")
    end = "/cache/https/example.org/two"
    longest = os.pathconf(tmp_path, "PC_PATH_MAX") - 1
    room = longest - 2 - len(os.fsencode(tmp_path)) - len(end)
    deep = str(tmp_path)
    while room > 0:
        letters = 100 if room > 102 else room - 1
        deep, room = f"{deep}/{'n' * letters}", room - 1 - letters
    file = Path(deep + end)
    try:
        file.parent.mkdir(parents=True)
        file.write_bytes(b"x")
    except OSError:
        pytest.skip("the file system stops before its own limit")
    _refused_unchanged(file.parents[2], 1, "cannot be read in .*cache_bak .*too long")


@pytest.mark.parametrize("name", ["\u30ad" * 100, "\u00e9" * 200, "n" * 251])
def test_a_cache_with_a_long_name_is_migrated(tmp_path, old_cache, name):
    try:
        root = old_cache.rename(tmp_path / name)
    except OSError:
        pytest.skip("this file system counts the bytes of a name")
    change_files_to_new_url_to_filepath_format(str(root), 2)
    assert dict(LocalGrazed(str(root))) == CONTENTS
    assert {p.name for p in tmp_path.iterdir()} == {name, f"{name}_bak"}


def test_the_longest_name_that_fits_is_migrated(tmp_path, old_cache):
    if os.name == "nt":
        pytest.skip("Windows limits the whole path, not one name")
    url = "https://example.org/" + "n" * 253 + "/x"
    _add(old_cache, url.replace("://", "/") + "/grazed")
    change_files_to_new_url_to_filepath_format(str(old_cache), 2)
    assert dict(LocalGrazed(str(old_cache))) == {**CONTENTS, url: b"x"}


def test_a_file_that_cannot_be_read_stops_it_before_it_starts(old_cache):
    file = _add(old_cache, "https/example.org/secret/grazed")
    file.chmod(0)
    try:
        if os.access(file, os.R_OK):
            pytest.skip("this user reads every file")
        with pytest.raises(RuntimeError, match="cannot be read.*secret"):
            change_files_to_new_url_to_filepath_format(str(old_cache), 2)
    finally:
        file.chmod(0o600)
    assert file.read_bytes() == b"x"
    assert not old_cache.with_name("cache_bak").exists()


def test_every_obstacle_is_named_at_once(old_cache):
    _add(old_cache, "https/example.org/a/b_f/grazed")
    _add(old_cache, "https/example.org/a/b/c/grazed")
    _add(old_cache, "https/example.org/d/e_f/grazed")
    _add(old_cache, "https/example.org/d/e/c/grazed")
    said = _refused_unchanged(old_cache, 2, "nothing was changed")
    assert said.count("https://example.org/") == 2


@pytest.mark.parametrize("error", [KeyboardInterrupt(), OSError(errno.ENOSPC, "Full")])
def test_when_the_check_stops_nothing_was_changed(old_cache, monkeypatch, error, capsys):
    before = _files(old_cache.parent)
    monkeypatch.setattr(_migration_tools, "open", _raise_on_new_files(error), raising=False)
    with pytest.raises(type(error)):
        change_files_to_new_url_to_filepath_format(str(old_cache), 2)
    assert _files(old_cache.parent) == before
    assert os.listdir(old_cache.parent) == [old_cache.name]
    assert "stopped" not in capsys.readouterr().out


def _raise_on_new_files(error):
    def open_(file, mode="r"):
        if mode == "xb":
            raise error
        return open(file, mode)

    return open_


def test_the_check_leaves_nothing_and_keeps_off_the_cache(old_cache, monkeypatch):
    tried = []

    def open_(file, mode="r"):
        if mode == "xb":
            tried.append(file)
        return open(file, mode)

    monkeypatch.setattr(_migration_tools, "open", open_, raising=False)
    change_files_to_new_url_to_filepath_format(str(old_cache), 2)
    assert len(tried) == len(CONTENTS)
    assert not any(file.startswith(str(old_cache) + os.sep) for file in tried)
    assert sorted(os.listdir(old_cache.parent)) == ["cache", "cache_bak"]


def test_links_into_the_cache_from_inside_it_add_no_keys(old_cache, capsys):
    # They lead to a folder that only the new cache has. Many of them, so that some are
    # listed after its files are written, whatever the order.
    names = [f"https/{letter}" for letter in "abcdefghijklmnopqrstuvwxyz"]
    for name in names:
        _link(old_cache / name, old_cache / "https" / "example.org_f")
    change_files_to_new_url_to_filepath_format(str(old_cache), 2)
    assert dict(LocalGrazed(str(old_cache))) == CONTENTS
    said = capsys.readouterr().out
    assert all(ascii(os.path.join(*name.split("/"))) in said for name in names)


def test_a_folder_with_files_of_both_versions_is_told_of_version_1_first(tmp_path, old_cache):
    first = tmp_path / "first"
    url = "https://example.org/grazed"
    _add(first, "https/example.org/grazed", b"g")
    _add(first, "https/example.org/two", b"2")
    said = _refused_unchanged(first, None, "old_grazer=1")
    assert said.index("old_grazer=1") < said.index("move the files that do not belong")
    change_files_to_new_url_to_filepath_format(str(first), 1)
    assert dict(LocalGrazed(str(first))) == {url: b"g", "https://example.org/two": b"2"}
