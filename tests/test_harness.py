from io import BytesIO
import os
import tempfile
import unittest
from pathlib import Path
from unittest.mock import patch
from urllib.error import URLError

import harness as h


class Response(BytesIO):
    def getcode(self):
        return 200


class HarnessTests(unittest.TestCase):
    def setUp(self):
        tmp = tempfile.TemporaryDirectory(dir=Path(__file__).resolve().parents[1])
        self.addCleanup(tmp.cleanup)
        root = Path(tmp.name).resolve()
        override = patch.object(h, "ROOT", root)
        override.start()
        self.addCleanup(override.stop)
        self.root = root
        self.topic = h.init("demo", "公开主题")
        state = h.read(self.topic, "records.json")
        state.update(zotero_status="unavailable", zotero_note="isolated test fixture")
        h.atomic(self.topic / "records.json", state)

    def test_path_and_config(self):
        config = self.root / "config.toml"
        config.write_bytes(b"keep")
        for slug in ("../config", "C:global", "aux", "x/y"):
            with self.assertRaises(ValueError):
                h.init(slug, "test")
        with self.assertRaises(FileExistsError):
            h.init("demo", "test")
        alternate = self.topic / "report.md"
        os.link(config, alternate)
        with self.assertRaises(ValueError):
            h.report(self.topic)
        self.assertEqual(config.read_bytes(), b"keep")
        self.assertEqual(alternate.read_bytes(), b"keep")

    def test_evidence_missing_and_counter_gate(self):
        state = h.read(self.topic, "records.json")
        state.update(zotero_status="unavailable", zotero_note="test fixture")
        for question in state["questions"]:
            question.update(text="fixture", acceptance="fixture")
        self.assertIn("证据", " ".join(h.check(state)))
        state["selected"]["paper"] = {
            "title": "test fixture", "confirmation": "tester",
            "publication_url": "https://example.org", "reason": "test",
            "identity": dict(status="confirmed", source="https://example.org",
                             reviewer="tester", checked_at="fixture", matched_fields="fixture")
        }
        row = dict(question="Q1.1.a", citekey="paper", claim="test",
                   locator="印刷 p. 3", excerpt="test only",
                   dataset="test", method="test", finding="test", limitation="test",
                   existence="confirmed", support="supports",
                   source="fixture", reviewer="tester", stance="support")
        state["evidence"].append(row)
        self.assertIn("反证", " ".join(h.check(state)))
        state["counter"].append(dict(question="Q1.1.a", query="negative",
                                     scope="bounded", outcome="none",
                                     reviewer="tester", source="test log",
                                     search_status="completed", checked_at="fixture"))
        self.assertEqual(h.check(state), [])
        counter = state["counter"][0]
        counter.update(outcome="found", citekey="paper", resolution="fixture")
        self.assertTrue(h.check(state))
        opposing = dict(row, stance="counter", support="contradicts")
        state["evidence"].append(opposing)
        self.assertEqual(h.check(state), [])
        counter["outcome"] = "none"
        self.assertTrue(h.check(state))
        state["evidence"].pop()
        self.assertEqual(h.check(state), [])
        leaf = state["questions"][-1]
        leaf["claims"] = ["unknown to the evidence row"]
        self.assertTrue(h.check(state))
        leaf["claims"] = [row["claim"], "uncovered claim"]
        self.assertIn("Q1.1.a: declared claims without eligible evidence", h.check(state))
        leaf["claims"] = [row["claim"]]
        self.assertEqual(h.check(state), [])
        del leaf["claims"]
        state["questions"].append(dict(id="Q1.1.b", text="fixture", acceptance="fixture"))
        self.assertIn("Q1.1.b 缺少经人工复核的原文证据", h.check(state))
        self.assertIn("Q1.1.b 缺少有效反证记录", h.check(state))
        state["questions"].pop()
        identity = state["selected"]["paper"].pop("identity")
        self.assertIn("paper 缺少独立的文献身份核验记录", h.check(state))
        state["selected"]["paper"]["identity"] = identity
        row["excerpt"] = ""
        self.assertIn("Q1.1.a 缺少经人工复核的原文证据", h.check(state))

    def test_each_opposing_paper_requires_resolution(self):
        state = h.read(self.topic, "records.json")
        question = "Q1.1.a"
        other = "Q1.1.b"
        state["questions"].append(dict(id=other, text="fixture"))
        for row in state["questions"]:
            row.update(text="fixture", acceptance="fixture")
        for citekey in ("c1", "c2", "support"):
            state["selected"][citekey] = dict(
                title=citekey, confirmation="tester", reason="fixture",
                publication_url="https://example.org",
                identity=dict(status="confirmed", source="https://example.org",
                              reviewer="tester", checked_at="fixture", matched_fields="title"),
            )
        counter = dict(question=question, citekey="c1", stance="counter", support="contradicts",
                       claim="first claim", locator="p. 1", excerpt="fixture", dataset="fixture",
                       method="fixture", finding="fixture", limitation="fixture",
                       existence="confirmed", source="fixture", reviewer="tester")
        boundary = dict(counter, citekey="c2", stance="boundary", support="qualifies")
        support = dict(counter, citekey="support", stance="support", support="supports")
        search = dict(question=question, query="fixture", scope="fixture", source="search log",
                      reviewer="tester", checked_at="fixture", search_status="completed")
        first = dict(search, outcome="found", citekey="c1", resolution="Both claims reviewed")
        second = dict(first, citekey="c2", resolution="Boundary reviewed")
        other_resolution = dict(second, question=other)
        other_support = dict(support, question=other)
        leaf = next(row for row in state["questions"] if row["id"] == question)
        leaf["claims"] = ["first claim", "second claim"]
        state["counter"] = [first, second, other_resolution]
        for stance, evidence in (
            ("counter", dict(counter, claim="second claim")),
            ("boundary", dict(boundary, claim="second claim")),
        ):
            with self.subTest(unsupported_claim=stance):
                state["evidence"] = [counter, boundary, support, evidence,
                                     dict(boundary, question=other), other_support]
                coverage = {}
                self.assertIn(f"{question}: declared claims without eligible evidence",
                              h.check(state, coverage))
                self.assertEqual(coverage[question], dict(verified=False, counter_reviewed=True,
                                                          counter_found=True))
                state["evidence"].remove(support)
                issues = h.check(state, coverage)
                self.assertIn(f"{question} 缺少经人工复核的原文证据", issues)
                self.assertFalse(coverage[question]["verified"])
        del leaf["claims"]
        state["evidence"] = [
            counter, dict(counter, locator="p. 2", claim="second claim"), boundary, support,
            dict(boundary, question=other), other_support,
        ]
        missing = f"{question}: missing counter resolution for c2"
        for label, rows, blocking, reviewed, diagnostic in (
            ("missing", [first], True, False, missing),
            ("duplicate", [first, first], True, False, missing),
            ("wrong question", [first, other_resolution], True, False, missing),
            ("wrong source", [first, dict(second, citekey="support")], True, False, missing),
            ("empty resolution", [first, dict(second, resolution=" ")], True, False, missing),
            ("none with opposition", [dict(search, outcome="none")], True, False, missing),
            ("invalid outcome", [first, dict(second, outcome="unknown")], True, False, missing),
            ("all resolved", [first, first, second], False, True, None),
            ("none after all resolved", [first, second, dict(search, outcome="none")],
             True, True, "反证记录"),
        ):
            with self.subTest(label=label):
                state["counter"] = [other_resolution, *rows]
                coverage = {}
                issues = h.check(state, coverage)
                self.assertEqual(bool(issues), blocking, issues)
                self.assertEqual(coverage[question], dict(verified=True, counter_reviewed=reviewed,
                                                          counter_found=True))
                if diagnostic:
                    self.assertIn(diagnostic, "\n".join(issues))
                h.atomic(self.topic / "records.json", state)
                self.assertEqual(h.main(["report", "demo"]), 3 if blocking else 0)
                html = h.dashboard(self.topic, state).read_text(encoding="utf-8")
                status = "counter found" if reviewed else "counter found | counter review pending"
                self.assertIn(f"<small>verified | {status}</small>", html)
                self.assertIn(f"Structural gate: {'incomplete' if blocking else 'passed'}", html)

        state["evidence"] = [support, dict(boundary, question=other), other_support]
        state["counter"] = [other_resolution, dict(search, outcome="none")]
        coverage = {}
        self.assertEqual(h.check(state, coverage), [])
        self.assertEqual(coverage[question], dict(verified=True, counter_reviewed=True,
                                                  counter_found=False))
        h.atomic(self.topic / "records.json", state)
        self.assertEqual(h.main(["report", "demo"]), 0)
        html = h.dashboard(self.topic, state).read_text(encoding="utf-8")
        self.assertIn("<small>verified | reviewed, none recorded</small>", html)
        self.assertIn("Counter found: 1.", html)

    def test_duplicate_doi(self):
        rows = [{"doi": "10.1234/ABC", "title": "test"},
                {"doi": "https://doi.org/10.1234/abc", "title": "fixture"}]
        self.assertEqual(len(h.unique(rows)), 1)

    def test_network_failure(self):
        with patch.object(h, "open_http", side_effect=URLError("fixture-private-token")):
            self.assertEqual(h.main(["search", "demo", "public test", "--online"]), 2)
            self.assertEqual(h.main(["doi", "10.1234/fixture", "--online"]), 2)
        self.assertEqual(list(self.topic.glob("search-*.json")), [])
        record, = self.topic.glob("failure-search-*.json")
        failure = h.read(self.topic, record.name)
        self.assertEqual(failure["status"], "failed")
        self.assertNotIn("fixture-private-token", str(failure))
        self.assertNotIn("candidates", failure)

    def test_manual_selection(self):
        rows = [{"doi": "10.1234/abc", "title": "test", "url": "https://example.org"}]
        h.atomic(self.topic / "search-test.json", {"status": "completed", "candidates": rows})
        args = ["select", "demo", "search-test.json", "1", "paper", "--reason", "test"]
        with self.assertRaises(SystemExit):
            h.main(args)
        self.assertEqual(h.read(self.topic, "records.json")["selected"], {})
        self.assertEqual(h.main(args + ["--confirmed-by", "tester"]), 0)
        self.assertIn("paper", h.read(self.topic, "records.json")["selected"])
        self.assertEqual(h.main(["select", "demo", "search-test.json", "1", "other",
                                 "--reason", "duplicate", "--confirmed-by", "tester"]), 2)

    def test_false_success_and_real_zero_are_distinct(self):
        for payload in (
            b'{"status":"failed","message":{"items":[],"total-results":0}}',
            b'{"status":"ok","message":{"items":[],"total-results":5}}',
            b'{"status":"ok","message":{"items":[{}],"total-results":1}}',
        ):
            with patch.object(h, "open_http", return_value=Response(payload)):
                self.assertEqual(h.main(["search", "demo", "public test", "--online"]), 2)
        self.assertEqual(list(self.topic.glob("search-*.json")), [])
        payload = b'{"status":"ok","message":{"items":[],"total-results":0}}'
        with patch.object(h, "open_http", return_value=Response(payload)):
            self.assertEqual(h.main(["search", "demo", "public test", "--online"]), 0)
        batch, = self.topic.glob("search-*.json")
        self.assertEqual(h.read(self.topic, batch.name)["candidates"], [])

    def test_hardlinked_input_and_reserved_output(self):
        config = self.root / "protected.json"
        config.write_text("{}", encoding="utf-8")
        os.link(config, self.topic / "search-link.json")
        with self.assertRaises(ValueError):
            h.read(self.topic, "search-link.json")
        with self.assertRaises(ValueError):
            h.guarded(self.topic / "AUX.json")

    def test_zotero_preflight_cli(self):
        self.assertEqual(h.main(["zotero", "demo", "checked", "--note", "   "]), 2)
        self.assertEqual(h.main(["zotero", "demo", "checked", "--note", "manual review"]), 0)
        state = h.read(self.topic, "records.json")
        self.assertEqual(state["zotero_status"], "checked")
        self.assertEqual(state["zotero_note"], "manual review")
        self.assertFalse((self.topic / "records.lock").exists())
        (self.topic / "records.lock").touch()
        self.assertEqual(h.main(["zotero", "demo", "unavailable", "--note", "conflict"]), 2)
        self.assertEqual(h.read(self.topic, "records.json")["zotero_status"], "checked")

    def test_unchecked_zotero_prevents_network(self):
        state = h.read(self.topic, "records.json")
        state["zotero_status"] = "not_checked"
        h.atomic(self.topic / "records.json", state)
        with patch.object(h, "open_http") as request:
            self.assertEqual(h.main(["search", "demo", "public test", "--online"]), 2)
        request.assert_not_called()


if __name__ == "__main__":
    unittest.main()
