# 小步学伴：新增错题 V1 实施计划

> **For Hermes:** Use subagent-driven-development skill to implement this plan task-by-task.

**Goal:** 在现有本地网页中加入“上传 → 初判草稿 → 孩子确认 → 知识点建议 → 进入复习队列”的可运行闭环。

**Architecture:** 使用 Python 标准库 HTTP 服务提供静态网页与一个本地 JSON API；不引入数据库或云端账号。上传图片与确认记录保存到项目的 `intake_data/`，浏览器通过 API 读取和提交。AI 自动识别/判错在 V1 中明确标为“待 AI 处理”的可追溯草稿，不伪造识别结果；可通过用户填写/确认形成正式学习记录。

**Tech Stack:** Python 3 标准库（`http.server`、`json`、`uuid`、`pathlib`）、HTML/CSS/原生 JavaScript、现有 Excel→JSON 导出脚本、pytest。

---

## V1 边界

- 支持单张/多张图片上传，保留原图与来源信息。
- 上传后创建逐张“待 AI 处理”草稿；用户可填写学科、题号/位置、题目摘要、孩子作答、初判、理解状态、错因、知识点。
- 学科与知识点是“建议/确认”字段；新知识点进入待家长确认队列，不自动并入正式标签字典。
- 只有用户选择“进入学习档案”时，记录才成为复习候选；当前 V1 将其写入本地 JSON 队列，不直接篡改既有 Excel。
- 自动 OCR、自动题目切分和 AI 判错不在 V1 伪实现；草稿状态会清楚标记为“待 AI 处理”。

## Task 1: 建立 API 服务与数据目录

**Files:**
- Create: `intake_server.py`
- Create: `intake_data/records.json`
- Create: `intake_data/uploads/.gitkeep`
- Test: `tests/test_intake_server.py`

1. 编写失败测试：健康检查返回服务状态；空记录列表返回数组。
2. 运行 `pytest tests/test_intake_server.py -q`，确认因模块缺失失败。
3. 实现最小 HTTP API：`GET /api/intake/records`、`POST /api/intake/upload`、`POST /api/intake/confirm`。
4. 重跑测试。

## Task 2: 实现上传与确认规则

**Files:**
- Modify: `intake_server.py`
- Test: `tests/test_intake_server.py`

1. 添加失败测试：上传的图片类型和文件被保存、生成“待 AI 处理”草稿；确认错误时要求知识点与理解状态；新知识点进入 `pending_tags`。
2. 运行测试确认失败。
3. 实现数据验证、路径安全检查、记录创建、任务候选创建。
4. 重跑测试。

## Task 3: 增加“新增错题”网页页面

**Files:**
- Modify: `化学学习小助手.html`

1. 新增导航项与四步式界面：上传、AI 草稿、孩子确认、归类结果。
2. 调用本地 API：显示上传记录、编辑确认字段、提交确认、显示“已进入学习队列”或“待家长确认新知识点”。
3. 明确显示 V1 的 AI 边界：上传后不会假装自动识别，而显示“待 AI 处理/请确认”。

## Task 4: 集成验证

1. 执行 `pytest tests/ -q`。
2. 启动 `python3 intake_server.py`。
3. 用 HTTP 请求上传一张测试图，再提交确认，验证记录文件与 API 返回。
4. 通过网页服务请求 HTML 与 API，确认外部页面可读取。
5. 报告限制：无 OCR/自动判错，正式接入 AI 后再替换草稿处理器。

## 验收标准

- 上传资料不丢失原图、能追溯来源。
- 记录不会因 AI 不确定而被自动判错。
- 孩子可确认“做错/没做/猜对但不稳/已掌握/待确认”，并选择现有错因标签。
- 新知识点不会直接污染正式知识地图。
- 确认进入学习档案的题会生成可见的复习候选项。
- 原始 Excel 与历史档案不被修改。
