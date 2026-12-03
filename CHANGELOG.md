# Changelog

## v1.2.0-rc.1 — Community prerelease

This release candidate is for evaluating the offline Community workflow with synthetic data. The CLI reports the Python-style version `1.2.0rc1`. Use an existing Python 3.11–3.14 interpreter and follow the [offline quickstart](README.md#try-it-offline). The synthetic demo is expected to exit 3 for an incomplete structural gate.

- Require anchored `support` evidence for each leaf question and each declared claim. Anchored `counter` and `boundary` evidence still requires resolution per question and citekey.

- Add bounded Semantic Scholar citation discovery and separate directional receipts.
- Add an offline HTML dashboard, synthetic exports, and an opt-in TCP-only Zotero status probe.
- Add bounded manual Zotero page offsets, a portable zipapp exercise, and role and receipt templates.
- Require direct question children, deduplicate DOI-less selections across providers, and validate candidate batches before copying only bibliographic metadata into selected records.

Local Windows tests and synthetic packaging checks are documented in the [release checklist](docs/release.md). The earlier revisions fd7d255 and cb09aca7 each passed all 12 hosted GitHub Actions jobs (runs 47038964888 and 47040022281). Crossref DOI/search and OpenAlex search passed bounded public smoke tests; Semantic Scholar returned HTTP 429. Isolated Zotero reads and Obsidian GUI rendering remain pending. The structural gate checks review records. Scientific interpretation and coverage require human review.

Upstream attribution is retained. MIT for newly authored Community material within the contributors' licensing rights was approved by the maintainer on 2026-12-03. Public release also requires maintainer verification of GitHub private vulnerability reporting. See the [deployment checklist](docs/release.md#pending-release-gates--待完成的发布门禁).

## 1.1.0 — Community release candidate

- Added consent-gated Zotero local collection reads and retained manual preflight.
- Added versioned, linked Markdown vaults with inert metadata rendering.
- Added bounded OpenAlex and Semantic Scholar adapters and retained Crossref search and DOI lookup.
- Added an offline cross-provider candidate view with source provenance, lock diagnostics and export gate status. Hardened malformed record handling, HTTP error reporting and linked-file rejection.
- Added offline diagnostics, topic status, an incomplete synthetic demo and deterministic zipapp packaging.
- Added opt-in declared claims to the structural gate, regression tests, bilingual quickstarts and agent handoff guidance.

## 0.1.0-rc.1 — Local release candidate

Initial independent CLI, manual Zotero preflight, structural evidence and counter-evidence gates, and cross-platform CI definition.
