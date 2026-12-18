import importlib

import mplbridge

MODULES = [
    "mplbridge.ir",
    "mplbridge.read",
    "mplbridge.write",
    "mplbridge.client",
    "mplbridge.table",
    "mplbridge.clients.matplotlib_target",
    "mplbridge.clients.plotly_chart",
    "mplbridge.clients.html_table",
    "mplbridge.clients.csv_table",
    "mplbridge.clients.pandoc_table",
]


def test_import():
    assert mplbridge.__version__ != "unknown"


def test_every_public_name_imports():
    for name in MODULES:
        module = importlib.import_module(name)
        for public in module.__all__:
            assert hasattr(module, public), f"{name}.{public}"
