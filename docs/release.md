# Community v1.2.0-rc.1 release checks, privacy and limitations

- Review the exact proposed Git index allowlist against reviewed source, tests, docs, workflow, and license. Exclude topics, vaults, archives, logs, databases, PDFs, bibliography exports, unpublished data and credentials.
- Run `python -X utf8 -B harness.py check` on available Windows Python versions and record the exact versions. Confirm the configured CI matrix on Windows, Linux and macOS for Python 3.11, 3.12, 3.13 and 3.14 with actual runs before claiming platform coverage.
- Verify `doctor` exits 0 and `demo` exits 3. If doctor reports a lock, check that all writers have stopped before manually removing the stale topic-local `records.lock`. Build two zipapps and compare the archives byte-for-byte, then run the packaged CLI.
- Obtain independent review with an explicit completion marker and verification exit code. Perform a manual Zotero Local API check against an authorized local collection and a manual Obsidian rendering check. Record which provider calls and GUI checks are mocked or pending.
- Preserve the upstream MIT notice and record the maintainer's MIT grant for new material within their licensing rights. Publication is a separate decision.

Offline commands neither query APIs nor inspect keys. `search --online` sends the chosen public query and limit to one named provider via a fixed HTTPS endpoint. `doi --online` sends a public DOI to Crossref. To opt into sending an existing key only to its provider, pass `--use-env-key` for OpenAlex (`OPENALEX_API_KEY`) or Semantic Scholar (`SEMANTIC_SCHOLAR_API_KEY`). Keys are used as request headers and omitted from saved request provenance and errors. The CLI uses direct connections and blocks redirects. Keep queries, local collection keys, batches and exports out of shared logs and synced folders when they contain private information.

Each search fetches a single page. The CLI records HTTP failures, including rate limits (429), without automatic retries. Candidates are deduplicated within a batch. The offline `candidates <topic> <batch> ...` command groups up to 20 completed batches by normalized DOI, or by normalized title for DOI-less rows. It retains provider, external ID, batch, row and timestamp for each matching candidate. Use these references for manual selection and independent identity review. The Semantic Scholar citation command creates separate candidate batches. Automatic claim verification and full-text retrieval remain outside scope. Check the reported total alongside retained candidates because records with missing bibliographic metadata may be skipped. Zotero totals count the returned page before filtering. Provider and GUI behavior requires live verification with appropriate authorization. See [Crossref](https://www.crossref.org/documentation/retrieve-metadata/rest-api/), [OpenAlex API](https://help.openalex.org/api/), [OpenAlex keys](https://help.openalex.org/api/authentication/), and [Semantic Scholar Academic Graph](https://api.semanticscholar.org/api-docs/graphs).

Store a vault as its own folder and open it locally. Export uses a new directory and exclusive note creation, and refuses existing symlinks and Windows reparse points along the output path or hardlinked record inputs. The path checks assume a trusted local workspace without simultaneous adversarial directory changes. If an export is interrupted, only treat it as complete once the command succeeds. Review Obsidian sync and plugins before opening a sensitive vault. See [Obsidian data storage](https://obsidian.md/help/data-storage) and [internal links](https://obsidian.md/help/links).

## Historical results / 历史结果

These entries describe successive snapshots. The independent V1.1 review applies to its reviewed snapshot. Final review needs an exact matching artifact hash for package claims and separate evidence for the source inventory, tests and docs.

以下记录对应按先后顺序排列的快照。V1.1 独立评审适用于当时审查的快照。终审中的打包结论须对应完全一致的产物哈希，源码清单、测试和文档须有各自的核验记录。

| Snapshot / 快照 | Tests per interpreter / 每个解释器的测试数 | Historical zipapp SHA-256 / 历史打包哈希 |
| --- | --- | --- |
| V1.1 verification / V1.1 验收 (3.11.15, 3.12.13, 3.13.14) | 32, 31 passed / 31 通过 | Unrecorded / 未记录 |
| V1.2 candidate / V1.2 候选版 (3.11.15, 3.12.13, 3.14.4) | 37, 36 passed / 36 通过 | `63848e0cb30fac3c346943d195bef93bb761ec6de13a6b8b531718dfb3f03225` |
| V1.2 reviewer follow-up / V1.2 评审修复 (3.11.15, 3.12.13, 3.14.4) | 42, 41 passed / 41 通过 | `a862d70eb70f5ab78d3c5e921a33698b9fc065cd24aec138bad9dfdb1216d84d` |
| V1.2 local packaging and validation / V1.2 本地打包与校验 (3.11.15, 3.12.13, 3.14.4) | 44, 43 passed / 43 通过 | `9822e8f1e0744dd8b447ad30d03beceb84e18c2477bb65f67c72595cb1167a6f` |

Each historical Windows run skipped one real directory-symlink test due to account permissions. The V1.1 independent review used Python 3.12.13, reported test exit 0, and examined a 23-path index and a 30-path worktree. The V1.2 follow-up covered direct child questions, DOI-less candidate deduplication and bibliographic-only selection. The 44-test snapshot also covered malformed nested metadata, strict citation pagination and deterministic ZIP metadata.

每次历史 Windows 运行均因账户权限跳过一项真实目录符号链接测试。V1.1 独立评审使用 Python 3.12.13，测试退出码为 0，审查范围为 23 个索引路径和 30 个工作区路径。V1.2 评审修复覆盖直接子问题、无 DOI 候选去重以及仅写入书目字段的筛选。44 项测试的快照还覆盖异常嵌套元数据、严格引文分页校验和确定性 ZIP 元数据。

On 2026-11-30, an unkeyed public DOI smoke (`10.1038/323533a0`, limit 5) accepted five forward rows at 09:24:51 UTC. Backward validation failed and the raw body was discarded. A follow-up returned HTTP 429 forward and failed backward validation on the expected first-page offset. At 10:06 UTC a further forward request returned HTTP 429 without Retry-After and the round ended before any backward request.

2026-11-30，以公开 DOI `10.1038/323533a0`、limit 5 进行无密钥实测。09:24:51 UTC 的前向请求成功接收 5 条记录，后向响应校验失败，原始正文已丢弃。后续一次前向请求返回 HTTP 429，后向响应因缺少预期的首页偏移量未通过校验。10:06 UTC 再次发出的前向请求返回 HTTP 429，且无 Retry-After，本轮未发出后向请求。

## Prior candidate verification / 先前候选版验收 (2026-12-01)

- Windows CPython 3.11.15, 3.12.13, 3.13.14 and 3.14.4 each ran `python -X utf8 -B harness.py check` with 46 tests, 45 passes and one real directory-symlink skip due to account permissions. Source doctor and incomplete demo exited 0 and 3. Synthetic `examples/review_demo.py` verified repeated byte-identical zipapps, packaged help/doctor/demo exits 0/0/3, five dashboard targets and four linked Markdown notes. Each run produced zipapp SHA-256 `2adfda4a4b1b4845046e7ec5af3f5c17b3530dfc904123446c88579e4c0dd4e2`.
- Windows CPython 3.11.15、3.12.13、3.13.14 和 3.14.4 分别运行 `python -X utf8 -B harness.py check`，均为 46 项、45 项通过，因账户权限跳过一项真实目录符号链接测试。源码诊断及未完成演示的退出码为 0 和 3。合成验收 `examples/review_demo.py` 验证了重复打包字节一致，打包版帮助、诊断及演示的退出码为 0、0、3，另有 5 个仪表盘目标和 4 个带链接的 Markdown 笔记。各次运行的 zipapp SHA-256 均为 `2adfda4a4b1b4845046e7ec5af3f5c17b3530dfc904123446c88579e4c0dd4e2`。

- `test_each_opposing_paper_requires_resolution` covers two leaf questions and mixed counter and boundary evidence. It checks deduplication across claims and locators for the same paper, duplicate resolutions that cannot substitute for a missing citekey, wrong-question and wrong-citekey resolutions, a conflicting `none` result, and the dashboard and report outcomes. Every distinct anchored opposing citekey needs a valid completed resolution per leaf. Claim and locator interpretation requires human review. [Research workflow](../workflows/research.md)
- `test_each_opposing_paper_requires_resolution` 覆盖两个叶问题及反例与边界证据混合的场景，验证同一论文的多条主张及定位按论文去重，重复处置不能补足缺失的 citekey，并检查问题或 citekey 错配、冲突的 `none` 结果，以及仪表盘与报告输出。每个叶问题下，每个有原文定位的反向证据 citekey 均须有有效、已完成的处置记录。主张和定位仍须人工核查。[研究流程](../workflows/research.md)

- The supplied sanitized backward HTTP 200 probe reports `offset: 0`, `next: 1` and a one-entry `data` list with a `citedPaper` object. An offline regression reconstructs the shape with synthetic values and checks that the current CLI accepts the page in one mocked request and retains the candidate metadata. Missing offsets and contradictory continuation still fail. The earlier failure remains unexplained. HTTP 429, authentication and network failures block live validation. No new provider request was made for this run. [Academic Graph API](https://api.semanticscholar.org/api-docs/graphs)
- 提供的脱敏后向 HTTP 200 探测报告包含 `offset: 0`、`next: 1` 和仅含一个条目的 `data` 列表，条目含 `citedPaper` 对象。离线回归用合成值重建该结构，验证当前 CLI 通过一次模拟请求接收该页并保留候选元数据。缺少偏移量或后续页位置矛盾仍会失败。早先的失败原因仍未确定。HTTP 429、鉴权失败和网络故障均会阻塞实时验证。本轮未发起新的服务商请求。[Academic Graph API](https://api.semanticscholar.org/api-docs/graphs)

- The prior candidate had 37 source paths and an incomplete 23-path Git index. The current [release allowlist](release-allowlist.txt) adds one bug report template for 38 paths. `LICENSE` and `NOTICE.md` retain upstream MIT attribution. The zipapp hash covers the entries in `build_zipapp.py` and its generated entry point.
- 先前候选版含 37 个源码路径，当时 Git 索引仅含 23 个路径。当前[发布清单](release-allowlist.txt)新增一个缺陷报告模板，共 38 个路径。zipapp 哈希覆盖打包脚本列明的条目及生成的入口。

## Prior verification of the release materials / 先前发布材料验收 (2026-12-01)

The 38-path allowlist matched the local union of tracked and non-ignored untracked files. File hashes confirmed that the CLI, tests, dashboard sample, licensing and attribution files retained their starting contents.

On Windows, CPython 3.11.15, 3.12.13 and 3.13.14 each completed the offline suite with exit 0 and 45 passes out of 46 tests. Each skipped the real directory-symlink test because the account could not create one. Source doctor and synthetic demo exited 0 and 3. Each isolated source copy also ran `examples/review_demo.py` successfully, confirming byte-identical zipapp builds and packaged help, doctor and demo exits of 0, 0 and 3. The temporary zipapp SHA-256 was `c89af0847748c5321471f907ca9b300d6c8ba0b4d220cc855820a933e3290559` on all three interpreters. This run provides no hosted-platform, Python 3.14, live API or GUI evidence.

本轮在 Windows 的 CPython 3.11.15、3.12.13 和 3.13.14 上运行离线套件，每次均为 45 项通过、1 项因账户权限跳过目录符号链接测试。源码诊断退出 0，合成演示退出 3。隔离副本重复打包字节一致，打包版帮助、诊断和演示分别退出 0、0、3。本轮未验证 Python 3.14、托管 CI、实时 API 或客户端界面。

## Final repair verification / 本次修订验收 (2026-12-01)

The 38-path allowlist matched the local tracked and non-ignored untracked paths. In an isolated copy, Windows CPython 3.11.15, 3.12.13, 3.13.14 and 3.14.4 each ran the offline suite with exit 0, 45 passes and one directory-symlink skip due to account permissions. Source doctor/demo returned 0/3. Every interpreter produced byte-identical repeated zipapp builds and packaged help/doctor/demo exits of 0/0/3. The zipapp SHA-256 was `c89af0847748c5321471f907ca9b300d6c8ba0b4d220cc855820a933e3290559`. Hosted CI, live provider calls and GUI checks remain pending.

The frozen security disclosure test asserts two draft-status phrases in SECURITY.md. Removing them caused two subtest failures. The draft retains those phrases in a status note pending maintainer verification and authorization to update the assertion.

## Pending release gates / 待完成的发布门禁

The following checklist applies to each public Community prerelease. Consult the GitHub Actions and release pages for the exact tagged revision and attachment evidence.

- [ ] Compare the intended Git tree (`git ls-tree -r --name-only <candidate-ref>`) with the [exact 38-path allowlist](release-allowlist.txt). Exclude generated outputs, private data and credentials. Record independent final review against the exact candidate revision and any artifact SHA-256.
- [x] Maintainer approved MIT for newly authored Community material within their licensing rights on 2026-12-03. Preserve upstream copyright and MIT notice. [Attribution](../NOTICE.md)
- [ ] At the authorized public-visibility transition, before publishing the release, the maintainer must enable **Private vulnerability reporting** under **Settings → Advanced Security** in the Community repository and verify that a reporter can see **Report a vulnerability** on its **Advisories** page. The public security policy gives the private-reporting instructions and an explicit safe fallback if unavailable. The disclosure test checks those instructions rather than a transient draft status. [GitHub configuration instructions](https://docs.github.com/en/code-security/how-tos/report-and-fix-vulnerabilities/configure-vulnerability-reporting/configure-for-a-repository) · [Security policy](../SECURITY.md)
- [ ] Record actual GitHub Actions results for all 12 jobs on the current reviewed revision. Prior revisions fd7d255c71426a63da7e95a23c30121c4fed7110 and cb09aca7eddc64365164e79ac52fdbef08b7573b passed all 12 jobs on 2026-12-03 (runs 47038964888 and 47040022281); do not reuse those results for a new revision. The configured Windows, Linux and macOS matrix covers Python 3.11, 3.12, 3.13 and 3.14. Each job runs the offline suite, builds twice for a byte comparison, and checks packaged help, doctor and demo.
- [ ] Verify live providers with authorization, including Semantic Scholar citations and references, an isolated synthetic Zotero collection read, and Obsidian GUI rendering of the synthetic vault. List any pending checks in the prerelease description. On 2026-12-03 Crossref DOI/search and OpenAlex search succeeded on unchanged functional code. Semantic Scholar forward lookup returned HTTP 429; further requests were stopped. The prior backward response shape and unreachable Zotero TCP probe provide limited evidence. Remaining live integration limits are disclosed for the release candidate; they must not be described as verified.
- [ ] After the maintainer authorizes publication, target the reviewed Community revision with tag `v1.2.0-rc.1`, use the [release notes](../CHANGELOG.md), and mark the GitHub release as a prerelease. Verify the tag target, asset scope and SHA-256 for any orchestration-built attachments, and the release page's prerelease state.

公开前由维护者核对社区版源码清单与独立终审记录，核对 2026-12-03 已批准的新增内容 MIT 授权，启用并验证 GitHub 私密漏洞报告，记录 12 个托管 CI 任务的实际结果。实时服务商、隔离 Zotero 合成集合及 Obsidian 界面渲染待独立验证。获准后，将经审核的修订标记为 `v1.2.0-rc.1`，核对附件范围及哈希，并确认 GitHub 页面标记为预发布。
