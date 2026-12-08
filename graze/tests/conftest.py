"""Keep the tests offline, and `~` paths out of the real home folder.

The default cache folder is fixed when `graze.base` is imported, so a test
using it must pass its own.
"""

import io
import sys
from pathlib import Path
from urllib import request as urllib_request

import pytest
import requests

from graze.tests.test_base import test_url_1

#: Fail on Windows, where URL-derived paths are split on the wrong separator:
#: https://github.com/thorwhalen/graze/issues/46
_FAILS_ON_WINDOWS = {
    "test_url_to_localpath",
    "test_localpath_to_url",
    "test_local_grazed",
    "test_graze_basic",
    "test_graze_class_iteration",
    "test_graze_class_keys_values_items",
    "test_graze_with_data_refresh_iteration",
    "test_graze_base_iteration_folder",
    "test_graze_base_keys_values_items",
}


def pytest_collection_modifyitems(items):
    if sys.platform == "win32":
        for item in items:
            if item.name in _FAILS_ON_WINDOWS:
                item.add_marker(
                    pytest.mark.xfail(
                        reason="https://github.com/thorwhalen/graze/issues/46"
                    )
                )


@pytest.fixture(autouse=True)
def _offline_test_url(monkeypatch, tmp_path_factory):
    """Answer the tests' URL with this checkout's own copy of the file."""
    content = Path(__file__).with_name("test_base.py").read_bytes()
    real_request = requests.sessions.Session.request
    real_urlopen = urllib_request.urlopen

    def _request(self, method, url, *args, **kwargs):
        if url.split("#")[0] != test_url_1:
            return real_request(self, method, url, *args, **kwargs)
        response = requests.Response()
        response.status_code, response.url, response._content = 200, url, content
        return response

    def _urlopen(url, *args, **kwargs):
        if getattr(url, "full_url", url).split("#")[0] != test_url_1:
            return real_urlopen(url, *args, **kwargs)
        response = io.BytesIO(content)
        response.headers, response.status = {}, 200
        return response

    home = str(tmp_path_factory.mktemp("home"))
    monkeypatch.setenv("HOME", home)
    monkeypatch.setenv("USERPROFILE", home)
    monkeypatch.setattr(requests.sessions.Session, "request", _request)
    monkeypatch.setattr(urllib_request, "urlopen", _urlopen)
