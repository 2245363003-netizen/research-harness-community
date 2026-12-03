# Research Harness Community

A local research CLI for organizing literature reviews. Track candidate papers, record which ones you select and verify, and link original-source evidence, counter-evidence and reproducibility notes to a three-level question tree.

[English quickstart](docs/quickstart.en.md) · [中文指南](README.zh-CN.md) · [Zotero](docs/zotero.md) · [Release notes](CHANGELOG.md#v120-rc1--community-prerelease)

## Try it offline

From the extracted source folder, use an existing Python interpreter. The prerelease targets Python 3.11–3.14 and uses only the standard library. No package installation, API account, Zotero or Obsidian is needed. Use `python3` on macOS or Linux if that is your interpreter command, or `py -3` on Windows.

```sh
python -X utf8 -B harness.py doctor
python -X utf8 -B harness.py demo
```

`doctor` should exit 0. The synthetic `demo` intentionally exits 3 because original-source evidence and counter-evidence are missing. Use `status <topic>` for open checks on a real topic and `python -X utf8 -B harness.py check` to run the offline source tests. The [synthetic dashboard](examples/synthetic-dashboard.html) shows the expected incomplete state.

## Scope and release status

The structural gate checks the completeness and consistency of human attestations. Reviewers still confirm selection, publication identity, original-source interpretation and search coverage. Provider searches fetch one metadata page per request and omit full-text retrieval and automatic claim verification.

The Crossref, OpenAlex and Semantic Scholar clients receive bounded public queries with explicit consent. DOI lookup sends a public DOI to Crossref, and citation and reference lookup sends a public DOI or paper ID to Semantic Scholar. Zotero can read one specified local collection or use manual preflight. The Markdown exporter creates a versioned Obsidian-compatible folder with internal links. Agents are optional. See the [security and privacy disclosure](SECURITY.md).

The upstream MIT notice is preserved in [LICENSE](LICENSE). New Community material within the contributors' licensing rights is licensed under MIT. See [NOTICE](NOTICE.md).

GitHub `v1.2.0-rc.1` is a Community release candidate, not a stable release. The [release checklist](docs/release.md) records validation history and limitations. Crossref DOI/search and OpenAlex search succeeded in bounded public smoke tests on 2026-12-03; Semantic Scholar was rate limited. Isolated Zotero collection access and Obsidian GUI rendering have not been verified; manual workflows remain available. See the [contribution guide](CONTRIBUTING.md) and [agent handoff](docs/agent-protocols.md).
