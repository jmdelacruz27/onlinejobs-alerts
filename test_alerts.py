import unittest
import json
from unittest.mock import patch
from pathlib import Path

import alerts

CFG = {"include": ["virtual assistant", "admin", "QA", "operations"],
       "exclude": ["cold caller", "appointment setter"],
       "notify": ["telegram", "discord"]}


def job(i, title, desc=""):
    return {"id": i, "title": title, "rate": "$4/hour", "url": f"u{i}",
            "posted": "2026-10-22 14:09", "text": f"{title} {desc}"}


class Parse(unittest.TestCase):
    def test_parse_real_sample(self):
        jobs = alerts.parse(Path("sample.html").read_text(encoding="utf8"))
        self.assertEqual(len(jobs), 4)
        j = jobs[0]
        self.assertEqual(j["id"], "1754319")
        self.assertEqual(j["title"], "Virtual Assistant")
        self.assertEqual(j["rate"], "$4.10/hour")
        self.assertEqual(j["posted"], "2026-10-22 14:09")
        self.assertEqual(j["url"], "https://www.onlinejobs.ph/jobseekers/job/virtual-assistant-1754319")

    def test_parse_empty_page_raises(self):
        with self.assertRaises(RuntimeError):
            alerts.parse("<html></html>")


class Filter(unittest.TestCase):
    def test_include_match_case_insensitive(self):
        self.assertTrue(alerts.matches(job("1", "VIRTUAL ASSISTANT needed"), CFG))

    def test_no_include_no_match(self):
        self.assertFalse(alerts.matches(job("1", "Video Editor"), CFG))

    def test_exclude_beats_include(self):
        self.assertFalse(alerts.matches(job("1", "Admin / Cold Caller"), CFG))

    def test_whole_word_only(self):
        self.assertFalse(alerts.matches(job("1", "Aquarium QAnon"), CFG))
        self.assertFalse(alerts.matches(job("1", "Badminton coach"), CFG))
        self.assertTrue(alerts.matches(job("1", "QA Tester"), CFG))


class AllOf(unittest.TestCase):
    CFG2 = {"include": ["python"], "all_of": [["tech VA", "AI"]], "exclude": ["cold caller"]}

    def test_all_words_present_matches(self):
        self.assertTrue(alerts.matches(job("1", "Tech VA", "uses AI tools"), self.CFG2))

    def test_only_one_word_does_not_match(self):
        self.assertFalse(alerts.matches(job("1", "Tech VA", "spreadsheets"), self.CFG2))
        self.assertFalse(alerts.matches(job("1", "Video editor", "AI tools"), self.CFG2))

    def test_include_still_works_and_exclude_still_wins(self):
        self.assertTrue(alerts.matches(job("1", "Python dev"), self.CFG2))
        self.assertFalse(alerts.matches(job("1", "Tech VA", "AI cold caller"), self.CFG2))


class Process(unittest.TestCase):
    def setUp(self):
        self.sent = []
        self.senders = {c: (lambda j, c=c: self.sent.append((c, j["id"]))) for c in CFG["notify"]}

    def test_first_run_is_baseline_no_alerts(self):
        state = alerts.process([job("1", "Virtual Assistant")], None, CFG, self.senders)
        self.assertEqual(self.sent, [])
        self.assertEqual(state, {"1": []})

    def test_new_match_alerts_every_channel_once(self):
        state = alerts.process([job("2", "Virtual Assistant")], {"1": []}, CFG, self.senders)
        self.assertEqual(sorted(self.sent), [("discord", "2"), ("telegram", "2")])
        self.assertEqual(state["2"], [])

    def test_no_duplicates_on_rerun(self):
        state = alerts.process([job("2", "Virtual Assistant")], {"1": []}, CFG, self.senders)
        self.sent.clear()
        alerts.process([job("2", "Virtual Assistant")], state, CFG, self.senders)
        self.assertEqual(self.sent, [])

    def test_non_match_marked_seen_no_alert(self):
        state = alerts.process([job("3", "Video Editor")], {"1": []}, CFG, self.senders)
        self.assertEqual(self.sent, [])
        self.assertEqual(state["3"], [])

    def test_one_channel_fails_other_still_sent_and_failed_retried(self):
        def boom(j): raise OSError("discord down")
        senders = {"telegram": self.senders["telegram"], "discord": boom}
        state = alerts.process([job("2", "Virtual Assistant")], {"1": []}, CFG, senders)
        self.assertEqual(self.sent, [("telegram", "2")])
        self.assertEqual(state["2"], ["discord"])
        self.sent.clear()
        state = alerts.process([job("2", "Virtual Assistant")], state, CFG, self.senders)
        self.assertEqual(self.sent, [("discord", "2")])
        self.assertEqual(state["2"], [])


class SendTest(unittest.TestCase):
    def test_send_test_hits_every_channel(self):
        got = []
        senders = {c: (lambda j, c=c: got.append((c, j["title"]))) for c in CFG["notify"]}
        alerts.send_test(CFG, senders)
        self.assertEqual(sorted(c for c, _ in got), ["discord", "telegram"])

    def test_send_test_single_channel(self):
        got = []
        senders = {c: (lambda j, c=c: got.append(c)) for c in CFG["notify"]}
        alerts.send_test(CFG, senders, only="discord")
        self.assertEqual(got, ["discord"])


class DiscordMention(unittest.TestCase):
    def test_everyone_ping_without_other_mentions(self):
        j = job("1", "Developer @here <@123>")
        with patch.dict(alerts.os.environ, {"DISCORD_WEBHOOK_URL": "https://example.com/webhook"}), patch.object(alerts, "_post") as post:
            alerts.discord(j)
        payload = json.loads(post.call_args.args[1])
        self.assertEqual(payload["content"], "@everyone\n" + alerts._msg(j))
        self.assertEqual(payload["allowed_mentions"], {"parse": ["everyone"], "users": [], "roles": []})


class RealConfig(unittest.TestCase):
    def test_it_titles_match(self):
        import tomllib
        cfg = tomllib.loads(Path("config.toml").read_text(encoding="utf8"))
        for title in ("IT Developer and IT Website Specialist", "IT Specialist", "Mobile Developer"):
            self.assertTrue(alerts.matches(job("1", title), cfg), title)
        self.assertFalse(alerts.matches(job("1", "Cold Caller Developer"), cfg))


def groq_reply(content):
    return json.dumps({"choices": [{"message": {"content": content}}]}).encode()


class AiCheck(unittest.TestCase):
    J = job("7", "Sales Closer (uses CRM software)", "cold outreach")

    def test_asks_groq_with_only_the_job_post_and_reads_the_answer(self):
        with patch.dict(alerts.os.environ, {"GROQ_API_KEY": "k"}),              patch.object(alerts, "_post", return_value=groq_reply('{"relevant": false, "reason": "A sales role."}')) as post:
            self.assertEqual(alerts.ai_check(self.J, {"ai_model": "m1"}), (False, "A sales role."))
        url, data = post.call_args.args[:2]
        self.assertEqual(url, "https://api.groq.com/openai/v1/chat/completions")
        body = json.loads(data)
        self.assertEqual(body["model"], "m1")
        self.assertIn("Sales Closer", json.dumps(body["messages"]))
        self.assertEqual(post.call_args.kwargs["headers"]["Authorization"], "Bearer k")

    def test_falls_back_to_keyword_match_when_groq_fails_or_answers_badly(self):
        fallback = (True, alerts.FALLBACK)
        with patch.dict(alerts.os.environ, {"GROQ_API_KEY": "k"}):
            with patch.object(alerts, "_post", side_effect=OSError("429")):
                self.assertEqual(alerts.ai_check(self.J, {}), fallback)
            for bad in ("not json", '{"relevant": "yes", "reason": "x"}', '{"reason": "x"}'):
                with patch.object(alerts, "_post", return_value=groq_reply(bad)):
                    self.assertEqual(alerts.ai_check(self.J, {}), fallback, bad)

    def test_missing_key_falls_back_without_calling_groq(self):
        with patch.dict(alerts.os.environ, {}, clear=True), patch.object(alerts, "_post") as post:
            self.assertEqual(alerts.ai_check(self.J, {}), (True, alerts.FALLBACK))
        post.assert_not_called()


class ProcessWithAi(unittest.TestCase):
    def setUp(self):
        self.sent, self.asked = [], []
        self.senders = {c: (lambda j, c=c: self.sent.append((c, j["id"], j.get("why")))) for c in CFG["notify"]}

    def check(self, verdict):
        def f(j, cfg):
            self.asked.append(j["id"])
            return verdict
        return f

    def test_relevant_job_is_sent_with_the_reason(self):
        state = alerts.process([job("2", "QA Tester")], {"1": []}, CFG, self.senders, self.check((True, "Manual QA for a web app.")))
        self.assertEqual(sorted(self.sent), [("discord", "2", "Manual QA for a web app."), ("telegram", "2", "Manual QA for a web app.")])
        self.assertEqual(state["2"], [])

    def test_irrelevant_job_is_skipped_and_marked_seen(self):
        state = alerts.process([job("2", "QA Tester")], {"1": []}, CFG, self.senders, self.check((False, "Sales role.")))
        self.assertEqual(self.sent, [])
        self.assertEqual(state["2"], [])

    def test_keyword_misses_never_reach_groq(self):
        alerts.process([job("3", "Video Editor")], {"1": []}, CFG, self.senders, self.check((True, "x")))
        self.assertEqual(self.asked, [])

    def test_channel_retry_keeps_the_reason_and_does_not_ask_groq_again(self):
        def boom(j): raise OSError("discord down")
        senders = {"telegram": self.senders["telegram"], "discord": boom}
        state = alerts.process([job("2", "QA Tester")], {"1": []}, CFG, senders, self.check((True, "Web QA.")))
        self.sent.clear()
        state = alerts.process([job("2", "QA Tester")], state, CFG, self.senders, self.check((True, "other")))
        self.assertEqual(self.sent, [("discord", "2", "Web QA.")])
        self.assertEqual(self.asked, ["2"])
        self.assertEqual(state["2"], [])

    def test_message_shows_why_line(self):
        self.assertTrue(alerts._msg({**job("2", "QA Tester"), "why": "Web QA."}).endswith("\nWhy: Web QA."))
        self.assertNotIn("Why:", alerts._msg(job("2", "QA Tester")))


class Workflow(unittest.TestCase):
    def test_checks_out_latest_master_so_queued_runs_see_the_last_seen_json(self):
        wf = Path(".github/workflows/alerts.yml").read_text(encoding="utf8")
        self.assertRegex(wf, r"uses: actions/checkout@v4\s+with: \{ref: master\}")
        self.assertIn("workflow_dispatch", wf)
        self.assertIn("concurrency: job-alerts", wf)


if __name__ == "__main__":
    unittest.main()
