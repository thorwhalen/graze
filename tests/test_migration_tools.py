"""The migration of an old cache folder: every file is kept, however the folder is spelled."""

import os

import pytest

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
