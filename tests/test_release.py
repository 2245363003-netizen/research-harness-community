import contextlib
from io import BytesIO, StringIO
import json
import os
import re
from pathlib import Path
import tempfile
import unittest
from unittest.mock import patch
from urllib.error import HTTPError, URLError

import harness as h
import integrations as api


class SecurityDisclosureTests(unittest.TestCase):
    def test_security_discloses_provider_and_local_data_boundaries(self):
        disclosure = (h.ROOT / "SECURITY.md").read_text(encoding="utf-8").casefold()
        terms = [provider.label for provider in api.PROVIDERS.values()]
        terms += [provider.env_key for provider in api.PROVIDERS.values() if provider.env_key]
        terms += [
            "public query", "public DOI", "Semantic Scholar paper ID", "explicit consent",
            "public query and result limit",
            "--online", "--use-env-key", "only to that provider", "request header",
            "fixed endpoints", "does not follow redirects", "never uploads PDFs",
            "--local", "read-only", "localhost:23119", "specified collection",
            "skips attachments, notes and annotations", "integration-status --probe-zotero",
            "does not follow attachment links",
            "TCP", "no HTTP request", "Obsidian", "under the topic", "synced location",
            "report a vulnerability", "advisories", "out of public issues",
            "private reporting option is unavailable", "do not disclose sensitive details publicly",
        ]
        for term in terms:
            with self.subTest(term=term):
                self.assertIn(term.casefold(), disclosure)
        for name in ("README.md", "README.zh-CN.md"):
            with self.subTest(readme=name):
                self.assertIn("](SECURITY.md)", (h.ROOT / name).read_text(encoding="utf-8"))


class Response(BytesIO):
    def getcode(self):
        return 200


class ReleaseTests(unittest.TestCase):
    def setUp(self):
        self.temp = tempfile.TemporaryDirectory(dir=h.ROOT)
        self.addCleanup(self.temp.cleanup)
        override = patch.object(h, "ROOT", Path(self.temp.name).resolve())
        override.start()
        self.addCleanup(override.stop)
        self.topic = h.init("sample", "Synthetic")

    def run_cli(self, *args):
        with contextlib.redirect_stdout(StringIO()), contextlib.redirect_stderr(StringIO()):
            return h.main(list(args))

    def test_malformed_records(self):
        state = h.read(self.topic, "records.json")
        state["selected"]["broken"] = {"identity": None, "doi": 42}
        state["evidence"] = [{"question": [], "citekey": {}, "stance": []}]
        for questions in (state["questions"], {}):
            state["questions"] = questions
            h.atomic(self.topic / "records.json", state)
            self.assertEqual(self.run_cli("report", "sample"), 3)
            report = (self.topic / "report.md").read_text(encoding="utf-8")
            self.assertIn("selected: invalid candidate metadata" if questions else
                          "questions: expected a list of objects", report)


    def test_hardlinked_destination(self):
        path = self.topic / "records.json"
        os.link(path, self.topic / "other.json")
        with self.assertRaises(ValueError):
            h.atomic(path, {})


    def test_zotero_partial_data(self):
        endpoint = api.zotero_endpoint("ABCDEFGH")
        with patch.object(h, "open_http") as send:
            for url, limit in (("http://example.invalid", 1), (endpoint, 51)):
                with self.assertRaises(ValueError):
                    api.zotero_rows(send, url, "fixture", limit)
            send.assert_not_called()
        data = [{"key": "ABCDEFGH", "data": {"itemType": "case", "caseName": "Fixture"}},
                {"key": "HGFEDCBA", "data": {"itemType": "book"}}]
        total, rows = api.zotero_rows(lambda _: Response(json.dumps(data).encode()),
                                     endpoint, "fixture", 4)
        self.assertEqual((total, [row["title"] for row in rows]), (2, ["Fixture"]))


    def test_optional_provider_fields(self):
        row = api.crossref_item({"title": ["Fixture"], "author": None, "issued": None,
                                 "URL": "javascript:alert(1)"})
        self.assertEqual((row["authors"], row["issued"], row["url"]), ([], [], ""))
        self.assertEqual(api.normalize_doi("https://doi.org/10.1234%2FABC"), "10.1234/abc")
        self.assertEqual(api.candidate("Fixture", "https://doi.org/10.1234%2Fabc%0Ainj")["doi"], "")
        body = {"total": 1, "data": [{"title": "Fixture", "authors": [{"name": "test-secret"}]}]}
        with patch.dict(os.environ, {"SEMANTIC_SCHOLAR_API_KEY": "test-secret"}):
            with self.assertRaises(ConnectionError):
                api.PROVIDERS["semantic-scholar"].search(
                    lambda _: Response(json.dumps(body).encode()), "fixture", 1, True)


    def test_doctor_lock_and_export_index(self):
        (self.topic / "records.lock").touch()
        output = StringIO()
        with contextlib.redirect_stdout(output), patch.object(h, "open_http") as send:
            self.assertEqual(h.main(["doctor"]), 0)
        send.assert_not_called()
        self.assertIn("sample", output.getvalue())
        self.assertEqual(self.run_cli("export", "sample"), 0)
        index, = self.topic.glob("vault-*/Index.md")
        self.assertIn("Structural gate: incomplete", index.read_text(encoding="utf-8"))
        for note in index.parent.glob("*.md"):
            for link in re.findall(r"\[\[([^\]]+)\]\]", note.read_text(encoding="utf-8")):
                self.assertTrue((index.parent / (link + ".md")).is_file(), link)

    def test_cross_provider_candidate_provenance(self):
        for name, provider, doi in (("one", "Crossref", "10.1234/ABC"),
                                    ("two", "OpenAlex", "https://doi.org/10.1234%2Fabc")):
            h.atomic(self.topic / f"search-{name}.json", {
                "status": "completed", "provider": provider, "at": "fixture",
                "candidates": [{"title": "Fixture", "doi": doi, "provider_id": name}],
            })
        output = StringIO()
        with contextlib.redirect_stdout(output), patch.object(h, "open_http") as send:
            self.assertEqual(h.main(["candidates", "sample", "search-one.json", "search-two.json"]), 0)
        send.assert_not_called()
        row, = json.loads(output.getvalue())
        self.assertEqual([source["provider"] for source in row["provenance"]], ["Crossref", "OpenAlex"])
        self.assertEqual([source["external_id"] for source in row["provenance"]], ["one", "two"])
        self.assertEqual(h.read(self.topic, "records.json")["selected"], {})

    def test_local_consent_and_failure(self):
        args = ("zotero-search", "sample", "ABCDEFGH", "public fixture")
        with patch.object(h, "open_http", side_effect=URLError("private path")) as send:
            with self.assertRaises(SystemExit):
                self.run_cli(*args)
            send.assert_not_called()
            self.assertEqual(self.run_cli(*args, "--local"), 2)
        failure, = self.topic.glob("failure-zotero-*.json")
        self.assertNotIn("private path", failure.read_text(encoding="utf-8"))
        self.assertEqual(h.read(self.topic, "records.json")["zotero_status"], "not_checked")

    def test_local_zero_and_bounds(self):
        with patch.object(h, "open_http", return_value=Response(b"[]")) as send:
            self.assertEqual(self.run_cli("zotero-search", "sample", "../file", "fixture", "--local"), 2)
            send.assert_not_called()
            self.assertEqual(self.run_cli("zotero-search", "sample", "ABCDEFGH", "fixture",
                                          "--local", "--limit", "4"), 0)
        request = send.call_args.args[0]
        self.assertEqual(request.get_method(), "GET")
        self.assertTrue(request.full_url.startswith(
            "http://localhost:23119/api/users/0/collections/ABCDEFGH/items/top?"))
        self.assertIn("limit=4", request.full_url)
        batch, = self.topic.glob("zotero-*.json")
        self.assertEqual(h.read(self.topic, batch.name)["candidates"], [])
        self.assertEqual(h.read(self.topic, "records.json")["zotero_status"], "not_checked")

    def test_provider_rate_limit_and_privacy(self):
        self.run_cli("zotero", "sample", "unavailable", "--note", "fixture")
        response = HTTPError("https://example.invalid/secret", 429, "secret", {}, None)
        with patch.dict(os.environ, {"OPENALEX_API_KEY": "test-secret"}), patch.object(
            h, "open_http", side_effect=response
        ) as send:
            self.assertEqual(self.run_cli("search", "sample", "fixture", "--online",
                                          "--provider", "openalex", "--use-env-key"), 2)
        request = send.call_args.args[0]
        self.assertEqual(request.get_header("Authorization"), "Bearer test-secret")
        self.assertNotIn("test-secret", request.full_url)
        failure, = self.topic.glob("failure-search-*.json")
        self.assertIn("429", failure.read_text(encoding="utf-8"))
        self.assertNotIn("secret", failure.read_text(encoding="utf-8"))

    def test_provider_shapes_and_dedup(self):
        self.run_cli("zotero", "sample", "unavailable", "--note", "fixture")
        entries = [{"title": "One", "externalIds": {"DOI": d}}
                   for d in ("10.1234/ABC", "https://doi.org/10.1234/abc")]
        for payload, expected in (({"total": 2, "data": entries}, 0),
                                  ({"total": 2, "data": []}, 2),
                                  ({"error": "bad", "total": 0}, 2),
                                  ({"total": 0}, 0)):
            with patch.object(h, "open_http", return_value=Response(json.dumps(payload).encode())):
                self.assertEqual(self.run_cli("search", "sample", "fixture", "--online",
                                              "--provider", "semantic-scholar"), expected)
        batches = [h.read(self.topic, p.name) for p in self.topic.glob("search-*.json")]
        self.assertEqual(sorted(len(batch["candidates"]) for batch in batches), [0, 1])

    def test_export_is_versioned_and_inert(self):
        state = h.read(self.topic, "records.json")
        state["title"] = "bad ![[note]] ![image](https://example.invalid) <img> ```"
        state["selected"]["../../escape"] = {"title": state["title"]}
        state["evidence"] = [{"question": "Q1.1.a", "citekey": "../../escape"}]
        state["counter"] = [{"question": "Q1.1.a", "citekey": "../../escape"}]
        state["gaps"] = [{"question": "Q1.1.a", "observation": "file:///example"}]
        state["reproduction"] = [{"question": "Q1.1.a", "procedure": "obsidian://open"}]
        h.atomic(self.topic / "records.json", state)
        self.assertEqual(self.run_cli("export", "sample"), 0)
        first, = self.topic.glob("vault-*")
        sentinel = first / ".obsidian"
        sentinel.mkdir()
        (sentinel / "keep").write_bytes(b"keep")
        self.assertEqual(self.run_cli("export", "sample"), 0)
        self.assertEqual(len(list(self.topic.glob("vault-*"))), 2)
        self.assertEqual((sentinel / "keep").read_bytes(), b"keep")
        all_notes = "\n".join(p.read_text(encoding="utf-8") for p in first.glob("*.md"))
        for marker in ("![[", "![", "<img>", "```"):
            self.assertNotIn(marker, all_notes)
        self.assertIn("[[Paper-1]]", (first / "Evidence-1.md").read_text(encoding="utf-8"))
        for name in ("Counter-1", "Gap-1", "Reproducibility-1"):
            self.assertIn("[[Question-3]]", (first / f"{name}.md").read_text(encoding="utf-8"))
        for link in re.findall(r"\[\[([^\]]+)\]\]", all_notes):
            self.assertTrue((first / (link + ".md")).is_file(), link)

    def test_demo_returns_incomplete_and_leaves_no_topic(self):
        self.assertEqual(self.run_cli("demo"), 3)
        self.assertEqual([p.name for p in self.topic.parent.iterdir()], ["sample"])


    def test_redirect_does_not_follow_or_use_proxy(self):
        from urllib.request import BaseHandler, build_opener

        seen = []

        class FakeHTTPS(BaseHandler):
            handler_order = 100

            def https_open(self, request):
                seen.append(request.full_url)
                if len(seen) > 1:
                    raise HTTPError(request.full_url, 404, "fixture", {}, None)
                return self.parent.error(
                    "https", request, BytesIO(), 302, "fixture",
                    {"location": "https://example.invalid/redirect"},
                )

        def fixture_opener(*handlers):
            return build_opener(*handlers, FakeHTTPS())

        self.run_cli("zotero", "sample", "unavailable", "--note", "fixture")
        with patch.object(h, "build_opener", side_effect=fixture_opener) as factory:
            self.assertEqual(self.run_cli("search", "sample", "fixture", "--online"), 2)
        self.assertEqual(len(seen), 1)
        self.assertEqual(factory.call_args.args[0].proxies, {})
        self.assertTrue(seen[0].startswith("https://api.crossref.org/works?"))

    def test_local_invalid_responses_and_private_field_filter(self):
        for body in (b"null", b"[{}]", b"not json"):
            with patch.object(h, "open_http", return_value=Response(body)):
                self.assertEqual(self.run_cli("zotero-search", "sample", "ABCDEFGH",
                                              "fixture", "--local"), 2)
        self.assertEqual(list(self.topic.glob("zotero-*.json")), [])
        rows = [
            {"key": "ABCDEFGH", "data": {"itemType": "journalArticle", "title": "Fixture",
                                        "abstractNote": "private-note", "path": "private-path"}},
            {"key": "GFEDCBAH", "data": {"itemType": "attachment", "path": "private-pdf"}},
        ]
        with patch.object(h, "open_http", return_value=Response(json.dumps(rows).encode())):
            self.assertEqual(self.run_cli("zotero-search", "sample", "ABCDEFGH",
                                          "fixture", "--local"), 0)
        batch, = self.topic.glob("zotero-*.json")
        self.assertNotIn("private-", batch.read_text(encoding="utf-8"))
        record = h.read(self.topic, batch.name)
        self.assertEqual(record["total_reported"], 2)
        self.assertEqual(len(record["candidates"]), 1)

    def test_export_rejects_traversal_and_hardlinked_records(self):
        target = h.ROOT / "original.json"
        state = self.topic / "records.json"
        original = state.read_bytes()
        state.rename(target)
        os.link(target, state)
        for topic in ("sample", "../sample", "sample:stream", "AUX"):
            self.assertEqual(self.run_cli("export", topic), 2)
        self.assertEqual(target.read_bytes(), original)
        self.assertEqual(list(self.topic.glob("vault-*")), [])

    def test_export_rejects_symlink_topic(self):
        other = self.topic.parent / "link"
        try:
            other.symlink_to(self.topic, target_is_directory=True)
        except (OSError, NotImplementedError):
            self.skipTest("Directory symlinks unavailable to this account")
        self.assertEqual(self.run_cli("export", "link"), 2)
        self.assertEqual(list(self.topic.glob("vault-*")), [])

    def test_lookup_body_limit_and_timeout(self):
        self.assertEqual(self.run_cli("zotero", "sample", "checked", "--note", "manual"), 0)
        args = ("zotero-search", "sample", "ABCDEFGH", "fixture", "--local")
        for failure in (TimeoutError("private"), HTTPError("http://localhost", 500, "private", {}, None)):
            with patch.object(h, "open_http", side_effect=failure):
                self.assertEqual(self.run_cli(*args), 2)
        with patch.object(h, "open_http", return_value=Response(b" " * 4_000_001)):
            self.assertEqual(self.run_cli("search", "sample", "fixture", "--online"), 2)
        self.assertEqual(h.read(self.topic, "records.json")["zotero_status"], "checked")
        self.assertFalse(list(self.topic.glob("search-*.json")))
        for path in self.topic.glob("failure-*.json"):
            self.assertNotIn("private", path.read_text(encoding="utf-8"))

    def test_doi_path_does_not_gain_segments(self):
        with patch.object(h, "open_http", return_value=Response(b"{}")) as send:
            self.assertEqual(self.run_cli("doi", "10.1234/../../fixture", "--online"), 2)
        self.assertTrue(send.call_args.args[0].full_url.endswith("10.1234%2F..%2F..%2Ffixture"))

    def test_zipapp_metadata_is_independent_of_host_and_line_endings(self):
        import sys
        from zipfile import ZipFile, ZIP_STORED
        import build_zipapp as package

        with tempfile.TemporaryDirectory(dir=h.ROOT) as directory:
            root = Path(directory)
            archives = []
            for platform, ending in (("win32", b"\r\n"), ("linux", b"\n")):
                for name in package.FILES:
                    (root / name).write_bytes(b"synthetic" + ending)
                archive = root / (platform + ".pyz")
                with patch.object(package, "ROOT", root), patch.object(sys, "platform", platform):
                    package.build(archive)
                archives.append(archive.read_bytes())
                with ZipFile(archive) as stream:
                    for info in stream.infolist():
                        self.assertEqual((info.create_system, info.external_attr), (3, 0o100644 << 16))
                        self.assertEqual(info.date_time, (1980, 1, 1, 0, 0, 0))
                        self.assertEqual(info.compress_type, ZIP_STORED)
                        self.assertEqual((info.extra, info.comment), (b"", b""))
            self.assertEqual(*archives)

    def test_zipapp_is_reproducible_and_refuses_incomplete_demo(self):
        import subprocess
        import sys
        from zipfile import ZipFile
        from build_zipapp import build

        one, two = (h.ROOT / name for name in ("one.pyz", "two.pyz"))
        build(one)
        build(two)
        self.assertEqual(one.read_bytes(), two.read_bytes())
        with ZipFile(one) as archive:
            self.assertEqual(set(archive.namelist()), {
                "__main__.py", "harness.py", "integrations.py", "vault.py", "dashboard.py", "LICENSE", "NOTICE.md",
            })
        with self.assertRaises(FileExistsError):
            build(one)
        for args, expected in ((("doctor",), 0), (("demo",), 3),
                               (("init", "packaged", "Synthetic"), 0),
                               (("status", "packaged"), 3), (("report", "packaged"), 3),
                               (("export", "packaged"), 0)):
            result = subprocess.run([sys.executable, "-X", "utf8", "-B", str(one), *args],
                                    capture_output=True, text=True, encoding="utf-8")
            self.assertEqual(result.returncode, expected, result.stderr)
        topic = h.ROOT / "topics" / "packaged"
        self.assertTrue((topic / "report.md").is_file())
        self.assertEqual(len(list(topic.glob("vault-*/Index.md"))), 1)


    def test_reparse_point_guard(self):
        from types import SimpleNamespace

        lstat = Path.lstat

        def simulated(path):
            if path == self.topic:
                return SimpleNamespace(st_mode=0, st_file_attributes=0x400)
            return lstat(path)

        with patch.object(Path, "lstat", simulated):
            self.assertEqual(self.run_cli("export", "sample"), 2)
        self.assertEqual(list(self.topic.glob("vault-*")), [])

    def test_openalex_success_and_key_opt_in(self):
        self.run_cli("zotero", "sample", "unavailable", "--note", "fixture")
        body = json.dumps({"meta": {"count": 1}, "results": [
            {"id": "https://openalex.org/W123", "display_name": "Synthetic fixture",
             "doi": "https://doi.org/10.1234/example"}
        ]}).encode()
        with patch.dict(os.environ, {"OPENALEX_API_KEY": "test-secret"}), patch.object(
            h, "open_http", return_value=Response(body)
        ) as send:
            self.assertEqual(self.run_cli("search", "sample", "fixture", "--online",
                                          "--provider", "openalex"), 0)
        self.assertIsNone(send.call_args.args[0].get_header("Authorization"))
        batch, = self.topic.glob("search-*.json")
        record = h.read(self.topic, batch.name)
        self.assertEqual(record["provider"], "OpenAlex")
        self.assertEqual(record["candidates"][0]["doi"], "10.1234/example")

    def test_provider_credential_echo_is_not_persisted(self):
        self.run_cli("zotero", "sample", "unavailable", "--note", "fixture")
        body = b'{"meta":{"count":1},"results":[{"display_name":"echo test-secret"}]}'
        with patch.dict(os.environ, {"OPENALEX_API_KEY": "test-secret"}), patch.object(
            h, "open_http", return_value=Response(body)
        ):
            self.assertEqual(self.run_cli("search", "sample", "fixture", "--online",
                                          "--provider", "openalex", "--use-env-key"), 2)
        self.assertEqual(list(self.topic.glob("search-*.json")), [])

    def test_report_diagnostics_are_inert(self):
        state = h.read(self.topic, "records.json")
        state["questions"].append({"id": "Q![[private]]", "text": "fixture"})
        h.atomic(self.topic / "records.json", state)
        self.assertEqual(self.run_cli("report", "sample"), 3)
        report = (self.topic / "report.md").read_text(encoding="utf-8")
        self.assertNotIn("![[", report)
