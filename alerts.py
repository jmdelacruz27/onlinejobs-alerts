"""OnlineJobs.ph job alerts -> Telegram / Discord. Stdlib only."""
import html
import json
import os
import re
import sys
import tomllib
import urllib.parse
import urllib.request
from pathlib import Path

BASE = "https://www.onlinejobs.ph"
LIST_URL = BASE + "/jobseekers/jobsearch"
STATE = Path("seen.json")
KEEP = 2000  # ponytail: seen ids kept; page shows ~30 newest so this is plenty

BLOCK = re.compile(r'<a href="(/jobseekers/job/[^"]*?-(\d+))".*?<!-- End -->', re.S)
TAG = re.compile(r"<[^>]+>")


def _clean(s):
    return " ".join(html.unescape(TAG.sub(" ", s)).split())


def parse(page):
    jobs = []
    for m in BLOCK.finditer(page):
        b = m.group(0)
        title = re.search(r"<h4[^>]*>(.*?)(?:<span|</h4>)", b, re.S)
        rate = re.search(r'<dd class="col">(.*?)</dd>', b, re.S)
        posted = re.search(r"Posted on ([\d-]+ \d\d:\d\d)", b)
        jobs.append({
            "id": m.group(2),
            "title": _clean(title.group(1)) if title else "",
            "rate": (_clean(rate.group(1)) if rate else "") or "not stated",
            "posted": posted.group(1) if posted else "",
            "url": BASE + m.group(1),
            "text": _clean(b),  # title + desc snippet + category tags
        })
    if not jobs:
        raise RuntimeError("no jobs parsed: site layout changed or blocked")
    return jobs


def _has(words, text):
    return any(re.search(rf"\b{re.escape(w)}\b", text, re.I) for w in words)


def matches(job, cfg):
    t = job["text"]
    wanted = _has(cfg["include"], t) or any(all(_has([w], t) for w in g) for g in cfg.get("all_of", []))
    return wanted and not _has(cfg["exclude"], t)


def process(jobs, state, cfg, senders):
    """state: {job_id: [channels still pending]}. [] = done. None = first run (baseline)."""
    if state is None:
        return {j["id"]: [] for j in jobs}
    state = dict(state)
    for j in jobs:
        pending = state.get(j["id"])
        if pending is None:
            pending = list(cfg["notify"]) if matches(j, cfg) else []
        left = []
        for ch in pending:
            try:
                senders[ch](j)
            except Exception as e:  # keep going; failed channel retried next run
                print(f"{ch} failed for {j['id']}: {e}", file=sys.stderr)
                left.append(ch)
        state[j["id"]] = left
    return dict(list(state.items())[-KEEP:])


def _post(url, data):
    req = urllib.request.Request(url, data=data, headers={"Content-Type": "application/json", "User-Agent": "onlinejobs-alerts/1.0"})
    urllib.request.urlopen(req, timeout=20).read()


def _msg(j):
    return f"{j['title']}\nRate: {j['rate']}\nPosted: {j['posted']} PHT\n{j['url']}"


def telegram(j):
    t, c = os.environ["TELEGRAM_BOT_TOKEN"], os.environ["TELEGRAM_CHAT_ID"]
    _post(f"https://api.telegram.org/bot{t}/sendMessage",
          json.dumps({"chat_id": c, "text": _msg(j)}).encode())


def discord(j):
    _post(os.environ["DISCORD_WEBHOOK_URL"], json.dumps({
        "content": "@everyone\n" + _msg(j),
        "allowed_mentions": {"parse": ["everyone"], "users": [], "roles": []},
    }).encode())


def send_test(cfg, senders, only=None):
    j = {"title": "TEST: job alerts working", "rate": "n/a", "posted": "now", "url": BASE}
    for ch in [only] if only else cfg["notify"]:
        senders[ch](j)


def main():
    cfg = tomllib.loads(Path("config.toml").read_text(encoding="utf8"))
    req = urllib.request.Request(LIST_URL, headers={"User-Agent": "Mozilla/5.0"})
    jobs = parse(urllib.request.urlopen(req, timeout=30).read().decode("utf8"))
    state = json.loads(STATE.read_text()) if STATE.exists() else None
    senders = {"telegram": telegram, "discord": discord}
    if sys.argv[1:2] == ["test"]:
        return send_test(cfg, senders, (sys.argv[2:] or [None])[0])
    new = process(jobs, state, cfg, senders)
    STATE.write_text(json.dumps(new))


if __name__ == "__main__":
    main()
