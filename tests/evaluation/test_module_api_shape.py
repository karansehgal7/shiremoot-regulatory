"""Smoke test for the shiremoot_regulatory.evaluation module API shape.

Populated at R-slice R4. Currently marked xfail so the test
suite goes green on scaffold while making test-growth baseline visible to
CI and future contributors.
"""

from __future__ import annotations

import pytest


@pytest.mark.xfail(reason="populated at R-slice R4", strict=False)
def test_module_api_shape() -> None:
    """Placeholder for the evaluation module's public API shape test.

    Will assert that the public __all__ contains the expected symbols once
    the module lands at R-slice R4.
    """
    import shiremoot_regulatory.evaluation as subject

    assert hasattr(subject, "__all__")
    assert isinstance(subject.__all__, list)
    # At R-slice R4: assert expected public symbols are exported.
    raise NotImplementedError(
        "populated at R-slice R4"
    )
