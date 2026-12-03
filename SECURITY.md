# Security and privacy

Use the CLI in a trusted local workspace. Do not concurrently replace directories or edit records during a write operation. The CLI does not install software, change client settings, store API credentials, or share them with anyone other than the selected provider. Keep unpublished data and private settings outside the repository.

## Online metadata

Online requests require explicit consent via `--online`. A metadata search sends the public query and result limit to the selected provider (Crossref, OpenAlex, or Semantic Scholar). DOI lookup sends the public DOI to Crossref. Citation and reference lookup sends a public DOI or Semantic Scholar paper ID to Semantic Scholar. Use only public terms and identifiers.

For OpenAlex and Semantic Scholar searches and Semantic Scholar citation and reference lookups, `--use-env-key` opts into reading the selected provider's environment credential. The CLI sends it only to that provider in a request header. OpenAlex uses `OPENALEX_API_KEY` and Semantic Scholar uses `SEMANTIC_SCHOLAR_API_KEY`. Crossref requests use no key. Online metadata requests use fixed endpoints over HTTPS. The HTTP client disables proxies and does not follow redirects. The CLI never uploads PDFs.

## Local integrations

Zotero access requires explicit consent via `--local`. The CLI makes one bounded, read-only GET request to the local API at `localhost:23119` for the specified collection and query, with a result limit and caller-selected offset. It saves only top-level bibliographic titles, DOIs and item keys as candidate metadata. It skips attachments, notes and annotations, does not follow attachment links, and makes no library or settings changes. The optional `integration-status --probe-zotero` opens a TCP connection to `127.0.0.1:23119` and sends no HTTP request. It checks port reachability alone.

The Obsidian-compatible export writes Markdown to a new versioned folder under the topic. The CLI does not open Obsidian or initiate sync. Review the export for private research before opening it in a synced location or enabling Obsidian Sync or another sync service.

## Reporting security issues

To disclose a vulnerability privately, open the Community repository’s [Advisories page](https://github.com/2245363003-netizen/research-harness-community/security/advisories) and select **Report a vulnerability**. Keep vulnerability details, credentials and private research out of public issues. If the private reporting option is unavailable, do not disclose sensitive details publicly; contact the maintainer to request a private reporting channel.
