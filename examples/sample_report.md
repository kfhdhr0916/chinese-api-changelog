# 企业微信接口清单排查报告

> 本报告由 `chinese-api-changelog` 批量查询生成，仅收录官方公开文档的索引与摘要，所有结论均给出官方回链供核对。

## 数据说明

- 数据覆盖时间：2021-06-03 ~ 2026-10-19（索引收录的变更日期范围）
- 数据抓取时间：2026-12-04T22:55:31.495830+08:00（官方 changelog 快照抓取时刻）
- 索引生成时间：2026-12-04T23:55:06.259059+08:00
- 最近一次成功核对官方来源的时间：**未知**。当前索引仅记录数据抓取与生成时刻，未记录独立的官方来源核对动作；下方每条结论均给出官方回链，供逐条人工核对。
- 数据来源：https://developer.work.weixin.qq.com/document/path/93262

本次共查询 **7** 条接口：查到变更 3 条 · 路径已识别但索引未收录 2 条 · 路径尚未映射 2 条。

---

## 一、查到变更（3）

### 1.1 `/cgi-bin/checkin/getcheckinoption`

- 识别接口名：获取员工打卡规则
- 官方文档：https://developer.work.weixin.qq.com/document/path/94204
- 已收录变更：3 条

| 日期 | 变更类型 | 摘要 | 官方出处 |
|------|----------|------|----------|
| 2025-11-18 | 变更接口 | 获取员工打卡规则接口，新增返回大小周规则 | [官方原文](https://developer.work.weixin.qq.com/document/path/93262#14631) |
| 2024-07-26 | 变更接口 | 获取员工打卡规则接口，新增是否开启审批打卡字段 | [官方原文](https://developer.work.weixin.qq.com/document/path/93262#14631) |
| 2023-12-21 | 变更接口 | 获取员工打卡规则，自由上下班规则支持跨天、加班以及工作时长的设置 | [官方原文](https://developer.work.weixin.qq.com/document/path/93262#14631) |

### 1.2 `/cgi-bin/oa/schedule/add`

- 识别接口名：创建日程
- 官方文档：https://developer.work.weixin.qq.com/document/path/93730
- 已收录变更：8 条

| 日期 | 变更类型 | 摘要 | 官方出处 |
|------|----------|------|----------|
| 2023-08-02 | 变更接口 | 创建日程，支持设置为全天日程，以及多次提醒 | [官方原文](https://developer.work.weixin.qq.com/document/path/93262#26903) |
| 2023-05-19 | 变更接口 | 日程参与者上限提升至1000人，日程描述上限提升至1000个字符 | [官方原文](https://developer.work.weixin.qq.com/document/path/93262#26903) |
| 2022-12-01 | 变更接口 | 新增日程管理员，不再支持组织者相关字段，不再支持发起群聊、非参与者主动加入日程 | [官方原文](https://developer.work.weixin.qq.com/document/path/93262#26903) |
| 2022-10-09 | 变更接口 | 支持使用op_mode和op_start_time来更新和修改重复日程 | [官方原文](https://developer.work.weixin.qq.com/document/path/93262#26903/更新日程) |
| 2022-10-09 | 变更接口 | 支持设置仅日程组织人可创建群聊，从而避免参与人误操作创建群聊 | [官方原文](https://developer.work.weixin.qq.com/document/path/93262#26903) |
| 2022-03-12 | 变更接口 | 更新日程接口，支持传入skip_attendees参数，以避免覆盖参与者列表 | [官方原文](https://developer.work.weixin.qq.com/document/path/93262#26903/更新日程) |
| 2022-01-10 | 新增接口 | 可以增加日程的参与者 | [官方原文](https://developer.work.weixin.qq.com/document/path/93262#26903/新增日程参与者) |
| 2022-01-10 | 新增接口 | 可以删除日程的部分参与者 | [官方原文](https://developer.work.weixin.qq.com/document/path/93262#26903/删除日程参与者) |

### 1.3 `/cgi-bin/department/list`

- 识别接口名：获取部门列表
- 官方文档：https://developer.work.weixin.qq.com/document/path/90138
- 已收录变更：2 条

| 日期 | 变更类型 | 摘要 | 官方出处 |
|------|----------|------|----------|
| 2021-11-19 | 变更接口 | 获取部门列表接口，返回“部门负责人” | [官方原文](https://developer.work.weixin.qq.com/document/path/93262#10093) |
| 2021-08-18 | 新增接口 | 获取部门列表，增加敏感字段授权 | [官方原文](https://developer.work.weixin.qq.com/document/path/93262#10093) |

## 二、路径已识别，但当前索引未收录变更（2）

### 2.1 `/cgi-bin/checkin/getcheckinschedulist`

- 识别接口名：获取打卡人员排班信息
- 官方文档：https://developer.work.weixin.qq.com/document/path/94208
- 结论：路径已建立映射，但当前索引（2021-06-03 ~ 2026-10-19）中无该接口的变更记录。这不等于官方从未变更，仅表示本次索引未收录。

### 2.2 `/cgi-bin/meeting/cancel`

- 识别接口名：取消预约会议
- 官方文档：https://developer.work.weixin.qq.com/document/path/93709
- 结论：路径已建立映射，但当前索引（2021-06-03 ~ 2026-10-19）中无该接口的变更记录。这不等于官方从未变更，仅表示本次索引未收录。

## 三、路径尚未映射（2）

### 3.1 `/cgi-bin/nonexistent/foo`

- 识别接口名：（未识别）
- 结论：该路径尚未建立接口映射，当前无法判断是否有变更。请补充 `data/wecom/api_paths.json` 中的路径映射后重查。

### 3.2 `/cgi-bin/应变接口/未知`

- 识别接口名：（未识别）
- 结论：该路径尚未建立接口映射，当前无法判断是否有变更。请补充 `data/wecom/api_paths.json` 中的路径映射后重查。

---

> 覆盖率说明：收到真实清单后，请先保留第一次查询的原始结果（--raw-out），再针对第三类补充路径映射并重新生成报告，两次对比即可衡量当前版本的实际覆盖情况。
