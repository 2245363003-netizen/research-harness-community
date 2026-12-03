"""Release charter checks using synthetic records and a loopback fixture."""
from contextlib import redirect_stderr, redirect_stdout
from http.server import BaseHTTPRequestHandler, HTTPServer
from io import BytesIO, StringIO
import json
from pathlib import Path
import re
import tempfile
from threading import Thread
import unittest
from unittest.mock import patch
from urllib.error import HTTPError
from urllib.parse import parse_qs, urlsplit

import harness as h
import integrations as api


class Response(BytesIO):
    def getcode(self):
        return 200


class CandidateReleaseTests(unittest.TestCase):
    def setUp(self):
        temporary = tempfile.TemporaryDirectory(dir=h.ROOT)
        self.addCleanup(temporary.cleanup)
        root = patch.object(h, "ROOT", Path(temporary.name).resolve())
        root.start()
        self.addCleanup(root.stop)
        self.topic = h.init("sample", "Synthetic")
        self.cli("zotero", "sample", "unavailable", "--note", "Synthetic only")

    def cli(self, *args):
        self.stdout, self.stderr = StringIO(), StringIO()
        with redirect_stdout(self.stdout), redirect_stderr(self.stderr):
            return h.main(args)

    def batch(self, provider, *rows, name="one"):
        filename = f"search-{name}.json"
        h.atomic(self.topic / filename, {
            "status": "completed", "provider": provider, "candidates": list(rows),
        })
        return filename

    def test_root_requires_a_direct_child(self):
        state = h.read(self.topic, "records.json")
        state["questions"].append({"id": "Q2", "text": "Synthetic orphan"})
        self.assertIn("Q2 缺少下一级问题", h.check(state))
        state["questions"].append({"id": "Q2.1", "text": "Synthetic child"})
        self.assertNotIn("Q2 缺少下一级问题", h.check(state))

    def test_doi_less_selection_and_gate_deduplicate_across_providers(self):
        first = self.batch("Alpha", {"title": "Graph  study", "provider_id": "a"})
        self.assertEqual(self.cli("select", "sample", first, "1", "first",
                                  "--confirmed-by", "Human", "--reason", "Fixture"), 0)
        state = h.read(self.topic, "records.json")
        for provider_id in ("b", ""):
            with self.subTest(provider_id=provider_id):
                second = self.batch("Beta", {"title": "graph study", "provider_id": provider_id},
                                    name="two")
                self.assertEqual(self.cli("select", "sample", second, "1", "second",
                                          "--confirmed-by", "Human", "--reason", "Fixture"), 2)
                self.assertEqual(h.read(self.topic, "records.json"), state)
                duplicate = dict(state, selected={
                    **state["selected"], "second": {"title": "graph study",
                                                    "candidate_provider": "Beta",
                                                    "provider_id": provider_id},
                })
                self.assertIn("精读池含重复 DOI 或无 DOI 的同标题记录", h.check(duplicate))

    def test_selection_excludes_candidate_audit_fields(self):
        batch = self.batch("Fixture", {
            "title": "Synthetic", "url": "https://example.org/paper", "authors": ["Author"],
            "identity": {"status": "confirmed", "source": "https://example.org/paper",
                         "reviewer": "Injected", "checked_at": "today", "matched_fields": "title"},
            "confirmation": "Injected", "evidence": [{"status": "verified"}],
        })
        h.select(self.topic, batch, 1, "paper", "Human", "Fixture")
        state = h.read(self.topic, "records.json")
        row = state["selected"]["paper"]
        self.assertNotIn("identity", row)
        self.assertNotIn("evidence", row)
        self.assertEqual(row["authors"], ["Author"])
        self.assertEqual(row["confirmation"], "Human")
        self.assertIn("paper 缺少独立的文献身份核验记录", h.check(state))

    def test_candidate_batch_normalizes_null_optional_strings(self):
        filename = self.batch(None, {"title": "Synthetic", "doi": None,
                                     "provider_id": None, "url": None})
        h.select(self.topic, filename, 1, "paper", "Human", "Fixture")
        state = h.read(self.topic, "records.json")
        row = state["selected"]["paper"]
        for field in ("doi", "provider_id", "candidate_provider", "publication_url"):
            self.assertEqual(row[field], "")
        self.assertNotIn("selected: invalid candidate metadata", h.check(state))
        self.assertEqual(h.merged_candidates(self.topic, [filename])[0]["doi"], "")

    def test_candidate_batch_rejects_malformed_rows_before_selection(self):
        state = h.read(self.topic, "records.json")
        for malformed in (None, [], {"title": "Invalid", "doi": ["10.1234/x"]}):
            with self.subTest(malformed=malformed):
                filename = self.batch("Fixture", {"title": "Synthetic"}, malformed)
                with self.assertRaisesRegex(ValueError, "Invalid candidate"):
                    h.select(self.topic, filename, 1, "paper", "Human", "Fixture")
                with self.assertRaisesRegex(ValueError, "Invalid candidate"):
                    h.merged_candidates(self.topic, [filename])
                self.assertEqual(h.read(self.topic, "records.json"), state)

    def test_candidate_batch_rejects_nested_nonbibliographic_metadata(self):
        state = h.read(self.topic, "records.json")
        for fields in ({"authors": [{"identity": "injected"}]}, {"year": True},
                       {"issued": [[2020, {"raw": "injected"}]]}):
            with self.subTest(fields=fields):
                batch = self.batch("Fixture", {"title": "Synthetic", **fields})
                with self.assertRaisesRegex(ValueError, "Invalid candidate"):
                    h.merged_candidates(self.topic, [batch])
                with self.assertRaisesRegex(ValueError, "Invalid candidate"):
                    h.select(self.topic, batch, 1, "paper", "Human", "Fixture")
                self.assertEqual(h.read(self.topic, "records.json"), state)

    def test_citations_validate_before_network(self):
        with patch.object(h, "open_http") as send:
            with self.assertRaises(SystemExit) as rejected:
                self.cli("citations", "sample", "10.1234/ok")
            self.assertEqual(rejected.exception.code, 2)
            for seed in ("10.1234/../x", "10.1234/a b", "https://doi.org/10.1234/x",
                         "10.1234/x" + chr(10), "10.1234/%2e%2e/x"):
                self.assertEqual(self.cli("citations", "sample", seed, "--online"), 2)
            for limit in ("0", "-1", "999"):
                self.assertEqual(self.cli("citations", "sample", "10.1234/x",
                                          "--online", "--limit", limit), 2)
            send.assert_not_called()

    def test_citations_preserve_partial_success_and_gate(self):
        fixture = {"offset": 0, "next": 1, "data": [
            {"citingPaper": {"title": "Synthetic record", "paperId": "a" * 40}}
        ]}
        initial = h.check(h.read(self.topic, "records.json"))
        error = HTTPError(None, 429, "ignored body", {}, None)
        with patch.object(h, "open_http", side_effect=[
            Response(json.dumps(fixture).encode()), error,
        ]) as send:
            self.assertEqual(self.cli("citations", "sample", "10.1234/a/b", "--online"), 2)
        self.assertEqual(send.call_count, 2)
        requests = [call.args[0] for call in send.call_args_list]
        for request, route in zip(requests, ("citations", "references")):
            self.assertEqual(urlsplit(request.full_url).path,
                             "/graph/v1/paper/DOI%3A10.1234%2Fa%2Fb/" + route)
            self.assertEqual(urlsplit(request.full_url).netloc, "api.semanticscholar.org")
            self.assertEqual(urlsplit(request.full_url).scheme, "https")
            self.assertIsNone(request.get_header("X-api-key"))
        good = next(self.topic.glob("citation-*.json"))
        bad = next(self.topic.glob("failure-citation-*.json"))
        success, failure = [h.read(self.topic, path.name) for path in (good, bad)]
        self.assertEqual(success["run"], failure["run"])
        self.assertEqual((success["direction"], failure["direction"]), ("forward", "backward"))
        self.assertIn("429", failure["error"])
        row, = h.merged_candidates(self.topic, [good.name])
        self.assertEqual(row["provenance"][0]["seed"], "DOI:10.1234/a/b")
        self.assertEqual(h.check(h.read(self.topic, "records.json")), initial)
        self.assertEqual(self.cli("dashboard", "sample"), 0)
        page = (self.topic / self.stdout.getvalue().strip()).read_text(encoding="utf-8")
        self.assertIn("Citation: 1", page)
        self.assertIn("direction: backward", page)
        self.assertIn("Question coverage: 0/1", page)

    def test_citation_header_echo_and_invalid_response(self):
        key = "synthetic-header-secret"
        fixture = {"offset": 0, "data": [
            {"citedPaper": {"title": key, "paperId": "c" * 40}}
        ]}
        with patch.dict("os.environ", {"SEMANTIC_SCHOLAR_API_KEY": key}), patch.object(
            h, "open_http", return_value=Response(json.dumps(fixture).encode())
        ) as send:
            self.assertEqual(self.cli("citations", "sample", "a" * 40, "--direction",
                                      "backward", "--online", "--use-env-key"), 2)
        request = send.call_args.args[0]
        self.assertEqual(request.get_header("X-api-key"), key)
        self.assertNotIn(key, request.full_url)
        self.assertNotIn(key, self.stdout.getvalue() + self.stderr.getvalue())
        failure = next(self.topic.glob("failure-citation-*.json"))
        self.assertNotIn(key, failure.read_text(encoding="utf-8"))
        for malformed in (b'{"offset":0,"next":5,"data":[]}', b'{}', b'{"offset":0}',
                          b'{"data":[]}', b'{"offset":false,"data":[]}',
                          b'{"offset":1,"data":[]}', b'{"offset":0,"data":null}'):
            with self.subTest(malformed=malformed), patch.object(
                h, "open_http", return_value=Response(malformed)
            ):
                self.assertEqual(self.cli("citations", "sample", "a" * 40, "--direction",
                                          "backward", "--online"), 2)
                self.assertFalse(list(self.topic.glob("citation-*.json")))

        unresolved = {"offset": 0, "data": [{"citedPaper": {"paperId": None}}]}
        with patch.object(h, "open_http", return_value=Response(json.dumps(unresolved).encode())):
            self.assertEqual(self.cli("citations", "sample", "a" * 40, "--direction",
                                      "backward", "--online"), 0)
        page, = (h.read(self.topic, file.name) for file in self.topic.glob("citation-*.json"))
        self.assertEqual((page["direction"], page["total_reported"], page["candidates"]),
                         ("backward", 1, []))

        # Envelope and types from the sanitized HTTP 200 probe. Values are synthetic.
        paper = {"paperId": "c" * 40, "title": "Synthetic reference",
                 "externalIds": {"DOI": "10.1234/reference"},
                 "url": "https://example.org/reference",
                 "authors": [{"name": "Synthetic Author"}], "year": 2020}
        probe = {"offset": 0, "next": 1, "data": [{"citedPaper": paper}]}
        prior_batches = set(self.topic.glob("citation-*.json"))
        with patch.object(h, "open_http", return_value=Response(json.dumps(probe).encode())) as send:
            self.assertEqual(self.cli("citations", "sample", "a" * 40, "--direction",
                                      "backward", "--online", "--limit", "1"), 0)
        send.assert_called_once()
        batch, = set(self.topic.glob("citation-*.json")) - prior_batches
        page = h.read(self.topic, batch.name)
        self.assertEqual((page["direction"], page["total_reported"]), ("backward", 1))
        row, = page["candidates"]
        self.assertEqual((row["provider_id"], row["title"], row["doi"], row["url"],
                          row["authors"], row["year"]),
                         (paper["paperId"], paper["title"], paper["externalIds"]["DOI"],
                          paper["url"], ["Synthetic Author"], 2020))

    def test_dashboard_escapes_data_and_vault_links_resolve(self):
        title = '<script>alert(1)</script> " onmouseover="x'
        state = h.initial_state(title)
        for row in state["questions"]:
            row["text"] = "javascript:alert(1) data:text/html ../../secret ![[bad]]"
        h.atomic(self.topic / "records.json", state)
        output = h.dashboard(self.topic, state).read_text(encoding="utf-8")
        self.assertIn("&lt;script&gt;", output)
        self.assertIn("&quot; onmouseover=&quot;", output)
        self.assertNotRegex(output, r"<script|src=|<link|@import")
        self.assertEqual(re.findall(r'href="([^"]+)"', output),
                         ["#overview", "#questions", "#candidates", "#missing", "#provenance"])
        self.assertIn("@media", output)
        vault = h.export(self.topic, state)
        self.assertTrue((vault / "Index.md").is_file())
        for note in vault.glob("*.md"):
            content = note.read_text(encoding="utf-8")
            self.assertNotIn("![[", content)
            for target in re.findall(r"\[\[([^\]]+)\]\]", content):
                self.assertTrue((vault / (target + ".md")).is_file())

    def test_zotero_and_redirects_over_loopback_http(self):
        requests = []
        replies = [
            (200, [{"key": "ABCDEFGH", "data": {"itemType": "book", "title": "Synthetic"}},
                   {"key": "BCDEFGHI", "data": {"itemType": "book"}}]),
            (200, []), (500, {}),
            *[(code, {}) for code in (301, 302, 307, 308)],
        ]

        class Handler(BaseHTTPRequestHandler):
            def log_message(self, *args):
                pass

            def do_GET(self):
                requests.append(self.path)
                code, body = replies.pop(0)
                self.send_response(code)
                self.send_header("Location", "/must-not-follow")
                self.send_header("Link", "</must-not-follow>; rel=next")
                self.end_headers()
                self.wfile.write(json.dumps(body).encode())

        prior = h.read(self.topic, "records.json")
        with HTTPServer(("127.0.0.1", 0), Handler) as server:
            thread = Thread(target=server.serve_forever)
            thread.start()
            try:
                base = f"http://127.0.0.1:{server.server_port}/api/users/0/collections"
                with patch.object(api, "ZOTERO", base):
                    for page, expected in enumerate((0, 0, 2, 2, 2, 2, 2)):
                        self.assertEqual(self.cli("zotero-search", "sample", "ABCDEFGH",
                                                  "synthetic", "--local", "--limit", "2",
                                                  "--start", str(2 * page)), expected)
                    self.assertEqual(self.cli("zotero-search", "sample", "../bad",
                                              "synthetic", "--local"), 2)
            finally:
                server.shutdown()
                thread.join()
        self.assertEqual(len(requests), 7)
        self.assertTrue(all(parse_qs(urlsplit(path).query)["limit"] == ["2"]
                            for path in requests))
        self.assertEqual([parse_qs(urlsplit(path).query)["start"] for path in requests],
                         [[str(2 * page)] for page in range(7)])
        batches = [h.read(self.topic, path.name) for path in self.topic.glob("zotero-*.json")]
        self.assertEqual(sorted((b["total_reported"], len(b["candidates"])) for b in batches),
                         [(0, 0), (2, 1)])
        self.assertEqual(h.read(self.topic, "records.json"), prior)
