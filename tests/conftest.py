"""Shared test setup: one database connection for the whole test run.

Tests that need the database ask for the `engine` fixture. When
.streamlit/secrets.toml does not exist yet, those tests are skipped with a
note saying so, and the offline tests still run.
"""

from pathlib import Path

import pytest
from sqlalchemy import Engine, event, text

from dashboard import db

SECRETS = Path(__file__).resolve().parent.parent / ".streamlit" / "secrets.toml"


# Every connection pool the app opens during the test run (Issue #64), so the
# reset below can close them. The tests' own `engine` is left alone.
_app_engines: list[Engine] = []
_kept_engines: set[int] = set()


@event.listens_for(Engine, "engine_connect")
def _track_engine(conn):
    eng = conn.engine
    if id(eng) not in _kept_engines and all(e is not eng for e in _app_engines):
        _app_engines.append(eng)


def reset_streamlit_state():
    """Clear Streamlit's secrets and caches for a fresh start.

    Streamlit reads secrets.toml once per process and keeps cached results,
    so a test that runs the app with dummy secrets (test_db_settings.py,
    test_unreachable.py) would otherwise leak them into every later app test.
    """
    import streamlit as st

    # Close the app's connections first: clearing the cache only forgets the
    # pool, leaving its connections open on the shared server (Issue #64).
    while _app_engines:
        _app_engines.pop().dispose()
    st.cache_data.clear()
    st.cache_resource.clear()
    st.secrets._reset()  # re-read secrets.toml from the current folder


@pytest.fixture(autouse=True)
def fresh_streamlit_state():
    """Each test starts with Streamlit's secrets and caches cleared."""
    reset_streamlit_state()
    yield
    reset_streamlit_state()


@pytest.fixture
def reset_streamlit():
    return reset_streamlit_state


@pytest.fixture
def app_engines():
    return _app_engines


@pytest.fixture(scope="session")
def engine():
    if not SECRETS.is_file():
        pytest.skip(
            "No .streamlit/secrets.toml yet: copy secrets.toml.example and fill it in"
        )
    eng = db.engine_from_secrets(SECRETS)
    _kept_engines.add(id(eng))
    yield eng
    eng.dispose()


def scalar(engine, sql: str, params: dict | None = None):
    """The single value an independent SQL query returns."""
    with engine.connect() as conn:
        return conn.execute(text(sql), params or {}).scalar_one()
