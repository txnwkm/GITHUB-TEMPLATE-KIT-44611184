"""Release Notes Generator from Commits (AI-43)
Streamlit + Groq API + pandas.
Run locally:  streamlit run app.py
"""
import os

import pandas as pd
import streamlit as st
from dotenv import load_dotenv

import utils

load_dotenv()

DEFAULT_MODEL = "openai/gpt-oss-120b"
BATCH_SIZE = 40  # commits per classification call

st.set_page_config(page_title="Release Notes Generator", page_icon="📝", layout="wide")
st.title("📝 Release Notes Generator from Commits")
st.caption("Upload a commit export, pick a release, and get user notes plus a technical changelog. "
           "Every note is traced back to real commit hashes.")


# ---------- config ----------

def get_secret(name: str, default: str | None = None) -> str | None:
    try:
        if name in st.secrets:
            return st.secrets[name]
    except Exception:
        pass  # no secrets.toml locally, fall back to .env
    return os.getenv(name, default)


API_KEY = get_secret("GROQ_API_KEY")
MODEL = get_secret("GROQ_MODEL", DEFAULT_MODEL)

with st.sidebar:
    st.header("Settings")
    st.write(f"**Model:** `{MODEL}`")
    if API_KEY:
        st.success("GROQ_API_KEY loaded")
    else:
        st.error("GROQ_API_KEY not found. Add it to .env (local) or app Secrets (cloud).")
    st.markdown("---")
    st.markdown("Sample file: `data/commits.csv`")


# ---------- LLM call ----------

def call_llm(prompt: str) -> dict:
    """Call Groq and return parsed JSON. Raises RuntimeError / ValueError with a clear message."""
    if not API_KEY:
        raise RuntimeError("GROQ_API_KEY is missing, so the AI step cannot run.")
    from groq import Groq, APIError, APIConnectionError, RateLimitError, AuthenticationError

    client = Groq(api_key=API_KEY)
    messages = [
        {"role": "system", "content": "You are a precise assistant that only replies with valid JSON."},
        {"role": "user", "content": prompt},
    ]
    try:
        try:
            resp = client.chat.completions.create(
                model=MODEL, messages=messages, temperature=0.2,
                response_format={"type": "json_object"},
            )
        except APIError as e:
            # some models don't support JSON mode, so retry without it
            if getattr(e, "status_code", None) == 400:
                resp = client.chat.completions.create(model=MODEL, messages=messages, temperature=0.2)
            else:
                raise
    except AuthenticationError:
        raise RuntimeError("Groq rejected the API key. Check GROQ_API_KEY.")
    except RateLimitError:
        raise RuntimeError("Groq rate limit reached. Wait a minute and try again.")
    except APIConnectionError:
        raise RuntimeError("Could not reach the Groq API. Check your internet connection.")
    except APIError as e:
        raise RuntimeError(f"Groq API error: {getattr(e, 'message', str(e))}")

    return utils.parse_json(resp.choices[0].message.content or "")


# ---------- pipeline steps ----------

def classify(rel_df: pd.DataFrame) -> tuple[pd.DataFrame, list[str]]:
    template = utils.load_prompt("classify_commits")
    valid = set(rel_df["commit_hash"])
    mapping, warnings = {}, []
    for start in range(0, len(rel_df), BATCH_SIZE):
        batch = rel_df.iloc[start:start + BATCH_SIZE]
        prompt = utils.fill_prompt(template, commits=utils.commits_for_classification(batch))
        result, w = utils.validate_classification(call_llm(prompt), valid)
        mapping.update(result)
        warnings += w

    out = rel_df.copy()
    out["category"] = out["commit_hash"].map(lambda h: mapping.get(h, (None, False))[0])
    out["vague"] = out["commit_hash"].map(lambda h: mapping.get(h, (None, False))[1])
    missing = out["category"].isna().sum()
    if missing:
        warnings.append(f"{missing} commit(s) were not classified by the AI and were marked as Chore.")
        out["category"] = out["category"].fillna("Chore")
    return out, warnings


def make_user_notes(cdf: pd.DataFrame, tag: str) -> tuple[list[dict], list[str]]:
    # vague commits (e.g. "fix") are kept out of user notes so the AI can't guess what they did
    subset = cdf[cdf["category"].isin(["Feature", "Fix"]) & ~cdf["vague"]]
    if subset.empty:
        return [], ["No clear features or fixes in this release, so no AI call was made for user notes."]
    prompt = utils.fill_prompt(utils.load_prompt("user_notes"), release_tag=tag,
                               commits=utils.commits_for_notes(subset))
    return utils.validate_note_items(call_llm(prompt), set(subset["commit_hash"]),
                                     "section", list(utils.USER_SECTIONS))


def make_changelog(cdf: pd.DataFrame, tag: str) -> tuple[list[dict], list[str]]:
    prompt = utils.fill_prompt(utils.load_prompt("technical_changelog"), release_tag=tag,
                               commits=utils.commits_for_notes(cdf))
    items, warnings = utils.validate_note_items(call_llm(prompt), set(cdf["commit_hash"]),
                                                "category", utils.CATEGORIES)
    covered = {h for i in items for h in i["hashes"]}
    uncovered = sorted(set(cdf["commit_hash"]) - covered)
    if uncovered:
        warnings.append(f"{len(uncovered)} commit(s) not mentioned in the changelog: {', '.join(uncovered)}")
    return items, warnings


# ---------- 1. upload ----------

st.subheader("1. Upload commits CSV")
uploaded = st.file_uploader("commits.csv", type=["csv"])
if uploaded is None:
    st.info("Upload a CSV with columns: " + ", ".join(utils.REQUIRED_COLUMNS))
    st.stop()

try:
    raw = pd.read_csv(uploaded)
except pd.errors.EmptyDataError:
    st.error("The file is empty. Please upload a CSV with commit rows.")
    st.stop()
except Exception as e:
    st.error(f"Could not read this file as CSV: {e}")
    st.stop()

missing = utils.validate_columns(raw)
if missing:
    st.error(f"Missing required column(s): {', '.join(missing)}")
    st.stop()

df = utils.clean_dataframe(raw)
if df.empty:
    st.error("The CSV has the right columns but no usable rows.")
    st.stop()

st.dataframe(df, use_container_width=True, height=250)
c1, c2, c3 = st.columns(3)
c1.metric("Total commits", len(df))
c2.metric("Releases", df["release_tag"].nunique())
c3.metric("Authors", df["author"].nunique())

# ---------- 2. filter ----------

st.subheader("2. Choose a release")
tags = sorted(df["release_tag"].unique())
tag = st.selectbox("Release tag", tags, index=len(tags) - 1)
rel_df, merges = utils.filter_release(df, tag)

c1, c2, c3 = st.columns(3)
c1.metric("Commits in release", len(rel_df))
c2.metric("Merge commits dropped", merges)
c3.metric("Files changed (total)", int(rel_df["files_changed"].sum()))

if rel_df.empty:
    st.warning("No non-merge commits in this release.")
    st.stop()

# clear old results when the release changes
if st.session_state.get("tag") != tag:
    st.session_state.pop("result", None)
    st.session_state["tag"] = tag

# ---------- 3. generate ----------

st.subheader("3. Generate release notes")
if st.button("Generate with AI", type="primary", disabled=not API_KEY):
    try:
        with st.spinner("Classifying commits..."):
            cdf, w1 = classify(rel_df)
        with st.spinner("Writing user notes..."):
            user_items, w2 = make_user_notes(cdf, tag)
        with st.spinner("Writing technical changelog..."):
            log_items, w3 = make_changelog(cdf, tag)
        st.session_state["result"] = {"cdf": cdf, "user": user_items, "log": log_items,
                                      "warnings": w1 + w2 + w3}
    except (RuntimeError, ValueError) as e:
        st.error(str(e))

res = st.session_state.get("result")
if not res:
    st.stop()

# ---------- 4. output ----------

cdf = res["cdf"]
if res["warnings"]:
    with st.expander(f"⚠️ Validation notes ({len(res['warnings'])})"):
        for w in res["warnings"]:
            st.write("- " + w)

st.subheader("Category breakdown")
counts = (cdf["category"].value_counts()
          .reindex(utils.CATEGORIES, fill_value=0)
          .rename("commits"))
left, right = st.columns([2, 1])
left.bar_chart(counts)
right.dataframe(counts.reset_index().rename(columns={"index": "category"}),
                hide_index=True, use_container_width=True)
right.metric("Vague commit messages", int(cdf["vague"].sum()))

user_md = utils.user_notes_markdown(tag, res["user"])
log_md = utils.changelog_markdown(tag, res["log"])

tab1, tab2, tab3 = st.tabs(["👥 User notes", "🛠️ Technical changelog", "🔎 Classified commits"])
with tab1:
    st.markdown(user_md)
    if res["user"]:
        st.caption("Traceability: every note maps to real commit hashes from this release.")
        st.dataframe(utils.user_notes_trace_table(res["user"]), hide_index=True, use_container_width=True)
    st.download_button("Download user notes (.md)", user_md, file_name=f"release-notes-{tag}.md",
                       mime="text/markdown")
with tab2:
    if res["log"]:
        st.markdown(log_md)
    else:
        st.info("The AI returned no valid changelog items.")
    st.download_button("Download changelog (.md)", log_md, file_name=f"changelog-{tag}.md",
                       mime="text/markdown")
with tab3:
    st.dataframe(cdf[["commit_hash", "date", "message", "category", "vague", "files_changed"]],
                 hide_index=True, use_container_width=True)
