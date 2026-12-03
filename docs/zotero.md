# Zotero read-only preflight

In Zotero desktop, the Local API must be enabled in Settings → Advanced under “Allow other applications on this computer to communicate with Zotero.” A disabled API returns HTTP 403. Use a collection key you have identified in the app. The command requires consent for that collection and query.

```sh
python -X utf8 -B harness.py zotero-search sample ABCDEFGH "sorting comparison" --local --limit 10
```

The CLI sends a single GET to `http://localhost:23119/api/users/0/collections/<key>/items/top` via a direct connection. It bounds the query to 250 printable characters and the page to 50 entries. It retains titles, DOI and item keys from top-level bibliographic entries, discards attachment, note, and annotation entries, and skips bibliographic entries with no usable title, and follows zero links. The recorded count is the number of entries in the returned page, before filtering and deduplication. No credentials, attachments, PDFs, write or authorization calls are involved.

Review the local batch and record actual scope and outcome with `zotero sample checked --note "Reviewed collection …, query …, batch …"`. A network or API error produces a failure record and leaves the existing preflight state untouched. A local batch alone does not attest that a human checked it.

For manual fallback, identify and search the collection in Zotero UI. Optionally export a new local bibliography snapshot into the topic, then check title, authors, year, DOI and CiteKey. Keep prior snapshots under separate names. Record the scope and actual outcome using `zotero sample checked --note "..."`. If no local review was possible, use `unavailable` with the actual reason. Do not interpret an unavailable API as an empty library.

See [Zotero Local API documentation](https://www.zotero.org/support/dev/web_api/v3/local_api).

Use an explicitly authorized, disposable test collection with synthetic bibliographic records for live verification.
Keep the existing library, sync and client settings outside the test. If the Local API is unavailable, record
the blocker. `integration-status --probe-zotero` checks whether the IPv4 loopback port accepts a TCP connection.
It sends no HTTP request and cannot establish collection access. With consent, `--start 10 --limit 10`
requests a later slice independently. The client ignores pagination links.
