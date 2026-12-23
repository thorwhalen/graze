"""The migration of an old cache folder: every file is kept, however the folder is spelled."""

import os

import pytest

from graze.base import LocalGrazed
from graze._migration_tools import change_files_to_new_url_to_filepath_format

pytestmark = pytest.mark.skipif(
    os.name == "nt", reason="the version 2 keys are POSIX paths"
)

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
    root = tmp_path / "cache"
    for url, content in CONTENTS.items():
        file = root / url.replace("://", "/") / "grazed"
        file.parent.mkdir(parents=True)
        file.write_bytes(content)
    return root


def _link(link, target):
    link.parent.mkdir(exist_ok=True)
    link.symlink_to(target, target_is_directory=True)
    return str(link)


SPELLINGS = {
    "plain": lambda root: str(root),
    "slash": lambda root: str(root) + os.sep,
    "slashes": lambda root: str(root) + os.sep * 3,
    "dot": lambda root: os.path.join(str(root), "."),
    "relative": lambda root: "cache" + os.sep,
    "through a link": lambda root: _link(root.parent / "link", root),
    "beside a link": lambda root: os.path.join(
        _link(root.parent / "elsewhere" / "link", root), "..", "cache"
    ),
    "home": lambda root: os.path.join("~", "cache", ""),
}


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
    assert ".meta" in said and str(hidden.relative_to(old_cache)) in said


@pytest.mark.parametrize("in_the_way", ["folder", "link", "dangling link"])
def test_an_earlier_backup_is_not_touched(old_cache, in_the_way):
    backup = old_cache.with_name("cache_bak")
    if in_the_way == "folder":
        backup.mkdir()
        (backup / "earlier").write_bytes(b"e")
    else:
        backup.symlink_to(old_cache if in_the_way == "link" else old_cache / "nowhere")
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
