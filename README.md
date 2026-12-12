# 中文 API 变更索引｜企业微信 API 变更查询与飞书文档检索（MCP）

**查企业微信 API 更新日志**：输入调用路径，就能列出这个接口改过哪些字段、每次更新的日期和官方出处；也支持飞书文档检索。通过 MCP 供 AI 编程助手调用。

你在维护企业微信集成时，可能想问：**「`/cgi-bin/checkin/getcheckinoption` 这个接口以前改过哪些字段？给我日期和官方出处。」** 本项目让 AI 助手直接回答这个问题——不用它为难，也不用你翻 1.8 MB 的官方更新日志逐条找。

## 开发者怎么用：提问 → 输入 → 得到

**① 怎么提问**（在接入本 MCP 的 AI 客户端里，用大白话即可）

> 企业微信 `/cgi-bin/checkin/getcheckinoption` 有哪些已收录的变更？请给我日期和官方出处。

**② 输入什么**：接口调用路径 `/cgi-bin/checkin/getcheckinoption`（也接受完整 URL，会自动剔除 `access_token` 等查询参数）。

**③ 得到什么**（AI 调用 `search_changes(query=/cgi-bin/checkin/getcheckinoption)` 的实测返回）：

| 日期 | 变更类型 | 说明 | 官方出处 |
|------|----------|------|----------|
| 2025-11-18 | 变更接口 | 获取员工打卡规则接口，新增返回大小周规则 | https://developer.work.weixin.qq.com/document/path/93262#14631 |
| 2024-07-26 | 变更接口 | 获取员工打卡规则接口，新增是否开启审批打卡字段 | https://developer.work.weixin.qq.com/document/path/93262#14631 |
| 2023-12-21 | 变更接口 | 获取员工打卡规则，自由上下班规则支持跨天、加班以及工作时长的设置 | https://developer.work.weixin.qq.com/document/path/93262#14631 |

三条都带接口名「获取员工打卡规则」、日期、变更说明和官方回链，点开出处即可核对原文。

**飞书文档检索**同理：提问「飞书『发送消息』相关文档有哪些？给我分类和官方链接。」→ 输入 `search_docs(query=发送消息, platform=feishu)` → 得到 21 条，例如「[开发指南] 机器人菜单使用指南 → https://open.feishu.cn/document/client-docs/bot-v3/bot-customized-menu.md」。

> 数据不复制全文，只做**结构化索引 + 摘要 + 官方回链**，查完回到官方原文核对。

## 当前覆盖范围（以已收录数据为准）

| 平台 | 已实现能力 | 数据范围 |
|------|-----------|----------|
| 企业微信 | **按调用路径查 API 更新日志**：接口名 / 变更日期 / 摘要 / 官方出处；批量清单排查；数据健康查询 | 722 条变更（2021-06-03 ~ 2026-10-19）；**150 个接口已用官方文档确认调用路径**，每条路径唯一 |
| 飞书 | **文档检索**：按关键词找到接口/文档的官方入口 | 3165 条文档索引（52 分类）；**未收录变更记录，不支持按路径查变更** |

- **企业微信路径映射覆盖 150 个已确认接口**（清单见 `data/wecom/api_paths.json`，仅 `verified=true` 条目参与精确路径匹配）。这些接口可以输入 `/cgi-bin/...` 路径直接查变更；其它路径会明确返回「路径尚未映射」，不会静默返回空。未核实候选不会冒充已覆盖接口。
- **飞书已支持的是文档检索**（`search_docs`）：告诉你某个 API 有哪些文档、官方链接在哪；**飞书不监测变更流**，无法回答「这个接口改过哪些字段」。
- 两类数据别混用：企业微信 = 变更流（哪个接口最近改了），飞书 = 文档索引（有哪些文档、在哪）。

> **当前更新方式（V0.2）**：维护者私有管道支持企业微信更新日志检查、飞书 llms.txt 分类更新、内容 diff、失败保护和原子发布；每日北京时间 03:00 的 Windows 任务计划/macOS launchd 配置已提供。**本轮已实际手动运行成功，但尚未启用系统定时任务，也未提供订阅推送**。公开仓库只包含预生成索引与查询工具，不包含抓取引擎或原始缓存。数据覆盖区间、最近成功检查时间与最新变更日期分别记录，不能混为一谈。

## 核心价值：变更流（含规划中的 Breaking 预警）

最值钱的产出不是全量文档镜像，而是**变更流**——让 Agent 知道「哪个接口改了、会不会影响代码」：

- 按快照增量生成（当前为手动触发，非每日自动）；字段级变更（`string` → `int` 这类）不需要秒级；
- Agent 写集成代码前先查「这个接口最近改没改」，避免生成过时调用；
- Breaking change 预警、订阅推送仍在 Roadmap 规划中，**当前尚未提供**。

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

# 4. 批量接口清单排查（详见下方「批量接口清单排查」）
python server/batch_report.py examples/sample_paths.txt -o examples/sample_report.md --raw-out examples/sample_raw.json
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
- `get_data_health` —— 查询最近成功检查时间、最新变更日期、数据年龄、更新失败、完整性提示，以及是否支持变更监测。

### 按调用路径查询（企业微信 150 个已确认接口）

以下六种输入均精确识别「获取员工打卡规则」，返回同一组 3 条变更：

```
/cgi-bin/checkin/getcheckinoption
cgi-bin/checkin/getcheckinoption
getcheckinoption
https://qyapi.weixin.qq.com/cgi-bin/checkin/getcheckinoption
https://qyapi.weixin.qq.com/cgi-bin/checkin/getcheckinoption?access_token=TEST_ONLY
获取员工打卡规则
```

完整 URL 的查询参数和片段会在解析前剔除，`access_token`、`secret`、`token` 等不会进入返回内容。完整路径与短名只做精确匹配；相似路径（如 `getcheckinoptionX`）不会被误确认。短名对应多个接口时返回候选项。

```
/cgi-bin/checkin/getcheckinschedulist → 0 条，diagnosis=confirmed_interface_no_changes
/cgi-bin/xxx/nonexistent            → 0 条，diagnosis=path_not_mapped
飞书 search_changes                 → diagnosis=not_monitored（仅文档检索）
最近 30 天但快照过旧                 → coverage_warning + data_freshness
```

路径映射数据在 `data/wecom/api_paths.json`（`doc_id → 接口中文名 / 调用路径 / 官方文档 URL`）。

## 批量接口清单排查（企业微信试用）

给维护企业微信集成的开发者用：一次提交多条接口路径，拿到一份看得懂、能核对的中文 Markdown 报告。

**可复制运行命令**（拿到客户的接口清单后，把 `清单.txt` 换成你的文件路径即可）：

```bash
python server/batch_report.py 清单.txt -o 排查报告.md --raw-out 原始结果.json
```

- 输入文件：每行一条接口路径，接受纯路径（`/cgi-bin/checkin/getcheckinoption`）或完整 URL（含 `access_token` 的查询串会被**自动剔除**，不会进入报告或日志）。
- `--raw-out`（可选但建议）：保留每条接口的原始查询 JSON，用于补充映射前后对比覆盖率。
- 报告分三类清楚呈现：**① 查到变更**（接口名 / 变更日期 / 摘要 / 官方回链）、**② 路径已识别但当前索引未收录变更**、**③ 路径尚未映射**；开头标明数据覆盖时间与「最近一次成功核对官方来源的时间」（无核对记录时如实写「未知」）。
- 示例：清单 `examples/sample_paths.txt`、报告 `examples/sample_report.md`、原始结果 `examples/sample_raw.json`（覆盖上述三类，并演示带 `access_token` 的 URL 剔除）。

**拿到真实清单后的覆盖率流程**：

```bash
# 1) 第一次查询：保留原始结果作为基线
python server/batch_report.py 客户清单.txt -o 首次报告.md --raw-out 首次原始结果.json
# 2) 针对报告第三类「尚未映射」的路径，补充 data/wecom/api_paths.json 的映射
# 3) 重新生成，对比首次原始结果.json，衡量当前版本实际覆盖率
python server/batch_report.py 客户清单.txt -o 复核报告.md --raw-out 复核原始结果.json
```

## 目录结构

```
server/mcp_server.py       # FastMCP server（跨平台，Agent 主入口）
server/batch_report.py     # 批量接口清单排查 CLI（复用 search_changes，输出中文报告）
data/wecom/
  index.json               # 企业微信统一索引（722 条变更）
  index.schema.json        # PlatformIndex JSON Schema
  api_paths.json           # 150 个已确认接口的调用路径映射（含待核实候选）
data/feishu/index.json     # 飞书统一索引（3165 条文档）
data/feishu/index.schema.json
examples/
  sample_paths.txt         # 批量清单样本（含三类结果 + 带 token 的 URL）
  sample_report.md         # 示例报告
  sample_raw.json          # 示例原始结果（用于覆盖率对比）
llms.txt / llms-full.txt   # 开放标准，供 Agent 直接读
tests/                     # 回归 + MCP 壳 + 批量报告 + 端到端测试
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
- [x] 企业微信 150 个官方文档确认接口映射（按路径 / 中文名 / 短名精确查询变更）
- [x] 批量接口清单排查报告（一次多条路径、凭据剔除、三类结果、原始结果留档）
- [ ] 复制自抓管道到钉钉、微信小程序、拼多多等
- [ ] 订阅推送接入 + 全量文档 diff（捕捉 changelog 漏记的字段级变化）
- [ ] Breaking change 预警
- [ ] REST API + 注册计费 dashboard

## License

[MIT](./LICENSE)（数据版权归各平台官方所有，本项目仅做公开信息的索引与摘要）
