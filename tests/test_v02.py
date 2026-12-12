"""V0.2 查询准确性与数据健康测试。"""
from __future__ import annotations

import json
import pathlib
import sys

import pytest

ROOT = pathlib.Path(__file__).resolve().parents[1]
sys.path.insert(0, str(ROOT / "server"))
import mcp_server as ms
from query_core import normalize_input, resolve_identity, sanitize_text


@pytest.mark.parametrize("raw", [
    "/cgi-bin/checkin/getcheckinoption",
    "cgi-bin/checkin/getcheckinoption",
    "getcheckinoption",
    "https://qyapi.weixin.qq.com/cgi-bin/checkin/getcheckinoption",
    "https://qyapi.weixin.qq.com/cgi-bin/checkin/getcheckinoption?access_token=TEST_ONLY",
    "获取员工打卡规则",
])
def test_six_equivalent_inputs(raw):
    result = json.loads(ms.search_changes(query=raw, platform="wecom", limit=100))
    assert result["total_matches"] == 3
    assert {c["doc_id"] for c in result["results"]} == {"14631"}


def test_sensitive_parameters_never_echoed(capsys):
    secret = "TEST_ONLY_SECRET_987654"
    raw = f"https://qyapi.weixin.qq.com/cgi-bin/checkin/getcheckinoption?access_token={secret}&secret={secret}#frag"
    result = ms.search_changes(query=raw, platform="wecom")
    assert secret not in result and "access_token" not in result
    assert "TEST_ONLY" not in capsys.readouterr().out


@pytest.mark.parametrize("bad", [
    "/cgi-bin/checkin/getcheckinopti",
    "/cgi-bin/checkin/getcheckinoptionX",
    "https://qyapi.weixin.qq.com/cgi-bin/checkin/getcheckinoptionX?access_token=TEST_ONLY",
])
def test_similar_paths_not_confirmed(bad):
    result = json.loads(ms.search_changes(query=bad, platform="wecom"))
    assert result["total_matches"] == 0
    assert result["diagnosis"]["status"] == "path_not_mapped"


def test_short_name_ambiguity_returns_candidates():
    paths = {
        "/cgi-bin/a/get": {"doc_id": "1", "title": "甲", "path": "/cgi-bin/a/get", "verified": True},
        "/cgi-bin/b/get": {"doc_id": "2", "title": "乙", "path": "/cgi-bin/b/get", "verified": True},
    }
    identity = resolve_identity("get", {"1": paths["/cgi-bin/a/get"], "2": paths["/cgi-bin/b/get"]}, paths)
    assert identity["status"] == "ambiguous"
    assert len(identity["candidates"]) == 2


def test_feishu_changes_not_monitored():
    result = json.loads(ms.search_changes(query="发送消息", platform="feishu"))
    assert result["diagnosis"]["status"] == "not_monitored"
    assert result["total_matches"] == 0


def test_platform_not_found():
    result = json.loads(ms.search_changes(query="x", platform="dingtalk"))
    assert result["diagnosis"]["status"] == "platform_not_found"


def test_data_source_unavailable(monkeypatch):
    monkeypatch.setattr(ms, "DATA_DIR", ROOT / "data" / "not-there")
    result = json.loads(ms.search_changes(query="x", platform="wecom"))
    assert result["diagnosis"]["status"] == "data_source_unavailable"


def test_filter_no_match():
    result = json.loads(ms.search_changes(query="获取员工打卡规则", platform="wecom", module="不存在的模块"))
    assert result["diagnosis"]["status"] == "filter_no_match"


def test_since_filter_and_future_coverage_warning():
    result = json.loads(ms.search_changes(query="获取员工打卡规则", platform="wecom", since="2099-01-01"))
    assert result["total_matches"] == 0
    assert result["diagnosis"]["status"] == "filter_no_match"
    assert result["data_freshness"]["wecom"]["is_stale"] is True
    assert "coverage_warning" in result


def test_stale_data_warning():
    fresh = ms._freshness({"fetched_at": "2020-01-01T00:00:00+08:00", "date_range_end": "2020-01-01"}, days=30)
    assert fresh["is_stale"] is True
    assert "空结果不代表" in fresh["message"]


def test_sanitize_standalone_secret():
    text = "token=TEST_ONLY&ok=1 access_token: SECRET_X"
    clean = sanitize_text(text)
    assert "TEST_ONLY" not in clean and "SECRET_X" not in clean
    assert "ok=1" in clean


def test_health_tool_real_data():
    result = json.loads(ms.get_data_health(platform="wecom"))
    item = result["platforms"][0]
    assert item["supports_change_monitoring"] is True
    assert item["mapped_interface_count"] >= 20
    assert item["latest_change_date"] == item["freshness"]["latest_change_date"]
    assert "last_successful_check_at" in item


def test_health_feishu_not_monitored():
    result = json.loads(ms.get_data_health(platform="feishu"))
    item = result["platforms"][0]
    assert item["supports_change_monitoring"] is False
    assert any("不支持接口变更" in n for n in item["integrity_notes"])
