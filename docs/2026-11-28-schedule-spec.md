# Real every-18-minutes schedule

Status: approved by JM, 28 Nov 2026. Repo made public by JM.

## Why
GitHub's own `schedule` is best-effort: on 27–28 Nov it ran about 4 times a day instead of 80. At 80 runs a day the repo would also go past the free Actions minutes for private repos.

## What it must do
1. **Make the repo public** (`jmdelacruz27/onlinejobs-alerts`). The history was scanned on 28 Nov: no tokens, webhooks or chat IDs in any of the 487 commits; the n8n file only has the placeholder `YOUR_CHAT_ID`. Secrets (Groq, Telegram, Discord) stay in GitHub Secrets and remain hidden. Public means anyone can see the code, the keyword list, `seen.json` (job IDs) and `sample.html` (a saved OnlineJobs.ph page used by the tests).
2. **cron-job.org starts the bot** through GitHub's "run workflow" API, exactly every 18 minutes (80 times a day). 1440 ÷ 18 = 80, so the pattern repeats every 3 hours. That needs 3 cron jobs:
   - minutes 0, 18, 36, 54 at hours 0, 3, 6, 9, 12, 15, 18, 21
   - minutes 12, 30, 48 at hours 1, 4, 7, 10, 13, 16, 19, 22
   - minutes 6, 24, 42 at hours 2, 5, 8, 11, 14, 17, 20, 23
   Each job sends `POST https://api.github.com/repos/jmdelacruz27/onlinejobs-alerts/actions/workflows/alerts.yml/dispatches` with body `{"ref":"master"}`. Headers: `Accept: application/vnd.github+json` and `Authorization: Bearer <token>`.
3. **Token (JM makes it; Claude never sees it):** a fine-grained GitHub token for this one repo only, with **Actions: Read and write** and nothing else. It is pasted only into cron-job.org. It expires, so set a reminder to renew it.
4. **Workflow fix:** every run checks out the latest `master`, not the commit that was current when it was triggered. When runs queue up, the second one then sees the first one's `seen.json`, so no alert is sent twice and the push never fails.
5. The GitHub `schedule` stays as a backup in case cron-job.org is down. Duplicate runs are harmless because of item 4 and the existing `concurrency` setting.

## Out of scope
The n8n version, and the alert content.

## Acceptance criteria
- The repo is public and the unit tests pass.
- After JM sets up the token and the 3 jobs: in one hour the workflow runs about 3–4 times, ~18 minutes apart, all successful, with no duplicate alerts.
