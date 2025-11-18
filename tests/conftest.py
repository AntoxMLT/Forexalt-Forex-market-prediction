import importlib
import sys
import types
from pathlib import Path

import pytest

PROJECT_ROOT = Path(__file__).resolve().parents[1]
SRC_DIR = PROJECT_ROOT / "src"

if str(SRC_DIR) not in sys.path:
    sys.path.insert(0, str(SRC_DIR))


@pytest.fixture
def fake_streamlit(monkeypatch):
    """Provide a Streamlit fake module and reload routing afterward."""

    fake_st = types.SimpleNamespace(
        query_params=types.SimpleNamespace(
            get=lambda *a, **k: None,
            update=lambda *a, **k: None,
        ),
        experimental_get_query_params=lambda: {},
        experimental_set_query_params=lambda **kw: None,
        session_state={},
        dialog=lambda *a, **k: None,
        warning=lambda *a, **k: None,
        button=lambda *a, **k: False,
        markdown=lambda *a, **k: None,
    )

    monkeypatch.setitem(sys.modules, "streamlit", fake_st)
    import forexalt.interface.routing as routing

    importlib.reload(routing)

    return fake_st
