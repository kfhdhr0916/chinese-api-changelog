"""MCP 壳单元测试（不依赖私有解析引擎，只验证 server 对已发布索引数据的查询行为）。

用法：python -m pytest tests/test_mcp.py -v
"""
from __future__ import annotations

import json
import pathlib
import sys

ROOT = pathlib.Path(__file__).resolve().parents[1]
sys.path.insert(0, str(ROOT / "server"))

import mcp_server as ms  # noqa: E402


def test_stats_both_platforms():
    data = json.loads(ms.get_stats())
    names = {p["platform_name"] for p in data["platforms"]}
    assert {"企业微信", "飞书"} <= names


def test_stats_counts():
    data = json.loads(ms.get_stats())
    by = {p["platform"]: p for p in data["platforms"]}
    assert by["wecom"]["change_count"] == 722
    assert by["wecom"]["change_stream_status"] == "monitored"
    assert by["feishu"]["doc_count"] == 3165
    assert by["feishu"]["change_stream_status"] == "not_monitored"


def test_search_by_api_title():
    r = json.loads(ms.search_changes(query="获取员工打卡规则", limit=100))
    assert r["total_matches"] >= 1
    assert "获取员工打卡规则" in {c.get("api_title") for c in r["results"]}


def test_search_by_full_path():
    r = json.loads(ms.search_changes(query="/cgi-bin/checkin/getcheckinoption", limit=100))
    assert r["total_matches"] == 3
    for c in r["results"]:
        assert c["api_title"] == "获取员工打卡规则"
        assert c["path"] == "/cgi-bin/checkin/getcheckinoption"
        assert c["doc_url"] == "https://developer.work.weixin.qq.com/document/path/94204"
        assert c["date"] and c["summary"] and c["source_url"]


def test_search_by_short_name():
    r = json.loads(ms.search_changes(query="getcheckinoption", limit=100))
    assert r["total_matches"] == 3


def test_diagnosis_confirmed_no_changes():
    r = json.loads(ms.search_changes(query="/cgi-bin/checkin/getcheckinschedulist", limit=100))
    assert r["total_matches"] == 0
    d = r["diagnosis"]
    assert d["status"] == "confirmed_interface_no_changes"
    assert d["interfaces"][0]["title"] == "获取打卡人员排班信息"


def test_diagnosis_path_not_mapped():
    r = json.loads(ms.search_changes(query="/cgi-bin/nonexistent/foo", limit=100))
    assert r["total_matches"] == 0
    assert r["diagnosis"]["status"] == "path_not_mapped"


def test_no_cross_interface_contamination():
    """同一页面多接口不得错误关联：按路径查询的结果 doc_id 必须全部一致。"""
    paths = json.loads((ROOT / "data" / "wecom" / "api_paths.json").read_text(encoding="utf-8"))
    for doc_id, e in paths.items():
        if not e.get("verified") or not e.get("path"):
            continue
        # 官方目录可能存在同路径别名；只对唯一路径要求单一 doc_id。
        aliases = [d for d, v in paths.items() if v.get("path") == e.get("path")]
        r = json.loads(ms.search_changes(query=e["path"], limit=100))
        for c in r["results"]:
            assert c["doc_id"] in aliases, f"{e['title']} 混入了 doc_id={c['doc_id']} 的变更"


def test_reloads_from_disk():
    """每次调用重读磁盘，不缓存旧版本。"""
    p1, _ = ms._load_platforms()
    p1["wecom"]["meta"]["change_count"] = 99999
    p2, _ = ms._load_platforms()
    assert p2["wecom"]["meta"]["change_count"] == 722
