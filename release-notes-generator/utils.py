"""Pure helper functions (no Streamlit, no API calls) so they are easy to test.

All counting, filtering and validation happens here with pandas / Python,
never with the LLM.
"""
import json
import re
from pathlib import Path

import pandas as pd

REQUIRED_COLUMNS = ["commit_hash", "author", "date", "message", "files_changed", "release_tag"]
CATEGORIES = ["Feature", "Fix", "Improvement", "Docs", "Chore"]
USER_SECTIONS = {"New Features": "Feature", "Bug Fixes": "Fix"}

PROMPTS_DIR = Path(__file__).resolve().parent / "prompts"

URL_RE = re.compile(r"https?://\S+|www\.\S+", re.IGNORECASE)
TICKET_RE = re.compile(r"\b[A-Z][A-Z0-9]+-\d+\b|(?<!\w)#\d+\b")
SECRET_RE = re.compile(r"(api[_-]?key|token|secret|password)\s*[:=]\s*\S+", re.IGNORECASE)


# ---------- loading & validation ----------

def validate_columns(df: pd.DataFrame) -> list[str]:
    """Return the list of missing required columns (empty list = OK)."""
    cols = [c.strip().lower() for c in df.columns]
    return [c for c in REQUIRED_COLUMNS if c not in cols]


def clean_dataframe(df: pd.DataFrame) -> pd.DataFrame:
    df = df.copy()
    df.columns = [c.strip().lower() for c in df.columns]
    df = df[REQUIRED_COLUMNS]
    df = df.dropna(subset=["commit_hash", "message", "release_tag"])
    for c in ["commit_hash", "author", "message", "release_tag"]:
        df[c] = df[c].astype(str).str.strip()
    df["files_changed"] = pd.to_numeric(df["files_changed"], errors="coerce").fillna(0).astype(int)
    df = df.drop_duplicates(subset="commit_hash")
    return df


def filter_release(df: pd.DataFrame, release_tag: str) -> tuple[pd.DataFrame, int]:
    """Keep one release and drop merge commits. Returns (filtered_df, merges_dropped)."""
    rel = df[df["release_tag"] == release_tag]
    is_merge = rel["message"].str.match(r"(?i)^\s*merge\b")
    return rel[~is_merge].reset_index(drop=True), int(is_merge.sum())


# ---------- privacy ----------

def sanitize_message(msg: str) -> str:
    """Remove links, ticket IDs and secret-looking strings before the LLM sees them."""
    msg = URL_RE.sub("", msg)
    msg = SECRET_RE.sub("", msg)
    msg = TICKET_RE.sub("", msg)
    msg = re.sub(r"\(\s*\)|\bsee\s*$", "", msg, flags=re.IGNORECASE)
    return re.sub(r"\s{2,}", " ", msg).strip(" -:,")


def contains_internal_refs(text: str) -> bool:
    return bool(URL_RE.search(text) or TICKET_RE.search(text) or SECRET_RE.search(text))


# ---------- prompts ----------

def load_prompt(name: str) -> str:
    return (PROMPTS_DIR / f"{name}.txt").read_text(encoding="utf-8")


def fill_prompt(template: str, **values) -> str:
    # str.replace instead of .format() because templates contain JSON braces
    for k, v in values.items():
        template = template.replace("{" + k + "}", str(v))
    return template


def commits_for_classification(df: pd.DataFrame) -> str:
    # only hash + sanitized message are sent (no author, no date)
    return "\n".join(f"{h} | {sanitize_message(m)}" for h, m in zip(df["commit_hash"], df["message"]))


def commits_for_notes(df: pd.DataFrame) -> str:
    return "\n".join(
        f"{h} | {c}{' (vague)' if v else ''} | {sanitize_message(m)}"
        for h, c, v, m in zip(df["commit_hash"], df["category"], df["vague"], df["message"])
    )


# ---------- parsing & validating AI output ----------

def parse_json(text: str) -> dict:
    """Parse JSON from model output; tolerates ```json fences and extra text."""
    if not text or not text.strip():
        raise ValueError("The AI returned an empty response.")
    text = re.sub(r"^```(?:json)?\s*|\s*```$", "", text.strip())
    try:
        return json.loads(text)
    except json.JSONDecodeError:
        start, end = text.find("{"), text.rfind("}")
        if start == -1 or end <= start:
            raise ValueError("The AI response was not valid JSON.")
        try:
            return json.loads(text[start:end + 1])
        except json.JSONDecodeError as e:
            raise ValueError(f"The AI response was not valid JSON ({e.msg}).")


def validate_classification(data: dict, valid_hashes: set[str]) -> tuple[dict, list[str]]:
    """Return ({hash: (category, vague)}, warnings). Unknown hashes/categories are rejected."""
    result, warnings = {}, []
    items = data.get("commits") if isinstance(data, dict) else None
    if not isinstance(items, list):
        raise ValueError("Classification JSON is missing the 'commits' list.")
    for it in items:
        if not isinstance(it, dict):
            continue
        h = str(it.get("commit_hash", "")).strip()
        cat = str(it.get("category", "")).strip().capitalize()
        if h not in valid_hashes:
            warnings.append(f"Ignored unknown hash from AI: {h or '(empty)'}")
            continue
        if cat not in CATEGORIES:
            warnings.append(f"{h}: invalid category '{cat}', set to Chore")
            cat = "Chore"
        result[h] = (cat, bool(it.get("vague", False)))
    return result, warnings


def validate_note_items(data: dict, valid_hashes: set[str], label_key: str,
                        allowed_labels: list[str]) -> tuple[list[dict], list[str]]:
    """Keep only items whose hashes exist in the selected release (the critical AI rule)."""
    kept, warnings = [], []
    items = data.get("items") if isinstance(data, dict) else None
    if not isinstance(items, list):
        raise ValueError("Notes JSON is missing the 'items' list.")
    for it in items:
        if not isinstance(it, dict):
            continue
        text = str(it.get("text", "")).strip()
        label = str(it.get(label_key, "")).strip()
        hashes = it.get("hashes") or []
        if isinstance(hashes, str):
            hashes = [hashes]
        good = [str(h).strip() for h in hashes if str(h).strip() in valid_hashes]
        bad = [str(h) for h in hashes if str(h).strip() not in valid_hashes]
        if not text:
            continue
        if bad:
            warnings.append(f"Removed hash(es) not in this release: {', '.join(bad)}")
        if not good:
            warnings.append(f"Dropped item with no valid commit hash: \"{text[:60]}\"")
            continue
        if label not in allowed_labels:
            warnings.append(f"Dropped item with invalid {label_key} '{label}': \"{text[:60]}\"")
            continue
        if contains_internal_refs(text):
            text = sanitize_message(text)
            warnings.append(f"Removed a link/ticket ID from: \"{text[:60]}\"")
        kept.append({label_key: label, "text": text, "hashes": good})
    return kept, warnings


# ---------- markdown output ----------

def user_notes_markdown(release_tag: str, items: list[dict]) -> str:
    lines = [f"# What's new in {release_tag}", ""]
    if not items:
        lines.append("This release contains maintenance work only. No user-facing changes.")
        return "\n".join(lines) + "\n"
    for section in USER_SECTIONS:
        sec = [i for i in items if i["section"] == section]
        if sec:
            lines += [f"## {section}", ""]
            lines += [f"- {i['text']}" for i in sec]
            lines.append("")
    return "\n".join(lines)


def user_notes_trace_table(items: list[dict]) -> pd.DataFrame:
    return pd.DataFrame([{"section": i["section"], "note": i["text"],
                          "commit_hashes": ", ".join(i["hashes"])} for i in items])


def changelog_markdown(release_tag: str, items: list[dict]) -> str:
    lines = [f"# Changelog {release_tag}", ""]
    for cat in CATEGORIES:
        sec = [i for i in items if i["category"] == cat]
        if sec:
            lines += [f"## {cat}", ""]
            lines += [f"- {i['text']} ({', '.join('`' + h + '`' for h in i['hashes'])})" for i in sec]
            lines.append("")
    return "\n".join(lines)
