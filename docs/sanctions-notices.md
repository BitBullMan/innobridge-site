# Sanctions notice checks

The curated bilingual notices in assets/sanctions-notices.js are outside the
designation index. No database writes, legal status changes or delistings.
A match checks only a specific excerpt, not whether later orders supersede it.

Run node --test tests/notice-checks.cjs then node scripts/check-notices.cjs
from the repository root with curl and poppler-utils. Check data/notice-checks.json.
On main, notice-checks.yml schedules this at 23:17 UTC and supports manual runs.
Requires Actions and permission for the job token to commit that JSON to main.
Verify the published file separately: bot pushes may not trigger site builds.
Subscribe to Actions failure notifications. Any missing or changed excerpt fails
the run; independent sources still save. After 48h without a match the UI flags
review. Compare the official text and subsequent orders before updating a notice.
Do not reset the digest to bypass a mismatch. Record reviewed evidence changes in Git.

2026-12-19 local: FinCEN and OFSI matched. EUR-Lex PDF and ELI returned empty;
EU marked unavailable. Two test groups passed. No deployment or scheduled run verified.
Disable the workflow to stop writes; revert the feature commit to remove display.
Remaining: discovery of superseding notices, five-feed ingestion and delivery alerts.
