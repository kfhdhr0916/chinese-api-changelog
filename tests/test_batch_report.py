"""批量排查报告测试：路径规范化 / 凭据剔除 / 三类结果 / 报告头元信息 / 原始结果留档。

用法：python -m pytest tests/test_batch_report.py -v
"""
from __future__ import annotations

import json
import pathlib
import sys

ROOT = pathlib.Path(__file__).resolve().parents[1]
sys.path.insert(0, str(ROOT / "server"))

import batch_report as br  # noqa: E402


# ── 路径规范化 + 凭据剔除 ────────────────────────────────────────────────

def test_normalize_pure_path():
    assert br.normalize_path("/cgi-bin/checkin/getcheckinoption") == "/cgi-bin/checkin/getcheckinoption"


def test_normalize_strips_query_and_token():
    url = "https://qyapi.weixin.qq.com/cgi-bin/department/list?access_token=SECRET123&debug=1"
    out = br.normalize_path(url)
    assert out == "/cgi-bin/department/list"
    assert "access_token" not in out and "SECRET123" not in out


def test_normalize_bare_domain_and_no_slash():
    assert br.normalize_path("qyapi.weixin.qq.com/cgi-bin/user/get?access_token=x") == "/cgi-bin/user/get"
    assert br.normalize_path("cgi-bin/user/get") == "/cgi-bin/user/get"


def test_normalize_skips_comments_and_blanks():
    assert br.normalize_path("") is None
    assert br.normalize_path("   ") is None
    assert br.normalize_path("# 注释行") is None


def test_normalize_fragment():
    assert br.normalize_path("https://qyapi.weixin.qq.com/cgi-bin/x/y#frag") == "/cgi-bin/x/y"


# ── 三类结果分类 ────────────────────────────────────────────────────────

def test_query_path_changed():
    r = br.query_path("/cgi-bin/checkin/getcheckinoption")
    assert r["status"] == br.STATUS_CHANGED
    assert r["api_title"] == "获取员工打卡规则"
    assert r["total_matches"] == 3


def test_query_path_no_changes():
    r = br.query_path("/cgi-bin/checkin/getcheckinschedulist")
    assert r["status"] == br.STATUS_NO_CHANGES
    assert r["api_title"] == "获取打卡人员排班信息"


def test_query_path_unmapped():
    r = br.query_path("/cgi-bin/nonexistent/foo")
    assert r["status"] == br.STATUS_UNMAPPED
    assert r["api_title"] is None


# ── 报告头元信息（覆盖时间 / 核对时间未知）─────────────────────────────

def test_report_header_meta():
    meta = json.loads((ROOT / "data" / "wecom" / "index.json").read_text(encoding="utf-8"))["meta"]
    records = [
        br.query_path("/cgi-bin/checkin/getcheckinoption"),
        br.query_path("/cgi-bin/checkin/getcheckinschedulist"),
        br.query_path("/cgi-bin/nonexistent/foo"),
    ]
    report = br.build_report(records, meta)
    assert "数据覆盖时间" in report
    assert meta["date_range_start"] in report and meta["date_range_end"] in report
    assert "最近一次成功检查官方来源的时间：" in report
    if not (meta.get("last_checked_at") or meta.get("checked_at")):
        assert "未知" in report


def test_report_has_three_sections():
    meta = json.loads((ROOT / "data" / "wecom" / "index.json").read_text(encoding="utf-8"))["meta"]
    records = [
        br.query_path("/cgi-bin/checkin/getcheckinoption"),
        br.query_path("/cgi-bin/checkin/getcheckinschedulist"),
        br.query_path("/cgi-bin/nonexistent/foo"),
    ]
    report = br.build_report(records, meta)
    assert "## 一、查到变更" in report
    assert "## 二、路径已识别，但当前索引未收录变更" in report
    assert "## 三、路径尚未映射" in report


# ── 端到端：生成报告 + 原始结果，凭据不落盘 ─────────────────────────────

def test_generate_report_and_raw_no_credential(tmp_path):
    sample = ROOT / "examples" / "sample_paths.txt"
    out = tmp_path / "report.md"
    raw = tmp_path / "raw.json"
    stats = br.generate(sample, out, raw)
    assert stats["total"] == 7
    assert stats["changed"] == 3
    assert stats["no_changes"] == 2
    assert stats["unmapped"] == 2

    report_text = out.read_text(encoding="utf-8")
    raw_text = raw.read_text(encoding="utf-8")
    assert "SECRET_TOKEN_SHOULD_NOT_APPEAR" not in report_text
    assert "SECRET_TOKEN_SHOULD_NOT_APPEAR" not in raw_text
    assert "access_token" not in report_text

    raw_data = json.loads(raw_text)
    assert len(raw_data["records"]) == 7
    assert all("query_result" in r for r in raw_data["records"])
    assert raw_data["index_meta"]["platform"] == "wecom"
