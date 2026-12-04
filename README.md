# 中文 API 变更索引｜企业微信 API 变更查询与飞书文档检索（MCP）

**给 AI 编程助手用的中文 API 索引** —— 通过 MCP 查询企业微信 API 变更记录、检索飞书开放平台文档，结果可回溯到官方来源。

大模型训练数据有截止时间，不知道中文技术 API 的最新变更（比如某个字段从 `string` 改成 `int`、分页参数格式变了），AI Agent 帮开发者写企业集成代码时，会生成过时甚至不存在的 API 调用。本项目把「API 文档的变更」做成 Agent 能查、能订阅的开放数据层（Web4.0 / agent-native）。

> 数据不复制全文，只做**结构化索引 + 摘要 + 官方回链**，Agent 查完回到官方原文核对。

## 一句话怎么用

在任意接入本 MCP 的客户端里，直接问：

> 企业微信 `/cgi-bin/checkin/getcheckinoption` 有哪些已收录的变更？请给我日期和官方出处。

实测答案（`search_changes` 返回）：

| 日期 | 变更类型 | 说明 | 官方出处 |
|------|----------|------|----------|
| 2025-11-18 | 变更接口 | 获取员工打卡规则接口，新增返回大小周规则 | https://developer.work.weixin.qq.com/document/path/93262#14631 |
| 2024-07-26 | 变更接口 | 获取员工打卡规则接口，新增是否开启审批打卡字段 | 同上 |
| 2023-12-21 | 变更接口 | 获取员工打卡规则，自由上下班规则支持跨天、加班以及工作时长的设置 | 同上 |

再问一条飞书：

> 飞书「发送消息」相关文档有哪些？给我分类和官方链接。

`search_docs(query=发送消息, platform=feishu)` 返回 21 条，例如「[开发指南] 机器人菜单使用指南 → https://open.feishu.cn/document/client-docs/bot-v3/bot-customized-menu.md」。

## 平台接入状态

| 平台 | 数据 | 说明 |
|------|------|------|
| 企业微信 | **722 条 API 变更记录**（2021-06 ~ 2026-10） | 自抓官方 changelog，含接口中文名 / 调用路径 / doc_id / 官方回链 |
| 飞书 | **3165 条接口/文档索引**（52 分类） | 接入官方 `open.feishu.cn/llms.txt` 开放能力 |

两类数据要区分：**企业微信是「变更流」（哪个接口最近改了）**，**飞书是「文档索引」（有哪些文档、在哪）**。变更流是本项目的核心价值。

## 核心价值：变更流 + Breaking 预警

最值钱的产出不是全量文档镜像，而是**变更流**——让 Agent 知道「今天哪个接口变了、会不会影响代码」：

- 每天增量更新，字段级变更（`string` → `int` 这类）不需要秒级，每天足够；
- 官方 breaking change 会提前预告，据此做预警；
- Agent 写集成代码前先查「这个接口最近改没改」，避免生成过时调用。

对比一下「直接查官方」vs「先用本项目查再核对」：官方 changelog 页面原始 HTML 约 **1.8 MB**，Agent 得完整下载并解析 722 条再肉眼定位；本项目一次 MCP 调用 **约 14 ms** 直接返回该接口的 3 条结构化变更 + 官方回链，再点链接核对原文即可。

## 差异化：跨平台 × 开放协议

| 竞品 | 形态 | 局限 |
|------|------|------|
| SpecFusion | 闭源插件，数据锁在云端 | 20 平台 / 6.7 万篇中文文档，但不开放 |
| 微信 CodeBuddy | 内置 AI | 只喂微信自家文档，单平台封闭 |
| 飞书官方 llms.txt | 开源 CLI + llms.txt + MCP | 只做飞书自家，单平台（本项目「接入」而非「竞争」） |
| **本项目** | **开放数据层** | **跨平台 × llms.txt / MCP / 结构化 JSON，任何 Agent 可接** |

## 产品形态（数据服务是主体，网站是薄壳）

- **MCP server** —— Agent 主入口（`server/mcp_server.py`）
- **llms.txt + llms-full.txt** —— 开放标准，任何 Agent 直接读
- **结构化 JSON + JSON Schema** —— 程序 / 脚本直接调
- 薄网站 —— landing（`docs/index.html`）

## 快速开始

```bash
# 1. 安装依赖
pip install -r requirements.txt

# 2. 启动 MCP server（stdio，供 Claude/Cursor/WorkBuddy 等接入）
python server/mcp_server.py

# 3. 端到端冒烟测试
python tests/test_e2e.py
```

MCP 客户端配置示例（Claude Desktop / Cursor / WorkBuddy）：

```json
{
  "mcpServers": {
    "cn-api-data": {
      "command": "python",
      "args": ["server/mcp_server.py"],
      "cwd": "/path/to/chinese-api-changelog"
    }
  }
}
```

MCP 工具：

- `search_changes` —— 按**接口中文名 / 完整调用路径 / 短名 / 模块 / 变更类型 / 日期**查询变更，回答「某接口最近改了没」。未命中时返回 `diagnosis`，区分「已确认接口但无变更」「路径未建立映射」「无匹配」。
- `search_docs` —— 跨平台搜索「接口/文档」索引，找到某 API 的官方文档入口。
- `get_latest_changes` —— 最近 N 天变更。
- `get_stats` —— 数据统计概览。

### 按调用路径查询（企业微信 20 接口试点）

`search_changes` 支持输入完整调用路径或短名，例如：

```
/cgi-bin/checkin/getcheckinoption   → 命中 3 条变更
getcheckinoption                    → 等价
获取员工打卡规则                     → 等价（接口中文名）
/cgi-bin/checkin/getcheckinschedulist → 0 条，diagnosis=confirmed_interface_no_changes
/cgi-bin/xxx/nonexistent            → 0 条，diagnosis=path_not_mapped
```

路径映射数据在 `data/wecom/api_paths.json`（`doc_id → 接口中文名 / 调用路径 / 官方文档 URL`）。

## 目录结构

```
server/mcp_server.py       # FastMCP server（跨平台，Agent 主入口）
data/wecom/
  index.json               # 企业微信统一索引（722 条变更）
  index.schema.json        # PlatformIndex JSON Schema
  api_paths.json           # 20 个接口的调用路径映射（试点）
data/feishu/index.json     # 飞书统一索引（3165 条文档）
data/feishu/index.schema.json
llms.txt / llms-full.txt   # 开放标准，供 Agent 直接读
tests/                     # 回归测试 + 端到端冒烟测试
docs/index.html            # landing（给人看的薄壳）
```

> 说明：索引由离线解析引擎生成（闭源），本仓库只公开 **MCP 壳 + 预生成索引数据 + schema + 测试**，保证「数据可查、可回溯、可复现」。

## 合规红线

- **只做检索层**：结构化索引 + 摘要 + 回链官方文档；**不做复制层**（完整镜像、转售全文）。
- 绝不碰非公开 API、登录态、逆向工程、签名破解。
- 注意微信运营规范 12.4.4「未经腾讯允许，不得出售、转让或转授 API/工具」——抓公开文档做索引可以，转售/镜像不行。

## Roadmap

- [x] 企业微信 changelog 抓取 + 解析 + 结构化 JSON + llms.txt + MCP（MVP）
- [x] 飞书：接入官方 llms.txt，映射到统一 schema（验证「接官方开放能力」路径）
- [x] 企业微信 20 个真实接口调用路径试点（按路径 / 中文名 / 短名查询变更）
- [ ] 复制自抓管道到钉钉、微信小程序、拼多多等
- [ ] 订阅推送接入 + 全量文档 diff（捕捉 changelog 漏记的字段级变化）
- [ ] Breaking change 预警
- [ ] REST API + 注册计费 dashboard

## License

[MIT](./LICENSE)（数据版权归各平台官方所有，本项目仅做公开信息的索引与摘要）
