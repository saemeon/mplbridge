"""chartir stays importable without the plotting stack."""

import subprocess
import sys


def test_ir_imports_no_matplotlib_numpy_or_pandas():
    # A fresh interpreter: the test session has loaded all three already.
    code = (
        "import sys; import mplbridge.ir; "
        "print(' '.join(m for m in ('matplotlib', 'numpy', 'pandas') "
        "if m in sys.modules))"
    )
    result = subprocess.run(
        [sys.executable, "-c", code], capture_output=True, text=True, check=True
    )
    assert result.stdout.strip() == ""
