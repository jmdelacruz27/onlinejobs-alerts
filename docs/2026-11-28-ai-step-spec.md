# AI step: Groq checks each keyword match

Status: approved by JM, 28 Nov 2026.

## What it must do
1. The keyword filter stays as the first pass. Only jobs that pass it go to the AI, so few calls are made.
2. For each new job that passes, the bot sends its title and snippet to Groq (`https://api.groq.com/openai/v1/chat/completions`). The model, `openai/gpt-oss-20b`, is set in `config.toml` so it can be changed. The AI answers in JSON: `{"relevant": true/false, "reason": "one short sentence"}`.
   - Relevant means a real tech role: software, web, IT, data, QA, DevOps, automation or AI work, or a tech VA or EA job that uses those. Sales, cold calling, content writing, design and general VA work dressed up with tech words are not relevant.
   - Only the public job post is sent. Nothing about JM is sent.
3. Relevant jobs go to Telegram and Discord as now, with one more line: `Why: <reason>`.
4. Not relevant jobs are skipped and marked as seen, so they are never sent or checked again.
5. **Safeguard:** if Groq fails, times out, hits its limit, gives back something that isn't valid JSON, or `GROQ_API_KEY` is missing, the job is sent anyway as a keyword match. Its line reads `Why: keyword match (AI check unavailable)`. Alerts never stop because of the AI.
6. Groq is asked once per job. If Telegram or Discord fails, the retry next run does not call Groq again.
7. Test mode (`python alerts.py test`) also runs one AI check on a sample job and prints the result, so the key can be checked.

## JM does (Claude doesn't touch keys)
- Creates a Groq account and API key at console.groq.com.
- Adds it to the repo at Settings → Secrets → Actions as `GROQ_API_KEY`.

## Out of scope
The n8n version, the GitHub schedule delays (GitHub ran it 4 times in the last day, not every 18 min), and matching jobs to JM's own profile.

## Acceptance criteria (unit tests, Groq mocked)
- An irrelevant AI answer means nothing is sent and the job is marked seen.
- A relevant answer means the job is sent with `Why: <reason>`.
- A Groq error, bad JSON or missing key means the job is sent with the keyword-match line.
- A channel retry does not call Groq again.
- Jobs that fail the keyword filter never reach Groq.
- All existing tests still pass.
- After JM adds the key: one manual test run shows a real AI answer, then the next scheduled run passes.
