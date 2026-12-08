"""Offline tests for the pandas / validation logic (no API key needed).
Run:  python -m pytest tests -q
"""
import pandas as pd
import pytest

import utils


def sample_df():
    return utils.clean_dataframe(pd.read_csv("data/commits.csv"))


def test_required_columns_present():
    assert utils.validate_columns(pd.read_csv("data/commits.csv")) == []


def test_missing_columns_detected():
    assert utils.validate_columns(pd.DataFrame({"commit_hash": ["a"]})) == [
        "author", "date", "message", "files_changed", "release_tag"]


def test_merge_commits_dropped():
    rel, merges = utils.filter_release(sample_df(), "v1.2.0")
    assert merges == 1
    assert not rel["message"].str.lower().str.startswith("merge").any()
    assert (rel["release_tag"] == "v1.2.0").all()


def test_sanitize_removes_links_and_tickets():
    msg = "fix: password reset link broken see https://tracker.internal/TICKET-881 JIRA-142 #55"
    out = utils.sanitize_message(msg)
    assert "http" not in out and "JIRA-142" not in out and "#55" not in out
    assert "password reset" in out


def test_parse_json_with_fences():
    assert utils.parse_json('```json\n{"items": []}\n```') == {"items": []}


def test_parse_json_invalid():
    with pytest.raises(ValueError):
        utils.parse_json("sorry, I can't do that")


def test_fake_hash_rejected():
    data = {"items": [
        {"section": "New Features", "text": "Dark mode", "hashes": ["aaaaaaa"]},
        {"section": "Bug Fixes", "text": "Invented fix", "hashes": ["zzzzzzz"]},
    ]}
    items, warnings = utils.validate_note_items(data, {"aaaaaaa"}, "section", list(utils.USER_SECTIONS))
    assert len(items) == 1 and items[0]["hashes"] == ["aaaaaaa"]
    assert any("no valid commit hash" in w for w in warnings)


def test_invalid_category_becomes_chore():
    result, warnings = utils.validate_classification(
        {"commits": [{"commit_hash": "a1", "category": "Security"}]}, {"a1"})
    assert result["a1"][0] == "Chore" and warnings


def test_chores_only_release_has_no_user_notes():
    md = utils.user_notes_markdown("v1.2.1", [])
    assert "No user-facing changes" in md
