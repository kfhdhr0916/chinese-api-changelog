"""共享查询核心：输入清洗、接口身份解析与敏感信息保护。

MCP 与批量报告必须使用同一套逻辑。本模块不依赖 FastMCP，可独立测试。
"""
from __future__ import annotations

import re
from typing import Iterable
from urllib.parse import parse_qsl, urlsplit, urlunsplit

SENSITIVE_KEYS = {
    "access_token", "accesstoken", "token", "secret", "appsecret", "corpsecret",
    "signature", "sign", "key", "apikey", "api_key", "authorization", "password",
}
_CGI_PATH_RE = re.compile(r"/cgi-bin/[A-Za-z0-9_./-]+")
_URL_RE = re.compile(r"https?://[^\s<>\"']+", re.I)
_SECRET_PAIR_RE = re.compile(
    r"(?i)\b(access_token|accesstoken|token|secret|appsecret|corpsecret|api_key|apikey|password|authorization)\s*[=:]\s*[^&\s,;]+"
)
_SHORT_NAME_RE = re.compile(r"^[A-Za-z][A-Za-z0-9_]*$")


def normalize_input(raw: str) -> str:
    """清洗任意查询输入：先移除 URL 查询串和片段，再抽取 CGI 路径。"""
    s = (raw or "").strip()
    if not s:
        return ""
    s = s.split("#", 1)[0].split("?", 1)[0].strip()
    match = _CGI_PATH_RE.search(s)
    if match:
        return match.group(0).rstrip("/")
    if s.lower().startswith("cgi-bin/"):
        return "/" + s.rstrip("/")
    if "://" in s:
        try:
            s = urlsplit(s).path
        except ValueError:
            s = ""
    s = s.strip()
    if not s:
        return ""
    # 中文名、模块名和普通短名保持原样；只有显式路径才补前导斜杠。
    if s.startswith("/") or s.lower().startswith("cgi-bin/"):
        return s if s.startswith("/") else "/" + s
    return s


def input_kind(q: str) -> str:
    if q.startswith("/cgi-bin/") or q.startswith("/"):
        return "path"
    if _SHORT_NAME_RE.fullmatch(q):
        return "short_name"
    return "text"


def sanitize_text(value: str) -> str:
    """移除 URL 查询参数及独立敏感键值；用于所有回显、报告和日志。"""
    if not isinstance(value, str):
        return value

    def clean_url(match: re.Match) -> str:
        url = match.group(0).rstrip(".,;)")
        try:
            parts = urlsplit(url)
            query = [(k, v) for k, v in parse_qsl(parts.query, keep_blank_values=True)
                     if k.lower() not in SENSITIVE_KEYS]
            return urlunsplit((parts.scheme, parts.netloc, parts.path, urlencode(query), ""))
        except ValueError:
            return url.split("?", 1)[0].split("#", 1)[0]

    # 保留非敏感筛选参数是兼容行为；敏感参数一律删除。
    from urllib.parse import urlencode
    text = _URL_RE.sub(clean_url, value)
    return _SECRET_PAIR_RE.sub("[已移除敏感参数]", text)


def sanitize_data(value):
    """递归清洗返回数据结构中的字符串。"""
    if isinstance(value, str):
        return sanitize_text(value)
    if isinstance(value, list):
        return [sanitize_data(v) for v in value]
    if isinstance(value, tuple):
        return tuple(sanitize_data(v) for v in value)
    if isinstance(value, dict):
        return {k: sanitize_data(v) for k, v in value.items()}
    return value


def resolve_identity(query: str, id_map: dict, path_map: dict) -> dict:
    """解析接口身份。完整路径与短名只做精确匹配；中文关键词保留模糊匹配。

    返回 status: matched / ambiguous / not_found，以及 candidates。
    """
    q = normalize_input(query)
    if not q:
        return {"status": "not_found", "candidates": []}
    path_map = {normalize_input(k): v for k, v in path_map.items() if k}
    if q in path_map:
        # 同一路径可能有官方目录别名；保留全部身份，避免后写条目覆盖前一条。
        aliases = _unique_entries(e for e in id_map.values() if e.get("verified", True) and normalize_input(e.get("path") or "") == q)
        return {"status": "matched", "candidates": aliases, "kind": "path"}
    kind = input_kind(q)
    if kind == "path":
        return {"status": "not_found", "candidates": [], "kind": kind}

    short_hits = [e for e in id_map.values() if e.get("verified", True)
                  and normalize_input(e.get("path") or "").rsplit("/", 1)[-1].lower() == q.lower()]
    if kind == "short_name" and short_hits:
        unique = _unique_entries(short_hits)
        if len(unique) > 1:
            return {"status": "ambiguous", "candidates": unique, "kind": kind}
        return {"status": "matched", "candidates": unique, "kind": kind}

    title_hits = [e for e in id_map.values()
                  if q.lower() == (e.get("title") or "").strip().lower()]
    if title_hits:
        return {"status": "matched", "candidates": _unique_entries(title_hits), "kind": "title"}

    fuzzy_hits = [e for e in id_map.values()
                  if q.lower() in (e.get("title") or "").lower()]
    if fuzzy_hits:
        return {"status": "matched", "candidates": _unique_entries(fuzzy_hits), "kind": "fuzzy_title"}
    if kind == "short_name":
        return {"status": "not_found", "candidates": [], "kind": kind}
    return {"status": "not_found", "candidates": [], "kind": "text"}


def _unique_entries(entries: Iterable[dict]) -> list[dict]:
    result, seen = [], set()
    for entry in entries:
        key = str(entry.get("doc_id") or entry.get("path") or entry.get("title"))
        if key not in seen:
            seen.add(key)
            result.append(entry)
    return result


def identity_candidates(identity: dict) -> list[dict]:
    """统一候选接口的安全回显字段。"""
    return [{
        "doc_id": str(e.get("doc_id") or ""),
        "title": e.get("title"),
        "path": normalize_input(e.get("path") or ""),
        "doc_url": sanitize_text(e.get("doc_url") or ""),
    } for e in identity.get("candidates", [])]
