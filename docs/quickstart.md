# 快速使用

在项目根目录运行。下面的 DOI 与检索词只用作公开接口示例。真实课题先填写自己的问题与范围。

```powershell
python -B harness.py init my-topic "研究主题"
python -B harness.py zotero my-topic unavailable --note "尚未配置本地文献库"
python -B harness.py search my-topic "forecasting out of sample validation" --limit 10 --online
python -B harness.py search my-topic "forecasting cross dataset failure" --purpose counter --online
python -B harness.py doi 10.1038/nature14539
python -B harness.py doi 10.1038/nature14539 --online
python -B harness.py select my-topic search-实际文件名.json 1 MyCiteKey --reason "实际纳入理由" --confirmed-by "实际审阅人"
python -B harness.py report my-topic
python -B -m unittest discover -s tests -v
```

1. 编辑 `topics/my-topic/records.json` 的问题树。一级 Q1 定义研究维度，二级 Q1.1 给出可回答问题，三级 Q1.1.a 定义证据任务和 acceptance。每层写 text，编号遵循父子层次。用 `strategy.md` 记录双语术语、纳排、主查询、反证查询和检索边界。
2. 在 records.json 填 zotero_status（checked 或 unavailable）与 zotero_note，写清只读检查的范围或不可用原因。每次检索生成独立 `search-*.json`，含来源、时间、查询、用途与候选。经人工筛查后使用实际批次文件和从 1 开始的候选序号。候选入精读池和人工导入 Zotero 是两步。可人工登记来自已核实本地目录的 selected 记录，同时注明来源。每条需要 title、publication_url（HTTPS）、confirmation、reason，另记 DOI、版本、来源及日期。
3. `doi` 离线只检格式。在线返回 Crossref 注册元数据，人工对照标题、作者、年份及版本，再在 selected 条目的 identity 中填 status=confirmed、source（HTTPS 核验链接）、reviewer、checked_at、matched_fields。Crossref 无记录或请求失败需要进一步核查注册机构或出版方。页码和语义由人打开原文复核。PDF 阅读器序号与印刷页分别注明，网页可用具名章节与图表号。用精读技能生成独立笔记后，再把与问题相关的摘录写入矩阵。
4. 编辑记录前结束其他编辑会话和 select 命令。JSON 为原始记录，报告可以重生成。select 使用排他锁与原子替换。中断遗留 records.lock 时，确认所有 select 已退出后才可手动删除该文件。代码拒绝符号链接和重解析点，适用于可信的本地工作区；禁止同时重定向目录。
5. 报告退出码 0 表示记录门禁通过，2 表示参数、文件或网络错误，3 表示门禁待完成。查询失败不会生成空候选文件。一次检索取所选提供方的单页，批次间需人工综合。覆盖偏差、全文不可得与引用追踪缺口写入策略。

| 数组 | 字段 |
|---|---|
| evidence | question、citekey、claim、locator、excerpt、dataset、method、finding、limitation、source（身份出处、核验日期和所读原文版本）、reviewer、existence、support、stance |
| counter | question、query、scope、source（批次或本地检索记录）、reviewer、checked_at、search_status（completed 才通过）、outcome。found 时另填 citekey（指向同问题的反证或边界证据）与 resolution（适用边界或未解冲突） |
| gaps | question、observation、boundary、next_test、source。区分未检到、方法局限和待证的新颖性 |
| reproduction | question、inputs、procedure、baseline、success、status。写明版本、数据权限、随机种子、验收阈值与实际运行状态 |

证据存在字段用 confirmed 表示人工确认文献身份。支持方向用 support/supports、counter/contradicts、boundary/qualifies、comparison/context（前项为 stance，后项为 support）。待核实的记录可以保留，未完成的字段会阻止通过。对没有发现反证的有界检索填 outcome=none，并记录查询与范围。对已发现冲突填 found。报告通过仍需对照三级 acceptance 人工复审每条结论。

在线接口依据 [Crossref REST API](https://www.crossref.org/documentation/retrieve-metadata/rest-api) 与 [查询参数](https://github.com/CrossRef/rest-api-doc)。只发送明确选择的公开词或 DOI，CLI 没有 PDF 上传入口。

### 1.1.0 命令补充

`doctor` 离线显示运行环境，`status <课题>` 显示待完成检查数。执行 `demo` 会运行合成示例，预期退出码为 3，表示缺少原文证据与反证。执行 `export <课题>` 后，可在编辑器阅读新目录的 `Index.md`，或用 Obsidian 将该目录作为独立库打开。

`search` 默认使用 Crossref。加上 `--provider openalex` 或 `--provider semantic-scholar` 可切换提供方，每次最多检索一页，仍需 `--online`。本地查询和人工预检见 [Zotero 操作](zotero.md)。

三级问题可在 `records.json` 增加可选 `claims` 数组，列出待查的具体断言。启用后，证据的 `claim` 必须与声明文本一致，每项需要可通过门禁的非比较证据。未启用的既有记录沿用原按问题检查的规则。科学支持关系仍由审阅人核定。

## 新手演练

用 Python 3.11 或更新版本，在源码目录运行以下命令。为练习选一个尚未使用的课题名。

```sh
python -X utf8 -B harness.py demo --export-topic practice
python -X utf8 -B harness.py status practice
python -X utf8 -B harness.py dashboard practice
python -X utf8 -B harness.py integration-status
```

前两条命令预期退出 3，并列出原文证据及反证记录的缺口。打开生成的本地 HTML，
检查三级问题覆盖率为 0/1、候选数为 0、导航能跳转到对应区块。若人工核验 Obsidian，
将生成目录作为独立 vault 打开，从 Index 进入问题笔记并核对链接与嵌入。
有明确授权时才通过 Zotero Local API 读取隔离测试集合。

引文查询前，先如实登记 Zotero 预检。然后对获准发送的公开 DOI 执行
`citations TOPIC DOI --online --direction both --limit 5`。每个方向只查询一页，
单侧失败时退出 2，并保留另一侧成功的候选批次。用 `candidates TOPIC BATCH ...`
查看成功批次。筛选、身份核验、原文与反证复核由人工完成。参见[发布检查](release.md)。
