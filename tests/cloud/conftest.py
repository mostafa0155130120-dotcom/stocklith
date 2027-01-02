"""Require an explicit test target. Never default to the application connection."""

import os
from urllib.parse import urlsplit
import pytest


@pytest.fixture(scope="session", autouse=True)
def isolated_workspace():
    url = os.environ.get("STOCK_TEST_DATABASE_URL", "")
    if not url or urlsplit(url).hostname not in ("127.0.0.1", "localhost"):
        pytest.fail("Set STOCK_TEST_DATABASE_URL to a disposable local PostgreSQL instance")
    with pytest.MonkeyPatch.context() as patch:
        patch.setenv("DATABASE_URL", url)
        patch.setenv("STOCK_ORIGIN", "http://127.0.0.1:8000")
        patch.setenv("STOCK_SIGNUP", "open")
        for key in ("STOCK_MODEL", "STOCK_CATEGORIES_MODEL", "STOCK_QUERY_MODEL"):
            patch.delenv(key, raising=False)
        yield
