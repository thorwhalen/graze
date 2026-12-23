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
    root = tmp_path / "cache"
    for url, content in CONTENTS.items():
        file = root / url.replace("://", "/") / "grazed"
        file.parent.mkdir(parents=True)
        file.write_bytes(content)
    return root


SPELLINGS = {
    "plain": lambda root: str(root),
    "slash": lambda root: str(root) + os.sep,
    "slashes": lambda root: str(root) + os.sep * 3,
    "dot": lambda root: os.path.join(str(root), "."),
    "relative": lambda root: "cache" + os.sep,
    "home": lambda root: os.path.join("~", "cache", ""),
}


@pytest.mark.skipif(os.name == "nt", reason="the version 2 keys are POSIX paths")
@pytest.mark.parametrize("spelling", SPELLINGS)
def test_migration_keeps_every_file(old_cache, monkeypatch, spelling):
    monkeypatch.chdir(old_cache.parent)
    monkeypatch.setenv("HOME", str(old_cache.parent))
    change_files_to_new_url_to_filepath_format(SPELLINGS[spelling](old_cache), 2)
    assert dict(LocalGrazed(str(old_cache))) == CONTENTS
    backup = old_cache.with_name("cache_bak")
    kept = sorted(p.read_bytes() for p in backup.rglob("*") if p.is_file())
    assert kept == sorted(CONTENTS.values())
