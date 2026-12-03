# English quickstart

Run from the source directory with an existing Python 3.11+ interpreter. On Windows, `research.cmd` also supports an existing interpreter selected by `RESEARCH_HARNESS_PYTHON`.

```sh
python -X utf8 -B harness.py init sample "Sorting routines"
python -X utf8 -B harness.py zotero sample unavailable --note "No local collection available"
python -X utf8 -B harness.py status sample
python -X utf8 -B harness.py export sample
```

Use the `unavailable` entry only when it describes your actual preflight. Edit `topics/sample/records.json` and `strategy.md`. Define the three-level question tree and its acceptance criteria. Run `report sample` to write the structural report. Exit 0 means the recorded checks passed, 2 means an input or operational error, and 3 means an incomplete gate.

After Zotero preflight, use one of `--provider crossref`, `--provider openalex`, or `--provider semantic-scholar` with `search sample "sorting comparison count" --online`. Each batch captures its UTC timestamp, fixed endpoint, query, purpose, limit and candidate rows. Failed calls write a separate failure record. Browse the batch, then run `select sample <actual-batch-file> <one-based-row> <CiteKey> --confirmed-by <reviewer> --reason <reason>` only after human selection. Confirm the publication identity independently and read original sources. Record evidence and a bounded counter-search for every leaf. See the [record field tables](quickstart.md) and [research workflow](../workflows/research.md).

To inspect candidates from multiple batches in one view, pass the completed batch filenames from the topic to `candidates sample <first-batch> <second-batch>`. Use the batch name and row from its provenance when running `select`.

Open the new `vault-*` folder as a vault if you have Obsidian, or read `Index.md` in an editor. Use a fresh export to reflect record updates. Generated links connect questions, papers, evidence, counter-evidence, gaps and reproducibility notes. Dynamic fields display as inert text.

To package offline, build into an existing release directory outside the source checkout if your permissions allow it. The source files and attribution are the only archive inputs.

```sh
python -X utf8 -B build_zipapp.py research-harness.pyz
python -X utf8 -B research-harness.pyz doctor
python -X utf8 -B research-harness.pyz demo
```

Copy the archive into a writable directory and run it there. Topics live beside the archive. The source checkout is required for `check`.

## Inspect a synthetic topic

Run from the source workspace with Python 3.11 or later.

```sh
python -X utf8 -B harness.py demo --export-topic practice
python -X utf8 -B harness.py status practice
python -X utf8 -B harness.py dashboard practice
python -X utf8 -B harness.py integration-status
```

Use a new topic name. The demo and status should exit 3 and list missing original-source and
counter-evidence. Open the generated dashboard as a local file. It shows zero verified leaf
questions, zero candidates and the missing records. For a vault check, open the generated vault
directory as a separate Obsidian vault, select Index and follow the question links. Verify that it
contains no active embeds. File checks and GUI checks are separate acceptance steps.

For a public DOI you are authorized to send, first record actual Zotero preflight or unavailability
with the `zotero` command. Then call `citations TOPIC DOI --online --direction both --limit 5`.
This sends one request per direction to Semantic Scholar and saves separate batches. Use
`candidates TOPIC BATCH ...` to inspect completed batches. A failure returns 2 and retains the
other direction's successful candidates. Record selection with `select`, and review identity,
original sources and counter-evidence before claiming coverage. See [release limitations](release.md).

Build the portable package with `python -X utf8 -B build_zipapp.py research.pyz`. Run `python -X utf8 -B research.pyz doctor` on Windows, macOS or Linux. On Windows, an adjacent `research.cmd` also accepts the packaged commands when the source entry point is absent.
