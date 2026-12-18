import importlib

import plotbridge

MODULES = [
    "plotbridge.ir",
    "plotbridge.read",
    "plotbridge.write",
    "plotbridge.client",
    "plotbridge.clients.matplotlib_target",
    "plotbridge.clients.plotly_chart",
]


def test_import():
    assert plotbridge.__version__ != "unknown"


def test_every_public_name_imports():
    for name in MODULES:
        module = importlib.import_module(name)
        for public in module.__all__:
            assert hasattr(module, public), f"{name}.{public}"
