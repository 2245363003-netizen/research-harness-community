# Research Harness 社区版

用于整理文献综述的本地命令行工具。用三级问题树管理候选、人工筛选、文献身份、原文证据、反证、缺口和复现记录。

[中文快速入门](docs/quickstart.md) · [English README](README.md) · [Zotero 操作](docs/zotero.md) · [发布说明](CHANGELOG.md#v120-rc1--community-prerelease)

## 离线试用

在解压后的源码目录运行以下命令。候选版面向 Python 3.11–3.14，仅使用标准库。已有 Python 即可试用，无需安装包、注册 API 账号或安装 Zotero、Obsidian。macOS 或 Linux 上可按环境把 `python` 换成 `python3`，Windows 上也可用 `py -3`。

```powershell
python -X utf8 -B harness.py doctor
python -X utf8 -B harness.py demo
```

`doctor` 预期退出 0。合成示例 `demo` 因缺少原文证据和反证，预期退出 3。[合成仪表盘](examples/synthetic-dashboard.html)展示了这一未完成状态。使用 `status <课题名>` 查看真实课题的缺项，使用 `python -X utf8 -B harness.py check` 运行源码离线测试。

## 功能边界和发布状态

结构门禁检查人工记录是否齐全且一致。候选筛选、文献身份、原文含义和检索覆盖仍由人复核。每次在线检索只取一页元数据，全文获取和自动主张验证不在功能范围内。

Crossref、OpenAlex 和 Semantic Scholar 只在明确同意后接收公开检索词。DOI 查询会把公开 DOI 发给 Crossref，引文和参考文献查询会把公开 DOI 或论文 ID 发给 Semantic Scholar。详见[安全与隐私披露](SECURITY.md)。Zotero 可限定集合和检索词进行本机只读查询，也可以人工核对。Markdown 导出在课题下创建独立的 Obsidian 兼容目录，无需安装客户端。课题文件由 Git 忽略。

既有上游 MIT 版权和许可声明保留在 [LICENSE](LICENSE) 中。社区版新增内容在贡献者有权授权的范围内采用 MIT 许可证。来源见 [NOTICE](NOTICE.md)。

GitHub `v1.2.0-rc.1` 是社区版候选版本，并非稳定版。[发布检查清单](docs/release.md)记录验证历史与局限。2026-12-03 的公开元数据小样本实测中 Crossref DOI/检索及 OpenAlex 检索通过，Semantic Scholar 遇到限流。隔离 Zotero 集合读取和 Obsidian 界面渲染尚未验证，仍可使用人工流程。另见[贡献指南](CONTRIBUTING.md)和[协作交接协议](docs/agent-protocols.md)。
