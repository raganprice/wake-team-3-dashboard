"""Issue #64: tests close the app's database connections between tests.

Clearing Streamlit's caches drops the app's connection pool without closing
it, so its connections stay open on the shared class server and later tests
wait for a free slot. The reset between tests must close them first.
"""

from pathlib import Path

from streamlit.testing.v1 import AppTest

APP = Path(__file__).resolve().parent.parent / "streamlit_app.py"


def test_reset_closes_the_apps_database_connections(engine, reset_streamlit, app_engines):
    at = AppTest.from_file(str(APP), default_timeout=120).run()
    assert not at.exception

    pools = [e.pool for e in app_engines]
    assert sum(p.checkedin() for p in pools) > 0, "the app should have opened a connection"

    reset_streamlit()

    still_open = sum(p.checkedin() + p.checkedout() for p in pools)
    assert still_open == 0, f"{still_open} app connection(s) left open after the reset"
