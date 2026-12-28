"""Smoke test for the shiremoot_regulatory.evaluation module API shape.

Flipped from xfail at R-slice R4.
"""

from __future__ import annotations


def test_module_api_shape() -> None:
    import shiremoot_regulatory.evaluation as subject

    assert isinstance(subject.__all__, list)
    for name in (
        "BenchmarkQAPair",
        "GroundTruthTarget",
        "load_pairs",
        "split_pairs",
        "score_pair",
        "evaluate",
        "make_r3_retriever",
        "format_markdown",
    ):
        assert name in subject.__all__
        assert hasattr(subject, name)
