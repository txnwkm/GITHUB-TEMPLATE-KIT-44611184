"""Generate a synthetic commits.csv for the Release Notes Generator.

All authors are fake handles. No real personal or confidential data.
Run:  python scripts/generate_commits.py
"""
import random
from datetime import date, timedelta
from pathlib import Path

import pandas as pd

random.seed(43)

AUTHORS = ["dev_alpha", "dev_bravo", "dev_charlie", "dev_delta", "dev_echo", "dev_foxtrot"]

FEATURES = [
    "feat: add dark mode toggle to settings page",
    "feat: export reports as PDF",
    "feat(search): add filters for date range",
    "feat: support login with Google OAuth",
    "add bulk delete for saved items",
    "feat: show order history on profile page",
    "feat(notifications): email alerts for failed payments",
    "feat: add CSV import for contacts",
    "implement keyboard shortcuts for editor",
    "feat: multi-language support (Hindi, Tamil)",
]
FIXES = [
    "fix: crash when uploading empty file",
    "fix(auth): session expires too early on mobile",
    "fix: wrong total shown in cart after coupon JIRA-142",
    "fix: timezone bug in scheduled reports",
    "fix: images not loading on slow networks",
    "fix",  # vague on purpose
    "bugfix: search returns duplicate results",
    "fix: password reset link broken see https://tracker.internal/TICKET-881",
    "fix: chart labels overlap on small screens",
    "fixed typo causing 500 on /api/orders",
]
IMPROVEMENTS = [
    "perf: speed up dashboard load by caching queries",
    "refactor: simplify payment service",
    "improve error messages on signup form",
    "perf(db): add index on orders.created_at",
    "ui: better spacing on mobile nav",
    "improve: reduce bundle size by 20%",
]
DOCS = [
    "docs: update README setup steps",
    "docs: add API usage examples",
    "docs: fix broken links in contributing guide",
    "docs(changelog): add migration notes",
]
CHORES = [
    "chore: bump dependencies",
    "chore(ci): update GitHub Actions workflow",
    "chore: fix lint warnings",
    "chore: update .gitignore",
    "test: add unit tests for cart service",
    "chore: rename config variables",
    "wip",  # vague on purpose
    "chore: upgrade pandas to 2.2",
]

# release_tag -> (start date, number of commits, category weights)
RELEASES = {
    "v1.0.0": (date(2026, 6, 1), 24, [4, 3, 2, 1, 2]),
    "v1.1.0": (date(2026, 7, 10), 26, [3, 4, 2, 1, 2]),
    "v1.2.0": (date(2026, 8, 20), 26, [3, 3, 3, 1, 2]),
    "v1.2.1": (date(2026, 9, 15), 10, [0, 0, 0, 0, 1]),  # chores only (edge case)
}
POOLS = [FEATURES, FIXES, IMPROVEMENTS, DOCS, CHORES]


def make_hash(used):
    while True:
        h = "".join(random.choice("0123456789abcdef") for _ in range(7))
        if h not in used:
            used.add(h)
            return h


def main():
    rows, used = [], set()
    for tag, (start, n, weights) in RELEASES.items():
        for i in range(n):
            pool = random.choices(POOLS, weights=weights)[0]
            rows.append({
                "commit_hash": make_hash(used),
                "author": random.choice(AUTHORS),
                "date": (start + timedelta(days=i // 2)).isoformat(),
                "message": random.choice(pool),
                "files_changed": random.randint(1, 15),
                "release_tag": tag,
            })
        # one merge commit per release (should be dropped by the app)
        rows.append({
            "commit_hash": make_hash(used),
            "author": random.choice(AUTHORS),
            "date": (start + timedelta(days=n // 2)).isoformat(),
            "message": f"Merge branch 'develop' into release/{tag}",
            "files_changed": random.randint(5, 30),
            "release_tag": tag,
        })

    out = Path(__file__).resolve().parent.parent / "data" / "commits.csv"
    pd.DataFrame(rows).to_csv(out, index=False)
    print(f"Wrote {len(rows)} rows to {out}")


if __name__ == "__main__":
    main()
