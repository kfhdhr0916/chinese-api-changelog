"""企业微信接口清单 —— 批量排查报告（CLI）。

给维护企业微信集成的开发者用：一次提交多条接口路径，拿到一份看得懂、能核对的中文 Markdown 报告。

设计要点：
- 复用 server/mcp_server.py 的 search_changes 查询逻辑（同一套路径映射 + 未命中诊断），
  本脚本不重复实现匹配规则。
- 输入文本文件每行一条路径；接受纯路径与完整 URL。处理时先剔除查询串/片段，
  access_token 等凭据不会进入报告、原始结果文件或日志。
- 三类结果清楚区分：查到变更 / 路径已识别但索引未收录变更 / 路径尚未映射。
- 报告开头如实写明数据覆盖时间与「最近一次成功核对官方来源的时间」（无核对记录则写未知）。

用法：
    python server/batch_report.py paths.txt -o report.md [--raw-out raw.json]

收到外部团队真实清单后的建议流程：
    1) 先跑一次并保留原始结果：python server/batch_report.py list.txt -o first.md --raw-out first_raw.json
    2) 针对「尚未映射」的路径补充 data/wecom/api_paths.json 映射
    3) 重跑并对比 first_raw.json，衡量当前版本实际覆盖率
"""
from __future__ import annotations

import argparse
import json
import pathlib
import sys
from collections import Counter
from datetime import datetime
from urllib.parse import urlsplit

ROOT = pathlib.Path(__file__).resolve().parents[1]
SERVER_DIR = ROOT / "server"
sys.path.insert(0, str(SERVER_DIR))

import mcp_server as ms  # noqa: E402

# 三类结果（与 search_changes 的 diagnosis.status 对齐）
STATUS_CHANGED = "changed"          # total_matches > 0
STATUS_NO_CHANGES = "no_changes"    # diagnosis.confirmed_interface_no_changes
STATUS_UNMAPPED = "unmapped"        # diagnosis.path_not_mapped / no_match

STATUS_LABEL = {
    STATUS_CHANGED: "查到变更",
    STATUS_NO_CHANGES: "路径已识别，但当前索引未收录变更",
    STATUS_UNMAPPED: "路径尚未映射",
}


def normalize_path(raw: str) -> str | None:
    """把一行输入规范化为 /cgi-bin/... 路径。

    - 空行、以 # 开头的注释行返回 None。
    - 无论纯路径还是完整 URL，先砍掉查询串(?)与片段(#)，防止 access_token 等凭据
      进入报告/原始结果/日志。
    - 兼容完整 URL、裸域名 URL、有无前导斜杠的 cgi-bin 路径。
    """
    s = (raw or "").strip()
    if not s or s.startswith("#"):
        return None
    # 先去查询串与片段——这是凭据防泄漏的关键一步
    s = s.split("#", 1)[0].split("?", 1)[0].strip()
    if not s:
        return None
    # 若含 /cgi-bin/，从该处截断（兼容完整 URL 与裸域名）
    idx = s.find("/cgi-bin/")
    if idx >= 0:
        s = s[idx:]
    elif "://" in s:
        s = urlsplit(s).path
    if not s:
        return None
    if not s.startswith("/"):
        s = "/" + s
    return s


def query_path(path: str) -> dict:
    """对单条规范化路径调用 search_changes，并归类为三种结果之一。"""
    raw = json.loads(ms.search_changes(query=path, platform="wecom", limit=100))
    diagnosis = raw.get("diagnosis") or {}
    if raw["total_matches"] > 0:
        status = STATUS_CHANGED
        api_title = next((c.get("api_title") for c in raw["results"] if c.get("api_title")), None)
    elif diagnosis.get("status") == "confirmed_interface_no_changes":
        status = STATUS_NO_CHANGES
        ifaces = diagnosis.get("interfaces") or []
        api_title = ifaces[0].get("title") if ifaces else None
    else:
        status = STATUS_UNMAPPED
        api_title = None
    return {
        "path": path,
        "status": status,
        "api_title": api_title,
        "total_matches": raw["total_matches"],
        "raw": raw,
    }


def _meta_lines(meta: dict) -> list[str]:
    """报告开头的「数据说明」——覆盖时间与核对时间如实陈述。"""
    start = meta.get("date_range_start") or "未知"
    end = meta.get("date_range_end") or "未知"
    fetched = meta.get("fetched_at") or "未知"
    generated = meta.get("generated_at") or "未知"
    return [
        "## 数据说明",
        "",
        f"- 数据覆盖时间：{start} ~ {end}（索引收录的变更日期范围）",
        f"- 数据抓取时间：{fetched}（官方 changelog 快照抓取时刻）",
        f"- 索引生成时间：{generated}",
        "- 最近一次成功核对官方来源的时间：**未知**。当前索引仅记录数据抓取与生成时刻，未记录独立的官方来源核对动作；下方每条结论均给出官方回链，供逐条人工核对。",
        f"- 数据来源：{meta.get('source_url') or '官方 changelog'}",
        "",
    ]


def build_report(records: list[dict], meta: dict) -> str:
    """把查询结果渲染为中文 Markdown 报告。"""
    lines: list[str] = []
    lines.append("# 企业微信接口清单排查报告")
    lines.append("")
    lines.append(
        "> 本报告由 `chinese-api-changelog` 批量查询生成，仅收录官方公开文档的索引与摘要，"
        "所有结论均给出官方回链供核对。"
    )
    lines.append("")
    lines.extend(_meta_lines(meta))

    counts = Counter(r["status"] for r in records)
    lines.append(
        f"本次共查询 **{len(records)}** 条接口："
        f"查到变更 {counts[STATUS_CHANGED]} 条 · "
        f"路径已识别但索引未收录 {counts[STATUS_NO_CHANGES]} 条 · "
        f"路径尚未映射 {counts[STATUS_UNMAPPED]} 条。"
    )
    lines.append("")
    lines.append("---")
    lines.append("")

    start = meta.get("date_range_start") or "未知"
    end = meta.get("date_range_end") or "未知"

    # 一、查到变更
    lines.append(f"## 一、{STATUS_LABEL[STATUS_CHANGED]}（{counts[STATUS_CHANGED]}）")
    lines.append("")
    changed = [r for r in records if r["status"] == STATUS_CHANGED]
    if not changed:
        lines.append("_（无）_")
        lines.append("")
    for i, r in enumerate(changed, 1):
        results = r["raw"]["results"]
        title = r["api_title"] or "（未识别接口名）"
        doc_url = next((c.get("doc_url") for c in results if c.get("doc_url")), None)
        lines.append(f"### 1.{i} `{r['path']}`")
        lines.append("")
        lines.append(f"- 识别接口名：{title}")
        if doc_url:
            lines.append(f"- 官方文档：{doc_url}")
        lines.append(f"- 已收录变更：{r['raw']['total_matches']} 条")
        lines.append("")
        lines.append("| 日期 | 变更类型 | 摘要 | 官方出处 |")
        lines.append("|------|----------|------|----------|")
        for c in results:
            summary = (c.get("summary") or "").replace("|", "\\|")
            ctype = c.get("change_type") or "—"
            src = c.get("source_url") or ""
            lines.append(f"| {c.get('date')} | {ctype} | {summary} | [官方原文]({src}) |")
        lines.append("")

    # 二、路径已识别但索引未收录
    lines.append(f"## 二、{STATUS_LABEL[STATUS_NO_CHANGES]}（{counts[STATUS_NO_CHANGES]}）")
    lines.append("")
    no_chg = [r for r in records if r["status"] == STATUS_NO_CHANGES]
    if not no_chg:
        lines.append("_（无）_")
        lines.append("")
    for i, r in enumerate(no_chg, 1):
        ifaces = (r["raw"].get("diagnosis") or {}).get("interfaces") or []
        iface = ifaces[0] if ifaces else {}
        title = r["api_title"] or "（未识别接口名）"
        doc_url = iface.get("doc_url") or ""
        lines.append(f"### 2.{i} `{r['path']}`")
        lines.append("")
        lines.append(f"- 识别接口名：{title}")
        if doc_url:
            lines.append(f"- 官方文档：{doc_url}")
        lines.append(
            f"- 结论：路径已建立映射，但当前索引（{start} ~ {end}）中无该接口的变更记录。"
            "这不等于官方从未变更，仅表示本次索引未收录。"
        )
        lines.append("")

    # 三、路径尚未映射
    lines.append(f"## 三、{STATUS_LABEL[STATUS_UNMAPPED]}（{counts[STATUS_UNMAPPED]}）")
    lines.append("")
    unmapped = [r for r in records if r["status"] == STATUS_UNMAPPED]
    if not unmapped:
        lines.append("_（无）_")
        lines.append("")
    for i, r in enumerate(unmapped, 1):
        lines.append(f"### 3.{i} `{r['path']}`")
        lines.append("")
        lines.append("- 识别接口名：（未识别）")
        lines.append(
            "- 结论：该路径尚未建立接口映射，当前无法判断是否有变更。"
            "请补充 `data/wecom/api_paths.json` 中的路径映射后重查。"
        )
        lines.append("")

    lines.append("---")
    lines.append("")
    lines.append(
        "> 覆盖率说明：收到真实清单后，请先保留第一次查询的原始结果（--raw-out），"
        "再针对第三类补充路径映射并重新生成报告，两次对比即可衡量当前版本的实际覆盖情况。"
    )
    lines.append("")
    return "\n".join(lines)


def _read_paths(file_path: pathlib.Path) -> list[str]:
    """读取清单文件，规范化、去重（保序）；空行与注释行忽略。"""
    paths: list[str] = []
    seen: set[str] = set()
    for line in file_path.read_text(encoding="utf-8").splitlines():
        p = normalize_path(line)
        if p is None or p in seen:
            continue
        seen.add(p)
        paths.append(p)
    return paths


def generate(input_file: str | pathlib.Path, output_file: str | pathlib.Path,
             raw_out: str | pathlib.Path | None = None) -> dict:
    """主流程：读清单 -> 逐条查询 -> 写报告 -> 可选写原始结果。返回统计信息。"""
    src = pathlib.Path(input_file)
    paths = _read_paths(src)
    meta = ms._load_platforms().get("wecom", {}).get("meta", {})
    records = [query_path(p) for p in paths]
    report = build_report(records, meta)

    out = pathlib.Path(output_file)
    out.parent.mkdir(parents=True, exist_ok=True)
    out.write_text(report, encoding="utf-8")

    if raw_out:
        raw_path = pathlib.Path(raw_out)
        raw_path.parent.mkdir(parents=True, exist_ok=True)
        payload = {
            "generated_at": datetime.now().astimezone().isoformat(timespec="seconds"),
            "index_meta": meta,
            "records": [
                {
                    "path": r["path"],
                    "status": r["status"],
                    "status_label": STATUS_LABEL[r["status"]],
                    "api_title": r["api_title"],
                    "total_matches": r["total_matches"],
                    "query_result": r["raw"],
                }
                for r in records
            ],
        }
        raw_path.write_text(json.dumps(payload, ensure_ascii=False, indent=2), encoding="utf-8")

    counts = Counter(r["status"] for r in records)
    return {
        "input": str(src),
        "output": str(out),
        "raw_out": str(raw_out) if raw_out else None,
        "total": len(records),
        "changed": counts[STATUS_CHANGED],
        "no_changes": counts[STATUS_NO_CHANGES],
        "unmapped": counts[STATUS_UNMAPPED],
    }


def main(argv: list[str] | None = None) -> int:
    ap = argparse.ArgumentParser(
        description="企业微信接口清单批量排查报告（每行一条路径，支持完整 URL，自动剔除查询参数）"
    )
    ap.add_argument("input", help="接口清单文本文件（每行一条路径或 URL）")
    ap.add_argument("-o", "--output", default="batch_report.md", help="Markdown 报告输出路径")
    ap.add_argument("--raw-out", default=None, help="可选：保留原始查询结果的 JSON 路径（用于补充映射后对比覆盖率）")
    args = ap.parse_args(argv)

    stats = generate(args.input, args.output, args.raw_out)
    print(f"报告已生成：{stats['output']}")
    if stats["raw_out"]:
        print(f"原始结果已保留：{stats['raw_out']}")
    print(
        f"共 {stats['total']} 条：查到变更 {stats['changed']} · "
        f"已识别未收录 {stats['no_changes']} · 尚未映射 {stats['unmapped']}"
    )
    return 0


if __name__ == "__main__":
    raise SystemExit(main())
