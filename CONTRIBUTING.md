# Contributing

Keep changes small and independently testable. From the source directory, run `python -X utf8 -B harness.py check` and report the OS, Python version, exit code and any skips. For packaging or export changes, also run `python -X utf8 -B examples/review_demo.py` to check build reproducibility and packaged CLI behavior. Report platform results only for environments actually exercised.

Use synthetic fixtures or public metadata. For ordinary bugs, use the [bug report template](.github/ISSUE_TEMPLATE/bug_report.md) and include a minimal synthetic reproduction, expected and actual behavior, and a short sanitized error excerpt. Exclude personal data, unpublished research, PDFs, credentials, local paths, raw logs, provider responses, and Zotero or Obsidian exports. Follow the [security policy](SECURITY.md) for suspected vulnerabilities.

Provider changes must distinguish failed requests from genuine zero hits, record provenance, and require explicit online consent. Skills must distinguish agent instructions from verified automation. Preserve existing MIT notices and document new dependencies and licenses. MIT for new Community material remains subject to maintainer approval. See [attribution](NOTICE.md).
