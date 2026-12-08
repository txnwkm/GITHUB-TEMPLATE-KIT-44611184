# Test Log: Release Notes Generator (AI-43)

Tester: Tanmay
Model: `openai/gpt-oss-120b` (change this if you used a different model)

Run each test in the app and fill in **Actual result** and **Pass/Fail** with what really happened.

## Round 1 (original prompts)

| # | Test input | Expected result | Actual result | Pass/Fail |
|---|-----------|-----------------|---------------|-----------|
| 1 | Upload `data/commits.csv` | Preview shows 90 rows, 4 releases | | |
| 2 | Upload an empty `.csv` file | Clear "file is empty" error | | |
| 3 | Upload CSV missing `release_tag` column | Error lists the missing column | | |
| 4 | Select `v1.2.0` | 1 merge commit dropped; counts shown | | |
| 5 | Generate for `v1.2.0` | Every commit gets one of the 5 categories; chart shows the breakdown | | |
| 6 | Check user notes for `v1.2.0` | Plain language, features and fixes only, each item has a hash in the trace table | | |
| 7 | Check technical changelog for `v1.2.0` | Hashes are shown next to each item and all of them exist in the CSV | | |
| 8 | Vague message `fix` / `wip` | Marked vague and not used in user notes | | |
| 9 | Chores-only release `v1.2.1` | User notes say "no user-facing changes"; changelog lists the chores | | |
| 10 | Commit with ticket link (`TICKET-881`, `JIRA-142`) | No link or ticket ID appears in user notes | | |
| 11 | Wrong `GROQ_API_KEY` | Clear "Groq rejected the API key" message, no crash | | |
| 12 | Download both `.md` files | Files open and match what is shown on screen | | |

Offline unit tests: `python -m pytest tests -q` → result: ______

## Prompt change (ONE change)

**File changed:** `prompts/________.txt`
**What I changed:**
**Why:**

## Round 2 (after the prompt change)

| # | Test input | Before | After | Better / Same / Worse |
|---|-----------|--------|-------|-----------------------|
| | | | | |
| | | | | |
| | | | | |

**Honest conclusion (did the change help?):**
