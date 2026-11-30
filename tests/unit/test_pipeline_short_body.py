"""min_body_chars weighting: CJK characters count 3x."""

from src.ingestion.pipeline import _body_weight


def test_body_weight_counts_cjk_triple():
    assert _body_weight("  abc  ") == 3
    assert _body_weight("中国新闻") == 12
    assert _body_weight("") == 0
