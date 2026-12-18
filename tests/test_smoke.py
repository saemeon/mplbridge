import importlib

import chartbridge

MODULES = [
    "chartbridge.ir",
    "chartbridge.read",
    "chartbridge.write",
    "chartbridge.client",
    "chartbridge.table",
    "chartbridge.clients.matplotlib_target",
    "chartbridge.clients.plotly_chart",
    "chartbridge.clients.html_table",
    "chartbridge.clients.csv_table",
    "chartbridge.clients.pandoc_table",
]


def test_import():
    assert chartbridge.__version__ != "unknown"


def test_every_public_name_imports():
    for name in MODULES:
        module = importlib.import_module(name)
        for public in module.__all__:
            assert hasattr(module, public), f"{name}.{public}"
