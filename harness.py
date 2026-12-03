"""Research Harness Community. Python 3.11+, standard library only."""
from __future__ import annotations

import argparse
import json
import os
import re
import socket
import stat
import sys
import tempfile
import unittest
from datetime import datetime, timezone
from pathlib import Path
from urllib.parse import quote, urlsplit
from urllib.request import HTTPRedirectHandler, ProxyHandler, build_opener
from uuid import uuid4

from integrations import (
    CROSSREF as API, PROVIDERS, VERSION, bounded_query, crossref_item, crossref_message,
    CITATIONS, citation_provider, citation_seed, doi_syntax, fetch_json, normalize_doi, zotero_endpoint, zotero_rows,
)
from dashboard import render_dashboard
from vault import literal, render

# A packaged zipapp stores __file__ inside its archive. Its topics live beside it.
_module_root = Path(__file__).resolve().parent
ROOT = _module_root if _module_root.is_dir() else _module_root.parent
LEAF = r"Q[1-9]\d*\.[1-9]\d*\.[a-z]+"
MAP = {
    "support": "supports",
    "counter": "contradicts",
    "boundary": "qualifies",
    "comparison": "context",
}


def timestamp():
    return datetime.now(timezone.utc).isoformat()


def slug(value):
    if not re.fullmatch(r"[A-Za-z0-9][A-Za-z0-9_-]{0,63}", value):
        raise ValueError("标识仅允许 1–64 位 ASCII 字母、数字、下划线、短横线")
    if re.fullmatch(r"CON|PRN|AUX|NUL|COM[0-9]|LPT[0-9]", value, re.I):
        raise ValueError("Windows 保留名称")
    return value


def guarded(path):
    relative = path.relative_to(ROOT)
    if not relative.parts or relative.parts[0] != "topics":
        raise ValueError("操作仅限 topics")
    for index, part in enumerate(relative.parts):
        slug(part if index < len(relative.parts) - 1 else part.split(".", 1)[0])
        if not re.fullmatch(r"[A-Za-z0-9][A-Za-z0-9_.-]*", part) or part.endswith(".") or ".." in part:
            raise ValueError("不安全的文件名")
    current = ROOT
    for part in relative.parts:
        current /= part
        try:
            info = current.lstat()
        except FileNotFoundError:
            continue
        if stat.S_ISLNK(info.st_mode) or (
            getattr(info, "st_file_attributes", 0) & stat.FILE_ATTRIBUTE_REPARSE_POINT
        ):
            raise ValueError("拒绝符号链接或重解析点")
        if stat.S_ISREG(info.st_mode) and info.st_nlink != 1:
            raise ValueError("Hardlinked topic files are not permitted.")
    if path.resolve() != ROOT / relative:
        raise ValueError("路径越界")
    return path


def write(path, content):
    guarded(path)
    temp_path = None
    try:
        with tempfile.NamedTemporaryFile(
            mode="w", encoding="utf-8", newline="\n", dir=path.parent,
            prefix="rh-", suffix=".tmp", delete=False
        ) as handle:
            temp_path = Path(handle.name)
            handle.write(content)
            handle.flush()
            os.fsync(handle.fileno())
        guarded(path)
        os.replace(temp_path, path)
    finally:
        if temp_path is not None:
            temp_path.unlink(missing_ok=True)


def atomic(path, obj):
    write(path, json.dumps(obj, ensure_ascii=False, indent=2) + "\n")


def read(topic, filename):
    path = guarded(topic / filename)
    if not path.is_file() or path.stat().st_nlink != 1:
        raise ValueError("输入须为课题目录内的普通文件，禁止硬链接")
    return json.loads(path.read_text(encoding="utf-8-sig"))


def init(name, title):
    path = guarded(ROOT / "topics" / slug(name))
    path.parent.mkdir(exist_ok=True)
    path.mkdir()
    atomic(path / "records.json", initial_state(title))
    write(path / "strategy.md", """# 检索策略

- 综述定位与数据库：
- 三级问题 ID、中文术语、英文术语、同义词：
- 可公开的主查询与反证查询：
- 年份、语言、纳入及排除标准：
- 已执行批次与人工筛选理由：
- 未覆盖数据库、引文追踪、停止条件：
""")
    return path


def initial_state(title):
    return {
        "title": title, "zotero_status": "not_checked",
        "questions": [{"id": "Q1", "text": ""}, {"id": "Q1.1", "text": ""},
                      {"id": "Q1.1.a", "text": "", "acceptance": ""}],
        "selected": {}, "evidence": [], "counter": [], "gaps": [], "reproduction": [],
    }


def unique(rows):
    dois = set()
    ids = set()
    titles_without_dois = set()
    result = []
    for row in rows:
        doi = normalize_doi(row.get("doi", ""))
        provider_id = row.get("provider_id")
        source_id = (row.get("candidate_provider", ""), provider_id)
        title = " ".join(row["title"].casefold().split())
        if ((doi and doi in dois) or (provider_id and source_id in ids)
                or (not doi and title in titles_without_dois)):
            continue
        if doi:
            dois.add(doi)
        if provider_id:
            ids.add(source_id)
        if not doi:
            titles_without_dois.add(title)
        result.append(row)
    return result


class NoRedirect(HTTPRedirectHandler):
    def redirect_request(self, req, fp, code, msg, headers, newurl):
        return None


def open_http(request):
    return build_opener(ProxyHandler({}), NoRedirect()).open(request, timeout=10)


def save_batch(topic, prefix, label, endpoint, query, limit, lookup, **context):
    at = timestamp()
    try:
        total, rows = lookup()
    except ConnectionError as exc:
        filename = f"failure-{prefix}-{uuid4().hex}.json"
        atomic(topic / filename, {
            "status": "failed", "provider": label, "endpoint": endpoint,
            "at": at, "limit": limit, "error": str(exc), **context,
        })
        print(f"Lookup failed | {filename}", file=sys.stderr)
        raise
    filename = f"{prefix}-{uuid4().hex}.json"
    candidates = unique(rows)
    atomic(topic / filename, {
        "status": "completed", "provider": label, "endpoint": endpoint,
        "at": at, "query": query, "limit": limit, "total_reported": total,
        "candidates": candidates, **context,
    })
    print(f"{filename} | {label}: {len(candidates)} candidates ({total} reported) at {at}")


def search(topic, query, limit, purpose, provider="crossref", use_env_key=False):
    bounded_query(query, limit)
    source = PROVIDERS[provider]
    save_batch(topic, "search", source.label, source.endpoint, query, limit,
               lambda: source.search(open_http, query, limit, use_env_key), purpose=purpose)


def discover_citations(topic, seed, direction, limit, use_env_key):
    seed = citation_seed(seed, limit)
    directions = CITATIONS if direction == "both" else (direction,)
    run = uuid4().hex
    failed = False
    for side in directions:
        provider = citation_provider(seed, side)
        try:
            save_batch(topic, "citation", provider.label, provider.endpoint, seed, limit,
                       lambda: provider.search(open_http, seed, limit, use_env_key),
                       run=run, seed=seed, direction=side, count_scope="returned_page")
        except ConnectionError as exc:
            print(f"{side}: {exc}", file=sys.stderr)
            failed = True
    return 2 if failed else 0


def integration_status(probe):
    if probe:
        try:
            with socket.create_connection(("127.0.0.1", 23119), timeout=2):
                print("Zotero TCP 127.0.0.1:23119: reachable")
        except OSError:
            print("Zotero TCP 127.0.0.1:23119: unreachable")
    else:
        print("Zotero TCP: unprobed")
    print("Zotero items: PENDING_ISOLATED_COLLECTION")
    print("Obsidian: PENDING_MANUAL_GUI_VERIFICATION")


def local_search(topic, collection, query, limit, start=0):
    bounded_query(query, limit)
    endpoint = zotero_endpoint(collection)
    save_batch(topic, "zotero", "Zotero", endpoint, query, limit,
               lambda: zotero_rows(open_http, endpoint, query, limit, start),
               count_scope="returned_page", collection=collection, start=start)


def candidate_batch(topic, filename):
    if not re.fullmatch(r"(?:search|zotero|citation)-[A-Za-z0-9-]+\.json", filename):
        raise ValueError("Invalid candidate batch filename.")
    batch = read(topic, filename)
    if not isinstance(batch, dict):
        raise ValueError("Invalid candidate batch.")
    if batch.get("status") != "completed":
        raise ValueError("Only completed candidate batches can be used.")
    rows = batch.get("candidates")
    if not isinstance(rows, list) or len(rows) > 50:
        raise ValueError("Invalid candidate batch.")
    provider = batch.get("provider")
    if provider is not None and not isinstance(provider, str):
        raise ValueError("Invalid candidate batch provider.")
    candidates = []
    for index, row in enumerate(rows, 1):
        if not isinstance(row, dict) or not present(row, "title"):
            raise ValueError(f"Invalid candidate at row {index}: expected an object with a title.")
        authors, year, issued = (row.get(field) for field in ("authors", "year", "issued"))
        if (authors is not None and (not isinstance(authors, list)
                                     or any(not isinstance(author, str) for author in authors))
                or year is not None and (type(year) is not int or not 1 <= year <= 9999)
                or issued is not None and (not isinstance(issued, list) or any(
                    not isinstance(parts, list) or any(type(part) is not int for part in parts)
                    for parts in issued
                ))):
            raise ValueError(f"Invalid candidate at row {index}: malformed bibliographic metadata.")
        metadata = {field: row[field] for field in ("title", "authors", "year", "issued")
                    if field in row}
        for field in ("doi", "provider_id", "url"):
            value = row.get(field)
            if value is not None and not isinstance(value, str):
                raise ValueError(f"Invalid candidate at row {index}: {field} must be a string or null.")
            metadata[field] = value or ""
        candidates.append(metadata)
    return {**batch, "provider": provider or ""}, candidates


def merged_candidates(topic, filenames):
    if not 1 <= len(filenames) <= 20 or len(set(filenames)) != len(filenames):
        raise ValueError("Specify 1–20 distinct completed candidate batches.")
    merged = {}
    for filename in filenames:
        batch, rows = candidate_batch(topic, filename)
        for index, row in enumerate(rows, 1):
            doi = normalize_doi(row.get("doi", ""))
            key = ("doi", doi) if doi else ("title", " ".join(row["title"].casefold().split()))
            entry = merged.setdefault(key, {**row, "doi": doi, "provenance": []})
            entry["provenance"].append({
                "provider": batch.get("provider"), "external_id": row.get("provider_id"),
                "batch": filename, "index": index, "at": batch.get("at"),
                **{field: batch[field] for field in ("seed", "direction", "run") if field in batch},
            })
    return list(merged.values())


def select(topic, filename, index, citekey, person, reason):
    if index < 1:
        raise ValueError("候选行号无效")
    if not person.strip() or not reason.strip():
        raise ValueError("需要实际人工确认者及筛选理由")
    slug(citekey)
    batch, rows = candidate_batch(topic, filename)
    if index > len(rows):
        raise ValueError("Candidate row is outside the batch.")
    candidate = rows[index - 1]
    lock = guarded(topic / "records.lock")
    lock.open("x", encoding="utf-8").close()
    try:
        state = read(topic, "records.json")
        selected = state["selected"]
        record = {
            **candidate, "publication_url": candidate.get("url", ""),
            "candidate_provider": batch.get("provider", ""),
            "candidate_source": f"{filename}#{index}", "confirmed_at": timestamp(),
            "confirmation": person, "reason": reason,
        }
        pool = [*selected.values(), record]
        if (any(key.casefold() == citekey.casefold() for key in selected)
                or len(unique(pool)) != len(pool)):
            raise ValueError("Duplicate CiteKey or candidate")
        selected[citekey] = record
        atomic(topic / "records.json", state)
    finally:
        lock.unlink(missing_ok=True)


def present(row, *fields):
    return all(isinstance(row.get(field), str) and row[field].strip() for field in fields)


def https_url(value):
    if not value.isprintable() or any(char.isspace() for char in value):
        return False
    try:
        url = urlsplit(value)
        url.port
    except ValueError:
        return False
    return url.scheme == "https" and bool(url.hostname) and not url.username and not url.password


def zotero_prechecked(state):
    return (state.get("zotero_status") in ("unavailable", "checked")
            and present(state, "zotero_note"))


def check(state, coverage=None):
    issues = []
    if not isinstance(state, dict):
        return ["records.json must contain an object"]
    for section in ("questions", "evidence", "counter", "gaps", "reproduction"):
        rows = state.get(section)
        if not isinstance(rows, list) or any(not isinstance(row, dict) for row in rows):
            issues.append(f"{section}: expected a list of objects")
    selected = state.get("selected")
    if not isinstance(selected, dict) or any(not isinstance(row, dict) for row in selected.values()):
        issues.append("selected: expected an object of paper records")
    if issues:
        return issues
    if not zotero_prechecked(state):
        issues.append("缺少 Zotero 只读预检状态及记录")
    questions = {}
    for row in state["questions"]:
        key = row.get("id")
        if not isinstance(key, str):
            issues.append("questions: each question needs a string id")
            continue
        if key in questions or not re.fullmatch(rf"Q[1-9]\d*(?:\.[1-9]\d*)?|{LEAF}", key):
            issues.append(f"问题 ID 重复或无效：{key}")
        questions[key] = row
        if not present(row, "text"):
            issues.append(f"{key} 缺少问题描述")
    for key in questions:
        if "." in key and key.rsplit(".", 1)[0] not in questions:
            issues.append(f"{key} 缺少父节点")
    leaves = {key for key in questions if re.fullmatch(LEAF, key)}
    if not leaves:
        issues.append("缺少三级问题")
    parents = {key.rsplit(".", 1)[0] for key in questions if "." in key}
    for key in sorted(questions.keys() - leaves - parents):
        issues.append(f"{key} 缺少下一级问题")
    selected = state["selected"]
    comparable = [row for row in selected.values() if present(row, "title")
                  and isinstance(row.get("doi", ""), str)
                  and isinstance(row.get("provider_id", ""), str)
                  and isinstance(row.get("candidate_provider", ""), str)]
    if len(comparable) != len(selected):
        issues.append("selected: invalid candidate metadata")
    if len(unique(comparable)) != len(comparable):
        issues.append("精读池含重复 DOI 或无 DOI 的同标题记录")
    verified = set()
    for key, row in selected.items():
        if not present(row, "title", "confirmation", "reason", "publication_url") or not https_url(
            row["publication_url"]
        ):
            issues.append(f"{key} 精读池缺少人工筛选或出版链接")
        if row.get("doi") and (not isinstance(row["doi"], str)
                               or not doi_syntax(normalize_doi(row["doi"]))):
            issues.append(f"{key} DOI 格式需复核")
        identity = row.get("identity", {})
        if (isinstance(identity, dict) and identity.get("status") == "confirmed"
                and present(identity, "source", "reviewer", "checked_at", "matched_fields")
                and https_url(identity["source"])):
            verified.add(key)
        else:
            issues.append(f"{key} 缺少独立的文献身份核验记录")
    claims = {}
    for key in sorted(leaves):
        if "claims" not in questions[key]:
            continue
        declared = questions[key]["claims"]
        if (not isinstance(declared, list) or not declared
                or any(not isinstance(claim, str) or not claim.strip() for claim in declared)
                or len(set(declared)) != len(declared)):
            issues.append(f"{key}: claims must be a nonempty list of distinct strings")
            continue
        claims[key] = set(declared)
    anchored = {}
    for index, row in enumerate(state["evidence"], 1):
        valid = (present(row, "question", "citekey", "stance")
                 and row["question"] in leaves and row["citekey"] in verified
                 and present(row, "claim", "locator", "excerpt", "dataset", "method",
                             "finding", "limitation", "source", "reviewer")
                 and (row["question"] not in claims or row["claim"] in claims[row["question"]])
                 and row.get("existence") == "confirmed"
                 and row.get("stance") in MAP
                 and row.get("support") == MAP[row["stance"]])
        if valid:
            anchored.setdefault(row["question"], []).append(row)
        else:
            issues.append(f"证据行 {index} 缺少文献身份、精读关联、原文定位或一致的人工判定")
    opposing_citekeys = {
        key: {row["citekey"] for row in rows if row["stance"] in {"counter", "boundary"}}
        for key, rows in anchored.items()
    }
    resolved_citekeys = {}
    reviewed_none = set()
    for index, row in enumerate(state["counter"], 1):
        key = row.get("question")
        outcome = row.get("outcome")
        valid = (isinstance(key, str) and key in leaves and row.get("search_status") == "completed"
                 and present(row, "query", "scope", "source", "reviewer", "checked_at"))
        if not valid:
            issues.append(f"counter {index}: invalid or incomplete counter-evidence search")
            continue
        if outcome == "found":
            valid = (present(row, "resolution", "citekey")
                     and row["citekey"] in opposing_citekeys.get(key, set())
            )
            if valid:
                resolved_citekeys.setdefault(key, set()).add(row["citekey"])
        elif outcome == "none":
            valid = not opposing_citekeys.get(key)
            if valid:
                reviewed_none.add(key)
        else:
            valid = False
        if not valid:
            issues.append(f"反证记录 {index} 需核实查询、范围、出处及冲突处理")
    for key in sorted(leaves):
        if not present(questions[key], "acceptance"):
            issues.append(f"{key} 缺少三级验收条件")
        supported_claims = {row["claim"] for row in anchored.get(key, [])
                            if row["stance"] == "support"}
        if not supported_claims:
            issues.append(f"{key} 缺少经人工复核的原文证据")
        uncovered = claims.get(key, set()) - supported_claims
        opposition = opposing_citekeys.get(key, set())
        unresolved = opposition - resolved_citekeys.get(key, set())
        counter_reviewed = not unresolved if opposition else key in reviewed_none
        if coverage is not None:
            coverage[key] = {
                "verified": bool(supported_claims) and not uncovered,
                "counter_reviewed": counter_reviewed,
                "counter_found": bool(opposition),
            }
        if uncovered:
            issues.append(f"{key}: declared claims without eligible evidence")
        for citekey in sorted(unresolved):
            issues.append(f"{key}: missing counter resolution for {citekey}")
        if not opposition and not counter_reviewed:
            issues.append(f"{key} 缺少有效反证记录")
    for section, fields in (
        ("gaps", ("observation", "boundary", "next_test", "source")),
        ("reproduction", ("inputs", "procedure", "baseline", "success", "status")),
    ):
        for index, row in enumerate(state[section], 1):
            if not present(row, "question", *fields) or row["question"] not in leaves:
                issues.append(f"{section} 行 {index} 缺少有效问题关联或记录字段")
    return issues


def report(topic):
    state = read(topic, "records.json")
    issues = check(state)
    lines = ["# 科研工作台验收报告", "", f"生成时间 {timestamp()}",
             "", "门禁待完成" if issues else "记录门禁通过（人工声明与结构一致）",
             "", "门禁仅核对结构与人工确认记录。原文语义、科学结论与检索完整性需人工复核。",
             "", "## 待完成项", ""]
    lines.append(literal(issues) if issues else "- 无")
    lines.append("")
    for key in ("zotero_status", "zotero_note", "questions", "selected", "evidence", "counter", "gaps", "reproduction"):
        lines.extend(["", f"## {key}", "", literal(state.get(key) if isinstance(state, dict) else None)])
    write(topic / "report.md", "\n".join(lines) + "\n")
    return not issues


def export(topic, state):
    notes = render(state, check(state))
    version = datetime.now(timezone.utc).strftime("%Y%m%dT%H%M%SZ")
    vault = guarded(topic / f"vault-{version}-{uuid4().hex}")
    vault.mkdir()
    # The index is written last, so a partial export has no entry point.
    for name in sorted(notes, key=lambda name: name == "Index.md"):
        path = guarded(vault / name)
        with path.open("x", encoding="utf-8", newline="\n") as handle:
            handle.write(notes[name])
    return vault


def dashboard(topic, state):
    coverage = {}
    issues = check(state, coverage)
    batches = []
    for path in sorted(topic.iterdir()):
        if re.fullmatch(r"(?:failure-)?(?:search|zotero|citation)-[A-Za-z0-9-]+\.json", path.name):
            batches.append((path.name, read(topic, path.name)))
    output = guarded(topic / f"dashboard-{uuid4().hex}.html")
    content = render_dashboard(state, issues, coverage, batches)
    with output.open("x", encoding="utf-8", newline="\n") as handle:
        handle.write(content)
    return output


def demo(export_topic=None):
    state = initial_state("Synthetic comparison of two sorting routines")
    state.update(zotero_status="unavailable", zotero_note="Offline synthetic demo")
    for row, question in zip(state["questions"], (
        "How do sorting routines compare?",
        "How do they compare on nearly ordered inputs?",
        "Is the median comparison count lower for insertion sort?",
    )):
        row["text"] = question
    state["questions"][-1]["acceptance"] = "Inspect original-source evidence and counter-evidence."
    if export_topic:
        topic = init(export_topic, state["title"])
        atomic(topic / "records.json", state)
        print(f"{export(topic, state)}")
        print(f"{dashboard(topic, state)}")
    print("Synthetic demo, structural gate only")
    issues = check(state)
    for issue in issues:
        print(issue)
    return 3 if issues else 0


def parser():
    cli = argparse.ArgumentParser(
        description=__doc__,
        epilog="Start with demo, then init TOPIC TITLE. Use COMMAND --help for options. "
               "Exit 0: completed, 2: rejected or failed, 3: incomplete structural gate.",
    )
    cli.add_argument("--version", action="version", version=VERSION)
    commands = cli.add_subparsers(dest="command", required=True)
    commands.add_parser("check", help="运行离线验收测试")

    def topic_command(name, help=None):
        command = commands.add_parser(name, help=help)
        command.add_argument("topic")
        return command

    commands.add_parser("doctor", help="Report offline runtime and integration status")
    commands.add_parser("demo", help="Run a synthetic incomplete evidence example").add_argument(
        "--export-topic", metavar="NEW_TOPIC", help="Write synthetic records, vault and dashboard")
    commands.add_parser("integration-status", help="Report pending checks and optionally probe Zotero TCP").add_argument(
        "--probe-zotero", action="store_true", help="Connect to loopback without sending an HTTP request")
    topic_command("dashboard", "Export an offline topic dashboard")
    citation = topic_command("citations", "Discover forward citations and backward references")
    citation.add_argument("seed", help="Public DOI or Semantic Scholar paper ID")
    citation.add_argument("--direction", choices=[*CITATIONS, "both"], default="both")
    citation.add_argument("--limit", type=int, default=10, help="1-50 rows per direction")
    citation.add_argument("--use-env-key", action="store_true")
    citation.add_argument("--online", required=True, action="store_true",
                          help="Consent to send the public seed to Semantic Scholar")
    topic_command("status", "Evaluate the offline structural gate")
    topic_command("export", "Export an isolated Obsidian vault")
    topic_command("candidates").add_argument("batches", nargs="+")
    local = topic_command("zotero-search", "Read one page of an authorized Zotero collection")
    local.add_argument("collection")
    local.add_argument("query")
    local.add_argument("--limit", type=int, default=10)
    local.add_argument("--start", type=int, default=0, help="Manual page offset (0-10000)")
    local.add_argument("--local", action="store_true", required=True,
                       help="Consent to a bounded read of the specified local Zotero collection")
    topic_command("init").add_argument("title")
    topic_command("report")
    preflight = topic_command("zotero")
    preflight.add_argument("status", choices=["checked", "unavailable"])
    preflight.add_argument("--note", required=True)
    lookup = topic_command("search")
    lookup.add_argument("query")
    lookup.add_argument("--limit", type=int, default=10)
    lookup.add_argument("--purpose", choices=["discovery", "counter"], default="discovery")
    lookup.add_argument("--provider", choices=PROVIDERS, default="crossref")
    lookup.add_argument("--use-env-key", action="store_true")
    lookup.add_argument("--online", required=True, action="store_true",
                        help="Consent to send public terms to the selected provider")
    doi = commands.add_parser("doi")
    doi.add_argument("doi")
    doi.add_argument("--online", action="store_true", help="向 Crossref 发送公开 DOI")
    pick = topic_command("select")
    pick.add_argument("file")
    pick.add_argument("index", type=int)
    pick.add_argument("citekey")
    pick.add_argument("--reason", required=True)
    pick.add_argument("--confirmed-by", required=True)
    return cli


def main(argv=None):
    args = parser().parse_args(argv)
    try:
        if args.command == "doctor":
            print(f"Research Harness {VERSION} | Python {sys.version.split()[0]}")
            print("Standard library only. Network integrations and GUI unprobed.")
            topics = guarded(ROOT / "topics")
            if topics.is_dir():
                for path in sorted(topics.iterdir()):
                    if not re.fullmatch(r"[A-Za-z0-9][A-Za-z0-9_-]{0,63}", path.name):
                        continue
                    try:
                        lock = guarded(path / "records.lock")
                    except ValueError:
                        print(f"{path.name}: unsafe topic or lock path")
                        continue
                    if lock.exists():
                        print(f"{path.name}: records.lock present (active or interrupted writer)")
            return 0 if sys.version_info >= (3, 11) else 2
        if args.command == "demo":
            return demo(args.export_topic)
        if args.command == "integration-status":
            integration_status(args.probe_zotero)
            return 0
        if args.command == "check":
            if not (_module_root.is_dir() and (ROOT / "tests").is_dir()):
                print("Run check from the source distribution.", file=sys.stderr)
                return 2
            suite = unittest.defaultTestLoader.discover(str(ROOT / "tests"))
            return 0 if suite.countTestCases() and unittest.TextTestRunner(
                verbosity=2
            ).run(suite).wasSuccessful() else 2
        if args.command == "doi":
            doi = normalize_doi(args.doi)
            if not doi_syntax(doi):
                raise ValueError("DOI 格式检查未通过")
            if not args.online:
                print("DOI 格式通过；注册状态、文献身份、原文支持均未核实")
                return 0
            endpoint = API + "/" + quote(doi, safe="")
            payload = fetch_json(open_http, endpoint, "Crossref")
            try:
                item = crossref_item(crossref_message(payload))
            except (ValueError, KeyError, AttributeError, IndexError, TypeError):
                raise ConnectionError("Crossref invalid DOI response") from None
            if item["doi"] != doi or not item["title"].strip():
                raise ValueError("Crossref 回传 DOI 或标题无法匹配，注册记录未核实")
            print(json.dumps({"status": "crossref_record_found", "checked_at": timestamp(),
                              "endpoint": endpoint, **item}, ensure_ascii=False, indent=2))
            return 0
        if args.command == "init":
            print(init(args.topic, args.title))
            return 0
        topic = guarded(ROOT / "topics" / slug(args.topic))
        if args.command == "candidates":
            print(json.dumps(merged_candidates(topic, args.batches), ensure_ascii=True, indent=2))
            return 0
        if args.command == "status":
            issues = check(read(topic, "records.json"))
            print(f"Structural gate: {len(issues)} open checks")
            for issue in issues:
                print(issue)
            return 3 if issues else 0
        if args.command == "citations":
            if not zotero_prechecked(read(topic, "records.json")):
                raise ValueError("Record Zotero preflight before online discovery.")
            return discover_citations(topic, args.seed, args.direction, args.limit, args.use_env_key)
        if args.command == "dashboard":
            print(dashboard(topic, read(topic, "records.json")).name)
            return 0
        if args.command == "export":
            print(export(topic, read(topic, "records.json")).name)
            return 0
        if args.command == "zotero-search":
            read(topic, "records.json")
            try:
                local_search(topic, args.collection, args.query, args.limit, args.start)
            except ConnectionError:
                print("Review the collection manually or record Zotero unavailable; see docs/zotero.md.",
                      file=sys.stderr)
                raise
        elif args.command == "zotero":
            if not args.note.strip():
                raise ValueError("需要填写实际预检记录")
            lock = guarded(topic / "records.lock")
            lock.open("x", encoding="utf-8").close()
            try:
                state = read(topic, "records.json")
                state.update(zotero_status=args.status, zotero_note=args.note.strip())
                atomic(topic / "records.json", state)
            finally:
                lock.unlink(missing_ok=True)
        elif args.command == "search":
            if not zotero_prechecked(read(topic, "records.json")):
                raise ValueError("先记录 Zotero 只读检索或不可用的原因")
            search(topic, args.query, args.limit, args.purpose, args.provider, args.use_env_key)
        elif args.command == "select":
            select(topic, args.file, args.index, args.citekey, args.confirmed_by, args.reason)
        elif args.command == "report":
            passed = report(topic)
            print(f"{topic / 'report.md'} | " + ("记录门禁通过" if passed else "门禁待完成"))
            return 0 if passed else 3
        return 0
    except (OSError, ValueError, KeyError, IndexError, TypeError, AttributeError, RecursionError) as exc:
        print(f"错误：{exc}", file=sys.stderr)
        return 2


if __name__ == "__main__":
    sys.exit(main())
