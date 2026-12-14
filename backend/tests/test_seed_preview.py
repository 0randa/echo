"""The offline demo preview must describe the same entries as the bulk import."""

import sys
from collections import Counter
from unittest.mock import patch

from scripts import seed_elastic


def test_offline_preview_matches_bulk_actions(monkeypatch, capsys):
    monkeypatch.setattr(sys, "argv", ["scripts.seed_elastic", "--dry-run"])
    with (
        patch.object(seed_elastic, "_connect", side_effect=AssertionError),
        patch.object(seed_elastic, "_embed_text", side_effect=AssertionError),
    ):
        seed_elastic.main()
    preview = capsys.readouterr().out

    with patch.object(seed_elastic, "_embed_text", return_value=[0.0] * 384):
        actions, thoughts, resolutions = seed_elastic._build_actions()

    weekly = Counter(
        action["_source"]["timestamp_week"]
        for action in actions
        if "timestamp_week" in action["_source"]
    )
    assert sum(weekly.values()) == thoughts
    assert f"Thoughts:    {thoughts}\n" in preview
    assert f"Resolutions: {resolutions}\n" in preview
    for week, count in weekly.items():
        assert f"{week}: {count} thoughts" in preview
