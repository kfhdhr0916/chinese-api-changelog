"""中文 API 变更索引 MCP Server（跨平台，stdio）。

工具：search_docs / search_changes / get_latest_changes / get_stats / get_data_health。
查询核心在 query_core.py，与批量排查 CLI 共享。每次调用重读磁盘索引。
"""
from __future__ import annotations

import json
import pathlib
import re
from collections import Counter
from datetime import datetime, timedelta, timezone

from fastmcp import FastMCP

from query_core import identity_candidates, input_kind, normalize_input, resolve_identity, sanitize_data

SERVER_DIR = pathlib.Path(__file__).resolve().parent
ROOT = SERVER_DIR.parent
DATA_DIR = ROOT / "data"
mcp = FastMCP("cn-api-data")
CN_TZ = timezone(timedelta(hours=8))


def _now() -> datetime:
    return datetime.now(CN_TZ)


def _load_platforms() -> tuple[dict[str, dict], dict[str, str]]:
    """重读全部平台；损坏索引不导致其它平台不可用。返回 (platforms, errors)。"""
    platforms, errors = {}, {}
    if not DATA_DIR.exists():
        return platforms, {"*": "数据目录不存在"}
    for pdir in sorted(DATA_DIR.iterdir()):
        if not pdir.is_dir():
            continue
        idx = pdir / "index.json"
        if not idx.exists():
            continue
        try:
            raw = json.loads(idx.read_text(encoding="utf-8"))
            if not isinstance(raw.get("meta"), dict) or not raw["meta"].get("platform"):
                raise ValueError("索引缺少 meta.platform")
            key = raw["meta"]["platform"]
            platforms[key] = {"meta": raw["meta"], "docs": raw.get("docs", []), "changes": raw.get("changes", [])}
        except Exception:
            # 不返回异常正文，避免路径或数据片段进入日志。
            errors[pdir.name] = "数据源不可用：索引缺失或无法解析"
    return platforms, errors


def _load_api_paths() -> tuple[dict[str, dict], dict[str, dict]]:
    path_map, id_map = {}, {}
    p = DATA_DIR / "wecom" / "api_paths.json"
    if not p.exists():
        return path_map, id_map
    try:
        raw = json.loads(p.read_text(encoding="utf-8"))
    except Exception:
        return path_map, id_map
    for doc_id, entry in raw.items():
        entry = dict(entry)
        id_map[str(doc_id)] = entry
        path = normalize_input(entry.get("path") or "")
        if path and entry.get("verified", True):
            path_map[path] = entry
    return path_map, id_map


def _resolve_platform(platform: str | None, platforms: dict) -> list[str]:
    return [platform] if platform else list(platforms.keys())


def _parse_dt(value: str | None) -> datetime | None:
    if not value:
        return None
    try:
        dt = datetime.fromisoformat(value.replace("Z", "+00:00"))
        return dt.astimezone(CN_TZ) if dt.tzinfo else dt.replace(tzinfo=CN_TZ)
    except (ValueError, TypeError):
        return None


def _freshness(meta: dict, days: int | None = None, since: str | None = None) -> dict:
    checked = meta.get("last_checked_at") or meta.get("checked_at")
    reference = checked or meta.get("fetched_at")
    dt = _parse_dt(reference)
    latest = meta.get("date_range_end") or meta.get("latest_change_date")
    cutoff = since
    if days is not None:
        cutoff = (_now() - timedelta(days=max(1, days))).date().isoformat()
    stale = bool(cutoff and latest and latest < cutoff)
    if cutoff and dt and dt.date().isoformat() < cutoff:
        stale = True
    return {
        "as_of": reference,
        "last_checked_at": checked,
        "fetched_at": meta.get("fetched_at"),
        "latest_change_date": latest,
        "age_days": (_now().date() - dt.date()).days if dt else None,
        "queried_since": cutoff,
        "is_stale": stale,
        "message": (
            "数据快照不足以回答该时间范围；空结果不代表最近没有变更。"
            if stale else
            "数据时间依据为最近成功检查时间（无检查记录时回退到抓取时间）；最新变更日期与检查日期是不同概念。"
        ),
    }


def _latest_update_log(platform: str) -> dict:
    # 公开状态文件随索引发布；私有详细日志仅用于开发仓诊断。
    for path in (DATA_DIR / platform / "update_status.json",
                 DATA_DIR / "raw" / "update_logs" / f"{platform}_last.json"):
        try:
            value = json.loads(path.read_text(encoding="utf-8"))
            if isinstance(value, dict):
                return value
        except Exception:
            continue
    return {}


def _platform_diagnosis(platform: str | None, platforms: dict, errors: dict) -> dict | None:
    if platform and (platform in errors or "*" in errors):
        return {"status": "data_source_unavailable", "message": errors.get(platform) or errors.get("*")}
    if platform and platform not in platforms:
        return {"status": "platform_not_found", "message": f"平台 {platform} 不存在；可用平台：{', '.join(platforms) or '无'}。"}
    return None


def _result(results: list[dict], limit: int, **ctx) -> str:
    total = len(results)
    payload = {"total_matches": total, "returned": min(total, limit), "results": results[:limit]}
    payload.update(ctx)
    return json.dumps(sanitize_data(payload), ensure_ascii=False, indent=2)


def _match_any(entry: dict, query: str, fields: tuple[str, ...]) -> bool:
    if not query:
        return True
    return query.lower() in " ".join(str(entry.get(k) or "") for k in fields).lower()


def _public_change(c: dict, path: str = "") -> dict:
    item = dict(c)
    if path:
        item["path"] = path
    return item


@mcp.tool
def search_docs(query: str = "", platform: str | None = None, category: str | None = None,
                limit: int = 20) -> str:
    """跨平台搜索接口/文档索引。query 为标题/摘要/分类关键词。"""
    limit = max(1, min(int(limit), 100))
    platforms, errors = _load_platforms()
    if platform and (platform in errors or platform not in platforms):
        return _result([], limit, query=normalize_input(query), platform=platform,
                       diagnosis=_platform_diagnosis(platform, platforms, errors))
    q = normalize_input(query)
    out = []
    for p in _resolve_platform(platform, platforms):
        for d in platforms[p]["docs"]:
            if _match_any(d, q, ("title", "description", "category")):
                if category and category.lower() not in (d.get("category") or "").lower():
                    continue
                out.append(d)
    return _result(out, limit, query=q, platform=platform)


def _search_changes_impl(query: str, platform: str | None, module: str | None,
                         change_type: str | None, interface_type: str | None,
                         since: str | None, limit: int) -> str:
    limit = max(1, min(int(limit), 100))
    platforms, errors = _load_platforms()
    q = normalize_input(query)
    bad = _platform_diagnosis(platform, platforms, errors)
    if bad:
        return _result([], limit, query=q, platform=platform, diagnosis=bad)

    if platform and platforms.get(platform, {}).get("meta", {}).get("change_stream_status") == "not_monitored":
        meta = platforms[platform]["meta"]
        return _result([], limit, query=q, platform=platform,
                       diagnosis={"status": "not_monitored", "message": f"{meta.get('platform_name', platform)}当前仅支持文档检索，尚未监测变更记录，无法回答接口变更问题。"},
                       data_freshness=_freshness(meta, since=since))

    path_map, id_map = _load_api_paths()
    identity = resolve_identity(q, id_map, path_map) if q and platform in (None, "wecom") else {"status": "not_found", "candidates": []}
    doc_ids = {str(e["doc_id"]) for e in identity.get("candidates", [])}
    out = []
    for p in _resolve_platform(platform, platforms):
        meta = platforms[p]["meta"]
        for c in platforms[p]["changes"]:
            path = ""
            if p == "wecom":
                path = normalize_input((id_map.get(str(c.get("doc_id"))) or {}).get("path") or "")
            # 已解析接口身份时严格按 doc_id，杜绝路径/短名子串误关联。
            if identity["status"] == "matched":
                matched = str(c.get("doc_id")) in doc_ids
            elif identity["status"] == "ambiguous":
                matched = False
            else:
                matched = _match_any(c, q, ("summary", "module", "change_type", "interface_type", "api_title", "doc_id", "doc_url"))
                if not matched and path and q and input_kind(q) != "path":
                    matched = q.lower() == path.rsplit("/", 1)[-1].lower()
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
            out.append(_public_change(c, path))

    out.sort(key=lambda c: (c.get("date", ""), c.get("id", "")), reverse=True)
    ctx = {"query": q, "platform": platform, "module": module, "change_type": change_type,
           "interface_type": interface_type, "since": since}
    freshness = {}
    for p in _resolve_platform(platform, platforms):
        freshness[p] = _freshness(platforms[p]["meta"], since=since)
    if freshness:
        ctx["data_freshness"] = freshness

    if not out:
        if identity["status"] == "ambiguous":
            diag = {"status": "ambiguous_short_name", "message": "短名称对应多个接口，请使用完整路径或从候选中选择。",
                    "interfaces": identity_candidates(identity)}
        elif identity["status"] == "matched":
            filtered = bool(module or change_type or interface_type or since)
            diag = {"status": "filter_no_match" if filtered else "confirmed_interface_no_changes",
                    "message": "指定筛选条件下没有记录。" if filtered else "已确认接口身份，但当前索引未收录该接口的变更；不等于官方从未变更。",
                    "interfaces": identity_candidates(identity)}
        elif q and (input_kind(q) in {"path", "short_name"}):
            diag = {"status": "path_not_mapped", "message": "该调用路径或短名称尚未建立经过官方文档确认的映射。"}
        else:
            diag = {"status": "no_match", "message": "未匹配到接口名、模块或变更内容。"}
        ctx["diagnosis"] = diag
        if any(f["is_stale"] for f in freshness.values()):
            ctx["coverage_warning"] = "当前数据快照过旧，不能把空结果解释为最近没有发生变更。"
    return _result(out, limit, **ctx)


@mcp.tool
def search_changes(query: str = "", platform: str | None = None, module: str | None = None,
                   change_type: str | None = None, interface_type: str | None = None,
                   since: str | None = None, limit: int = 20) -> str:
    """查询 API 变更。支持完整路径、短名、中文名、模块/关键词和日期筛选。

    完整路径与短名精确匹配；短名歧义返回候选项。飞书未监测变更时明确返回 not_monitored。
    所有 URL 查询参数和片段在解析前剔除，敏感凭据不会回显。
    """
    try:
        return _search_changes_impl(query, platform, module, change_type, interface_type, since, limit)
    except Exception:
        return _result([], 1, query=normalize_input(query), platform=platform,
                       diagnosis={"status": "data_source_unavailable", "message": "查询失败，数据源不可用或请求参数无效；未返回异常详情。"})


@mcp.tool
def get_latest_changes(days: int = 30, platform: str | None = None, limit: int = 50) -> str:
    """获取最近 N 天变更；数据过旧时明确提示，不将空结果解释为没有变更。"""
    days = max(1, int(days))
    limit = max(1, min(int(limit), 200))
    platforms, errors = _load_platforms()
    bad = _platform_diagnosis(platform, platforms, errors)
    if bad:
        return _result([], limit, days=days, diagnosis=bad)
    cutoff = (_now() - timedelta(days=days)).date().isoformat()
    out, freshness = [], {}
    for p in _resolve_platform(platform, platforms):
        meta = platforms[p]["meta"]
        freshness[p] = _freshness(meta, days=days)
        if meta.get("change_stream_status") == "not_monitored":
            continue
        out.extend(c for c in platforms[p]["changes"] if c.get("date", "") >= cutoff)
    out.sort(key=lambda c: (c.get("date", ""), c.get("id", "")), reverse=True)
    ctx = {"days": days, "since": cutoff, "data_freshness": freshness}
    if any(f["is_stale"] for f in freshness.values()):
        ctx["coverage_warning"] = "数据快照不足以完整覆盖所查时间范围；空结果不代表最近没有变更。"
    monitored = [p for p in _resolve_platform(platform, platforms) if platforms[p]["meta"].get("change_stream_status") == "monitored"]
    if not monitored:
        ctx["diagnosis"] = {"status": "not_monitored", "message": "指定平台尚未监测变更记录。"}
    return _result(out, limit, **ctx)


@mcp.tool
def get_stats(platform: str | None = None) -> str:
    """返回各平台文档数、变更数、覆盖范围、映射数与更新时间。"""
    platforms, errors = _load_platforms()
    bad = _platform_diagnosis(platform, platforms, errors)
    if bad:
        return json.dumps(sanitize_data({"platforms": [], "diagnosis": bad}), ensure_ascii=False)
    _, id_map = _load_api_paths()
    summary = []
    for p in _resolve_platform(platform, platforms):
        meta = platforms[p]["meta"]
        docs, changes = platforms[p]["docs"], platforms[p]["changes"]
        dates = [c.get("date") for c in changes if c.get("date")]
        item = {
            "platform": p, "platform_name": meta.get("platform_name"),
            "doc_count": len(docs), "change_count": len(changes),
            "mapped_interface_count": len([e for e in id_map.values() if e.get("verified")]) if p == "wecom" else 0,
            "change_stream_status": meta.get("change_stream_status"),
            "date_range_start": min(dates) if dates else meta.get("date_range_start"),
            "date_range_end": max(dates) if dates else meta.get("date_range_end"),
            "source_url": meta.get("source_url"), "fetched_at": meta.get("fetched_at"),
            "generated_at": meta.get("generated_at"), "last_checked_at": meta.get("last_checked_at"),
            "data_version": meta.get("data_version"),
            "update_status": "failed" if _latest_update_log(p).get("status") == "failed" else meta.get("update_status"),
        }
        if docs:
            item["top_categories"] = Counter(d.get("category") for d in docs).most_common(10)
        if changes:
            item["top_modules"] = Counter(c.get("module") for c in changes).most_common(10)
            item["change_type_distribution"] = dict(Counter(c.get("change_type") for c in changes))
        summary.append(item)
    return json.dumps(sanitize_data({"platforms": summary, "available_platforms": [platforms[k]["meta"]["platform_name"] for k in _resolve_platform(platform, platforms)]}), ensure_ascii=False, indent=2)


@mcp.tool
def get_data_health(platform: str | None = None) -> str:
    """查询数据可靠性、时效性、完整性及是否支持变更监测。所有结论来自索引元数据。"""
    platforms, errors = _load_platforms()
    bad = _platform_diagnosis(platform, platforms, errors)
    if bad:
        return json.dumps(sanitize_data({"platforms": [], "diagnosis": bad}), ensure_ascii=False)
    _, id_map = _load_api_paths()
    now = _now().date()
    results = []
    for p in _resolve_platform(platform, platforms):
        meta = platforms[p]["meta"]
        docs, changes = platforms[p]["docs"], platforms[p]["changes"]
        checked = meta.get("last_checked_at") or meta.get("checked_at")
        fresh = _freshness(meta)
        latest = fresh["latest_change_date"]
        age = fresh["age_days"]
        monitored = meta.get("change_stream_status") == "monitored"
        update_log = _latest_update_log(p)
        update_failed = update_log.get("status") == "failed"
        notes = []
        if not monitored:
            notes.append("当前仅支持文档检索，不支持接口变更查询。")
        if age is None:
            notes.append("缺少最近检查/抓取时间，无法判断时效性。")
        elif age > 2:
            notes.append(f"距最近检查已 {age} 天，回答近期问题时需谨慎。")
        if meta.get("update_status") not in (None, "ok", "success"):
            notes.append(f"更新状态：{meta.get('update_status')}。")
        if update_failed:
            notes.append("最近一次更新尝试失败；当前索引是上一次有效数据，未覆盖。")
        can_recent = bool(monitored and age is not None and age <= 7)
        results.append({
            "platform": p, "platform_name": meta.get("platform_name"),
            "document_count": len(docs), "change_count": len(changes),
            "mapped_interface_count": len([e for e in id_map.values() if e.get("verified")]) if p == "wecom" else 0,
            "last_successful_check_at": checked,
            "last_fetched_at": meta.get("fetched_at"), "generated_at": meta.get("generated_at"),
            "latest_change_date": latest, "data_age_days": age,
            "has_update_failure": update_failed or meta.get("update_status") not in (None, "ok", "success"),
            "last_update_attempt": update_log or None,
            "supports_change_monitoring": monitored,
            "can_answer_recent_7_days": can_recent,
            "can_answer_recent_30_days": bool(monitored and age is not None and age <= 30),
            "integrity_notes": notes,
            "source_url": meta.get("source_url"), "data_version": meta.get("data_version"),
            "freshness": fresh,
        })
    return json.dumps(sanitize_data({"platforms": results, "generated_at": _now().isoformat()}), ensure_ascii=False, indent=2)


if __name__ == "__main__":
    mcp.run()
