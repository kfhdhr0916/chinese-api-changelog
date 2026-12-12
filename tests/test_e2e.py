"""端到端冒烟测试：通过 stdio 协议启动 MCP server 并调用跨平台工具。

用法：python tests/test_e2e.py
"""
from __future__ import annotations

import asyncio
import json
import pathlib
import sys

from fastmcp import Client
from fastmcp.client.transports.stdio import StdioTransport

ROOT = pathlib.Path(__file__).resolve().parents[1]


def _extract_text(result) -> str:
    """从 CallToolResult 中提取文本内容。"""
    parts = []
    for c in getattr(result, "content", []) or []:
        txt = getattr(c, "text", None)
        if txt:
            parts.append(txt)
    return "\n".join(parts)


async def main() -> None:
    transport = StdioTransport(
        command=sys.executable, args=["server/mcp_server.py"], cwd=str(ROOT)
    )
    async with Client(transport) as client:
        tools = await client.list_tools()
        print("=== 注册的工具 ===")
        for t in tools:
            print(f"  - {t.name}")

        print("\n=== search_docs(query=发送消息, platform=feishu) ===")
        r = await client.call_tool("search_docs", {"query": "发送消息", "platform": "feishu", "limit": 3})
        data = json.loads(_extract_text(r))
        print(f"total_matches={data['total_matches']}")
        assert data["total_matches"] >= 1, "飞书应能搜到「发送消息」相关文档"
        for d in data["results"]:
            print(f"  [{d['category']}] {d['title']} -> {d['url']}")

        print("\n=== search_changes(query=获取员工打卡规则) ===")
        r = await client.call_tool("search_changes", {"query": "获取员工打卡规则", "limit": 10})
        data = json.loads(_extract_text(r))
        print(f"total_matches={data['total_matches']}")
        assert data["total_matches"] >= 1, "按接口中文名应命中变更"
        titles = {c.get("api_title") for c in data["results"]}
        assert "获取员工打卡规则" in titles, "结果应带接口中文名 api_title"
        for c in data["results"][:3]:
            print(f"  [{c['platform']}] {c['date']} | {c['change_type']} | {c['api_title']}")

        print("\n=== search_changes(query=/cgi-bin/checkin/getcheckinoption) 按调用路径 ===")
        r = await client.call_tool("search_changes", {"query": "/cgi-bin/checkin/getcheckinoption", "limit": 10})
        data = json.loads(_extract_text(r))
        print(f"total_matches={data['total_matches']}")
        assert data["total_matches"] >= 1, "按完整调用路径应命中变更"
        assert all(c.get("path") == "/cgi-bin/checkin/getcheckinoption" for c in data["results"]), "结果应带调用路径 path"
        for c in data["results"][:2]:
            print(f"  [{c['platform']}] {c['date']} | {c['api_title']} | {c['path']}")

        print("\n=== search_changes(未命中诊断: /cgi-bin/checkin/getcheckinschedulist) ===")
        r = await client.call_tool("search_changes", {"query": "/cgi-bin/checkin/getcheckinschedulist", "limit": 10})
        data = json.loads(_extract_text(r))
        print(f"total_matches={data['total_matches']} diagnosis={data.get('diagnosis', {}).get('status')}")
        assert data["total_matches"] == 0
        assert data["diagnosis"]["status"] == "confirmed_interface_no_changes"

        print("\n=== get_stats() ===")
        r = await client.call_tool("get_stats", {})
        data = json.loads(_extract_text(r))
        names = {p["platform_name"] for p in data["platforms"]}
        assert "企业微信" in names and "飞书" in names, "应包含两个平台"
        for p in data["platforms"]:
            print(f"  {p['platform_name']}: docs={p['doc_count']} changes={p['change_count']} status={p['change_stream_status']}")

        print("\n=== search_changes(完整 URL + 敏感参数，应剔除) ===")
        r = await client.call_tool("search_changes", {"query": "https://qyapi.weixin.qq.com/cgi-bin/checkin/getcheckinoption?access_token=TEST_ONLY", "platform": "wecom", "limit": 10})
        text = _extract_text(r)
        data = json.loads(text)
        assert data["total_matches"] == 3
        assert "TEST_ONLY" not in text and "access_token" not in text

        print("\n=== get_data_health(platform=wecom) ===")
        r = await client.call_tool("get_data_health", {"platform": "wecom"})
        data = json.loads(_extract_text(r))
        assert data["platforms"][0]["supports_change_monitoring"] is True
        print(f"  mapped={data['platforms'][0]['mapped_interface_count']} latest={data['platforms'][0]['latest_change_date']}")

        print("\nALL E2E ASSERTIONS PASSED")


if __name__ == "__main__":
    asyncio.run(main())
