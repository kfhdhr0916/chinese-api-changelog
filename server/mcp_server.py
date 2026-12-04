"""中文技术 API 开放数据层 —— MCP Server（跨平台）。

Agent 通过 MCP 协议接入本数据层：
  - search_docs        跨平台搜索「接口/文档」索引（飞书等）
  - search_changes     查询「某接口最近改了没」（企业微信等变更流）
  - get_latest_changes 看最新变更
  - get_stats          看数据概览

数据来源：data/{platform}/index.json（由抓取+解析层生成，每日增量更新）。

运行（stdio 传输，供 MCP 客户端如 Claude/Cursor/WorkBuddy 接入）：
    python server/mcp_server.py
"""
from __future__ import annotations

import json
import pathlib
from collections import Counter
from datetime import datetime, timedelta

from fastmcp import FastMCP

SERVER_DIR = pathlib.Path(__file__).resolve().parent
ROOT = SERVER_DIR.parent
DATA_DIR = ROOT / "data"

mcp = FastMCP("cn-api-data")


# ── 数据加载（多平台统一索引）─────────────────────────────────────────────

def _load_platforms() -> dict[str, dict]:
    """每次调用时从磁盘重新加载，保证数据更新后已连接客户端能读到新版本。"""
    platforms: dict[str, dict] = {}
    if not DATA_DIR.exists():
        return platforms
    for pdir in sorted(DATA_DIR.iterdir()):
        if not pdir.is_dir():
            continue
        idx = pdir / "index.json"
        if not idx.exists():
            continue
        raw = json.loads(idx.read_text(encoding="utf-8"))
        key = raw["meta"]["platform"]
        platforms[key] = {
            "meta": raw["meta"],
            "docs": raw.get("docs", []),
            "changes": raw.get("changes", []),
        }
    return platforms


def _resolve_platform(platform: str | None, platforms: dict) -> list[str]:
    """把 platform 参数解析为要查询的平台列表；None 表示全部。"""
    if platform:
        return [platform] if platform in platforms else []
    return list(platforms.keys())


def _load_api_paths() -> tuple[dict[str, dict], dict[str, dict]]:
    """加载企业微信接口「调用路径」映射（data/wecom/api_paths.json）。

    返回 (path_map, id_map)：
    - path_map: 规范化调用路径（如 /cgi-bin/checkin/getcheckinoption）-> 接口条目
    - id_map:   doc_id -> 接口条目（条目含 doc_id/category_id/title/path/doc_url/verified）

    该文件是索引的一个可独立发布的数据产物（接口身份 -> 调用路径映射），
    由解析引擎离线生成；MCP 壳仅读取它做「按调用路径查变更」。
    """
    path_map: dict[str, dict] = {}
    id_map: dict[str, dict] = {}
    p = DATA_DIR / "wecom" / "api_paths.json"
    if not p.exists():
        return path_map, id_map
    raw = json.loads(p.read_text(encoding="utf-8"))
    for doc_id, entry in raw.items():
        entry = dict(entry)
        id_map[str(doc_id)] = entry
        path = entry.get("path")
        if path:
            path_map[path] = entry
    return path_map, id_map


def _resolve_interface_identity(query: str, id_map: dict, path_map: dict) -> list[dict]:
    """根据 query（接口中文名或调用路径/短名）解析接口身份，返回匹配的接口条目列表。"""
    if not query:
        return []
    q = query.strip()
    ql = q.lower()
    # 1. 完整调用路径精确命中
    if q in path_map:
        return [path_map[q]]
    # 2. 短名/路径子串命中（如 getcheckinoption 命中 /cgi-bin/checkin/getcheckinoption）
    hits: list[dict] = []
    for path, entry in path_map.items():
        pl = path.lower()
        if ql in pl or pl in ql:
            hits.append(entry)
    if hits:
        seen: set[str] = set()
        uniq: list[dict] = []
        for e in hits:
            if e["doc_id"] not in seen:
                seen.add(e["doc_id"])
                uniq.append(e)
        return uniq
    # 3. 接口中文名命中
    return [e for e in id_map.values() if ql in (e.get("title") or "").lower()]


def _diagnose_changes(query: str, path_map: dict, id_map: dict) -> dict:
    """未命中变更时给出可区分的诊断，帮助 Agent 判断「为什么查不到」。"""
    q = (query or "").strip()
    identities = _resolve_interface_identity(q, id_map, path_map)
    if identities:
        return {
            "status": "confirmed_interface_no_changes",
            "message": "已确认接口身份，但当前索引中无该接口的变更记录（可能确实从未变更，或尚未收录其变更）。",
            "interfaces": [
                {
                    "doc_id": e["doc_id"],
                    "title": e.get("title"),
                    "path": e.get("path"),
                    "doc_url": e.get("doc_url"),
                }
                for e in identities
            ],
        }
    looks_like_path = "/cgi-bin/" in q or q.startswith("cgi-bin/")
    if looks_like_path:
        return {
            "status": "path_not_mapped",
            "message": "该调用路径尚未建立接口映射（可能不是已收录接口，或接口名与路径映射尚未生成）。",
        }
    return {
        "status": "no_match",
        "message": "未匹配到任何接口名/模块/路径；请改用接口中文名、模块名或完整调用路径（如 /cgi-bin/checkin/getcheckinoption）。",
    }


# ── 工具实现 ──────────────────────────────────────────────────────────────

def _match_any(entry: dict, query: str, fields: tuple[str, ...]) -> bool:
    if not query:
        return True
    haystack = " ".join(str(entry.get(k) or "") for k in fields).lower()
    return query.lower() in haystack


def _result(results: list[dict], limit: int, **ctx) -> str:
    total = len(results)
    payload = {
        "total_matches": total,
        "returned": min(total, limit),
        "results": results[:limit],
    }
    payload.update(ctx)
    return json.dumps(payload, ensure_ascii=False, indent=2)


@mcp.tool
def search_docs(
    query: str = "",
    platform: str | None = None,
    category: str | None = None,
    limit: int = 20,
) -> str:
    """跨平台搜索「接口/文档」索引，找到某个 API 的官方文档入口。

    参数：
    - query: 关键词，在「文档标题 / 分类 / 摘要」中做子串匹配，例如「发送消息」「通讯录」「审批」。
    - platform: 平台过滤，取值 wecom / feishu；不填则跨全部平台搜索。
    - category: 分类/模块名过滤（如「消息」「通讯录」）。
    - limit: 最多返回条数，默认 20，最大 100。

    返回：JSON 字符串，含 total_matches 与 results，每条含 platform/category/title/description/url。
    """
    limit = max(1, min(int(limit), 100))
    platforms = _load_platforms()
    out: list[dict] = []
    for p in _resolve_platform(platform, platforms):
        for d in platforms[p]["docs"]:
            if not _match_any(d, query, ("title", "description", "category")):
                continue
            if category and category.lower() not in (d.get("category") or "").lower():
                continue
            out.append(d)
    return _result(out, limit, query=query, platform=platform)


@mcp.tool
def search_changes(
    query: str = "",
    platform: str | None = None,
    module: str | None = None,
    change_type: str | None = None,
    interface_type: str | None = None,
    since: str | None = None,
    limit: int = 20,
) -> str:
    """查询 API 变更记录，回答「某接口最近改了没」。

    参数：
    - query: 关键词，在「接口说明 / 产品模块 / 变更类型 / 接口类型 / 接口中文名(api_title) /
      官方文档 doc_id / 文档 URL / 调用路径(path)」中做子串匹配。支持用接口中文名（如「获取员工打卡规则」）、
      完整调用路径（如 /cgi-bin/checkin/getcheckinoption）或短名（如 getcheckinoption）查询。
    - platform: 平台过滤，取值 wecom / feishu；不填则跨全部平台。
    - module: 产品模块名子串过滤（如「客户联系」「打卡」）。
    - change_type: 变更类型精确过滤，取值：新增接口 / 变更接口 / 新增事件 / 变更事件。
    - interface_type: 接口类型精确过滤，取值：服务端API / JS-SDK / 小程序 / 服务端回调。
    - since: 只返回该日期（含）之后的变更，格式 YYYY-MM-DD。
    - limit: 最多返回条数，默认 20，最大 100。

    返回：JSON 字符串，含 total_matches 与 results，每条含 platform/date/module/change_type/
    summary/source_url/doc_id/api_title/doc_url/path（path 仅在已建立调用路径映射时返回）。
    未命中时额外返回 diagnosis 字段，区分「已确认接口但无变更 / 路径未建立映射 / 无匹配」。
    """
    limit = max(1, min(int(limit), 100))
    platforms = _load_platforms()
    path_map, id_map = _load_api_paths()
    q = (query or "").strip()
    out: list[dict] = []
    for p in _resolve_platform(platform, platforms):
        for c in platforms[p]["changes"]:
            # 接口身份（api_title/doc_id/doc_url）+ 调用路径（若 doc_id 已建立映射）
            entry = id_map.get(str(c.get("doc_id")))
            path = (entry or {}).get("path", "")
            matched = _match_any(
                c, q, ("summary", "module", "change_type", "interface_type", "api_title", "doc_id", "doc_url")
            )
            if not matched and path and q and q.lower() in path.lower():
                matched = True
            if not matched:
                continue
            if module and module.lower() not in (c.get("module") or "").lower():
                continue
            if change_type and c.get("change_type") != change_type:
                continue
            if interface_type and c.get("interface_type") != interface_type:
                continue
            if since and c.get("date", "") < since:
                continue
            item = dict(c) if path else c
            if path:
                item["path"] = path
            out.append(item)
    ctx: dict = {"query": query, "platform": platform, "module": module}
    if not out:
        ctx["diagnosis"] = _diagnose_changes(q, path_map, id_map)
    return _result(out, limit, **ctx)


@mcp.tool
def get_latest_changes(days: int = 30, platform: str | None = None, limit: int = 50) -> str:
    """获取最近 N 天的 API 变更（默认最近 30 天）。

    参数：
    - days: 回溯天数，默认 30。
    - platform: 平台过滤，取值 wecom / feishu；不填则跨全部平台。
    - limit: 最多返回条数，默认 50。

    返回：JSON 字符串，按日期倒序，含每条变更的 platform/date/module/summary/source_url。
    """
    days = max(1, int(days))
    limit = max(1, min(int(limit), 200))
    platforms = _load_platforms()
    cutoff = (datetime.now() - timedelta(days=days)).strftime("%Y-%m-%d")
    out: list[dict] = []
    for p in _resolve_platform(platform, platforms):
        out.extend(c for c in platforms[p]["changes"] if c.get("date", "") >= cutoff)
    out.sort(key=lambda c: c.get("date", ""), reverse=True)
    return _result(out, limit, days=days, since=cutoff)


@mcp.tool
def get_stats(platform: str | None = None) -> str:
    """返回数据概览（平台、文档数、变更数、覆盖范围、分类/模块分布、变更流监测状态）。"""
    platforms_all = _load_platforms()
    keys = _resolve_platform(platform, platforms_all)
    summary = []
    for p in keys:
        meta = platforms_all[p]["meta"]
        docs = platforms_all[p]["docs"]
        changes = platforms_all[p]["changes"]
        dates = [c.get("date") for c in changes if c.get("date")]
        item = {
            "platform": p,
            "platform_name": meta.get("platform_name"),
            "doc_count": len(docs),
            "change_count": len(changes),
            "change_stream_status": meta.get("change_stream_status"),
            "date_range_start": min(dates) if dates else None,
            "date_range_end": max(dates) if dates else None,
            "source_url": meta.get("source_url"),
            "fetched_at": meta.get("fetched_at"),
            "generated_at": meta.get("generated_at"),
        }
        if docs:
            item["top_categories"] = Counter(d.get("category") for d in docs).most_common(10)
        if changes:
            item["top_modules"] = Counter(c.get("module") for c in changes).most_common(10)
            item["change_type_distribution"] = dict(Counter(c.get("change_type") for c in changes))
        summary.append(item)
    return json.dumps(
        {"platforms": summary, "available_platforms": [platforms_all[k]["meta"]["platform_name"] for k in keys]},
        ensure_ascii=False,
        indent=2,
    )


if __name__ == "__main__":
    mcp.run()
