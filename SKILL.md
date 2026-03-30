---
name: token-saver
version: 2.3.0
description: "Token Saver — OpenClaw token cost reduction guide: auto-diagnoses usage on first activation, confirms setup with user, delivers prioritized recommendations, and optionally installs ecosystem tools. Zero external Skill dependencies, works out of the box."
author: "Woody"
license: "MIT"
tags: ["token", "cost", "performance", "heartbeat", "scripting", "universal", "beginner-friendly", "interactive"]
requires:
  openclaw: ">=2026.3"
  tools: ["exec", "read", "write", "message"]
  skills: []
---

<!--
  Token Saver Skill
  ─────────────────────────────────────────────────────────
  Copyright (c) 2026 Woody. All rights reserved.

  Designed and developed by Woody
  First released : 2026-03-29
  Current version: 2.3.0
  License        : MIT

  Permission is hereby granted, free of charge, to any person
  obtaining a copy of this skill and associated scripts, to use,
  copy, modify, merge, publish, distribute, sublicense, and/or
  sell copies, subject to the following condition:

  The above copyright notice and this permission notice shall be
  included in all copies or substantial portions of the software.

  THE SOFTWARE IS PROVIDED "AS IS", WITHOUT WARRANTY OF ANY KIND.
  ─────────────────────────────────────────────────────────
-->

# Token Saver Skill  v2.3.0

> **给 Agent 的执行指令**：每次用户要求"激活 / 应用 / 检查 Token 优化"时，按本文件的「激活流程」顺序执行，不要跳过步骤。

---

## ① 激活流程（首次或按需执行）

Agent 读到本 Skill 后，按以下步骤顺序执行：

### 步骤 A：运行诊断脚本，获取基线数据

```
exec("python3 ~/.openclaw/workspace/skills/token-saver/scripts/token_stats.py --days 7 2>&1")
```

同时获取工作区文件大小：

```
exec("wc -c ~/.openclaw/workspace/SOUL.md ~/.openclaw/workspace/AGENTS.md ~/.openclaw/workspace/MEMORY.md ~/.openclaw/workspace/HEARTBEAT.md ~/.openclaw/workspace/TOOLS.md 2>/dev/null || echo '部分文件不存在'")
```

### 步骤 B：向用户确认基本配置（必须）

将诊断结果整理后，向用户提出以下问题（可合并为一条消息发送）：

1. **你使用的消息渠道是哪些？**（Telegram / 飞书 / 其他，可多选）
2. **你的 Agent 主要用途是什么？**（个人助理 / 团队通知 / 代码开发 / 定时任务 / 其他）
3. **你目前有几个 cron job？HEARTBEAT.md 中有几个定时任务？**
4. **你是否已安装 QMD 或其他 Token 优化工具？**（已安装 / 未安装 / 不清楚）
5. **费用报告使用哪种货币？**（人民币 CNY / 美元 USD）
   - 若选 CNY，**当前参考汇率是多少？**（例：7.25，不确定可直接回复"用默认"）

示例发送格式：
```
你好！我刚刚完成了 Token 用量诊断，结果如下：

[粘贴 token_stats.py 输出]
[粘贴工作区文件大小]

为了给你提供精准建议，请回答以下问题：
1. 你使用哪些消息渠道？（Telegram / 飞书 / 其他）
2. Agent 主要用途？（个人助理 / 团队通知 / 定时任务 / 其他）
3. 目前有几个 cron job / HEARTBEAT 任务？
4. 是否已安装 QMD 等 Token 优化工具？
5. 费用报告用哪种货币？（CNY 人民币 / USD 美元）
   选 CNY 请告知汇率，或直接回复"默认"（当前默认：7.25）
```

收到用户回答后，**立即执行步骤 B1**，写入货币配置。

### 步骤 B1：写入货币偏好配置（收到用户回答后执行）

根据用户对第 5 题的回答写入 config.json，**所有后续费用显示都将统一使用此配置**：

```bash
# 若用户选择 CNY（例：汇率 7.25）
exec("python3 ~/.openclaw/workspace/skills/token-saver/scripts/skill_config.py set --currency CNY --fx-rate 7.25 2>&1")

# 若用户选择 USD
exec("python3 ~/.openclaw/workspace/skills/token-saver/scripts/skill_config.py set --currency USD 2>&1")

# 若用户回复"默认"（不修改已有设置，仅查看当前值）
exec("python3 ~/.openclaw/workspace/skills/token-saver/scripts/skill_config.py show 2>&1")
```

> **注意**：汇率会随市场波动。建议用户每季度更新一次，或在感觉数据偏差较大时告知 Agent 重新设置。Agent 每次输出周报时，会在报告首行显示当前生效的货币和汇率，便于用户发现过期数据。

### 步骤 C：执行任何修改前，必须先备份

**这是强制规则，不可跳过**：在对用户的任何工作区文件（SOUL.md、HEARTBEAT.md、AGENTS.md、openclaw.json 等）做任何修改之前，必须：

**1. 创建备份**

```bash
exec("python3 ~/.openclaw/workspace/skills/token-saver/scripts/backup.py pre-change 2>&1")
```

`backup.py` 会将当前所有工作区核心文件快照到：
```
~/.openclaw/workspace/skills/token-saver/backups/
  └── YYYYMMDD_HHMMSS/
        ├── SOUL.md
        ├── AGENTS.md
        ├── MEMORY.md
        ├── HEARTBEAT.md
        ├── TOOLS.md
        └── openclaw.json（如有）
```

**2. 向变更日志写入本次操作计划**

```bash
exec("python3 ~/.openclaw/workspace/skills/token-saver/scripts/backup.py log '计划修改内容摘要' 2>&1")
```

**3. 修改完成后告知用户可回滚**

修改完毕后，**必须**向用户发送如下提示（内容中填入实际备份 ID）：

```
✅ 已完成以下修改：
  · [具体改了什么文件的什么内容]

📦 修改前备份 ID：YYYYMMDD_HHMMSS
如果效果不理想，随时告诉我「回滚到 YYYYMMDD_HHMMSS」即可恢复。
```

**4. 回滚操作（用户要求时执行）**

```bash
exec("python3 ~/.openclaw/workspace/skills/token-saver/scripts/backup.py restore YYYYMMDD_HHMMSS --scope all 2>&1")
```

`restore` 支持两种范围：`--scope all`（全量回滚）与 `--scope config`（仅回滚 openclaw.json / models.json）。

---

### 步骤 E：根据用户回答，生成个性化行动计划

根据以下规则匹配建议：

| 用户情况 | 优先推荐 |
|---------|---------|
| MEMORY.md > 2000 tokens | [必须] 安装 QMD（见维度 0 安装命令） |
| heartbeat 费用占比 > 50% | [必须] 心跳优化（见维度 2） |
| 有固定时间 cron/HEARTBEAT 任务 | [必须] 脚本化替换（见维度 3） |
| 工作区 MD 合计 > 5KB | [建议] 工作区精简（见维度 1） |
| 未安装 memory-hygiene | [建议] 安装 memory-hygiene |
| models.json 缺少 cost 字段 | [建议] 运行 model_pricing.py --check 并填充价格 |

将建议分为三档输出给用户：
- **🔴 必须做（影响大）**
- **🟡 建议做（中等收益）**
- **⚪ 可选（锦上添花）**

### 步骤 F：询问是否需要协助安装推荐工具

```
以上建议中，是否需要我帮你安装 QMD、memory-hygiene 等工具？
回复"帮我安装 QMD"或"跳过"即可。
```

若用户确认安装，使用 `tool_manager.py` 执行（含自动备份 + 验证 + 失败自动回滚）：

```bash
exec("python3 ~/.openclaw/workspace/skills/token-saver/scripts/tool_manager.py install qmd --allow-global 2>&1")
```

安装完成后，告知用户备份 ID（tool_manager 会打印），并说明可随时卸载还原。

> **交互原则（强制）**：所有可能改变系统状态的操作（安装、卸载、回滚、全局安装）都必须先在对话中让用户确认，再执行带参数命令；脚本本身不再使用阻塞式 `input()`。

### 标准确认话术模板（可直接复制）

以下模板用于“先确认、后执行”的所有关键动作。Agent 可以原样发送，再把用户选择映射为命令参数。

**模板 A：安装前确认（普通工具）**

```text
我准备为你安装「<工具名>」，会执行以下动作：
1) 自动创建备份快照
2) 安装并写入对应配置
3) 运行健康验证；若失败自动回滚

请确认是否继续？
回复：
- 确认安装
- 取消
```

**模板 B：全局安装前确认（如 QMD）**

```text
我准备安装「<工具名>」，该操作需要全局安装（可能影响系统环境与其他项目）。

风险提示：
- 可能改动全局 PATH 或工具版本
- 与现有全局包产生冲突

请选择：
1) 继续（允许全局安装）
2) 取消

若你确认继续，我将使用参数：--allow-global
```

**模板 C：卸载前确认（回滚策略）**

```text
我准备卸载「<工具名>」。请选择卸载后的回滚策略：

- safe（推荐）：仅回滚 openclaw.json / models.json
- full：全量回滚到安装前快照
- none：只卸载，不回滚

请回复：safe / full / none / 取消
```

**模板 D：异常修复确认（健康检查失败）**

```text
检测到「<工具名>」健康检查失败，建议执行“卸载 + safe 回滚配置”。

将执行：
tool_manager.py uninstall <工具名> --restore-mode safe

是否现在修复？
回复：立即修复 / 稍后处理
```

**模板 E：models.json 写入价格前确认**

```text
我准备写入 models.json 的价格字段（基于官方定价页与当前汇率设置）。

将执行：
1) 备份配置
2) 预览变更（--dry-run）
3) 写入变更（--fill）

请确认是否继续？
回复：确认写入 / 取消
```

**模板 F：回滚执行后结果回执**

```text
已完成回滚。
- 回滚模式：<safe/full>
- 备份 ID：<YYYYMMDD_HHMMSS>
- 恢复文件：<文件列表>

如果你希望，我可以继续做一次健康检查并汇报结果。
```

---

## ② 日常触发规则

以下情况 Agent 应主动引用本 Skill：

- 用户说"Token 怎么这么贵"、"感觉很慢"、"帮我省钱"
- 发现某次任务 Token 消耗超过 10,000（单次）
- 心跳执行时发现有任务已连续 3 天以相同逻辑重复执行
- 每周一执行一次 `token_stats.py` 周报后，发现同比增幅 > 50%
- Agent 启动后发现某个已安装的生态工具报错或行为异常，自动运行 `tool_manager.py health`
- 用户报告"装了 QMD 但效果不对"、"装了 xx 之后 xx 不正常"等，立即运行 `tool_manager.py verify <工具名>`，确认后执行卸载还原

---

## 维度 0：生态工具（可选安装）

以下工具由 OpenClaw 社区提供，**均为可选**，安装后效果显著。本 Skill 不依赖它们，但发现用户适合时会主动推荐。

**所有安装/卸载操作必须通过 `tool_manager.py` 完成**，不要手动执行 `bun install` 或 `openclaw skills install`。原因：tool_manager 会在安装前自动备份，安装后自动验证，失败时自动回滚，并记录状态供后续健康检查使用。

### 工具列表

| 工具名 | 节省幅度 | 适用场景 |
|--------|---------|---------|
| `qmd` | ~90% | MEMORY.md > 2000 tokens |
| `memory-hygiene` | 30-40% | Agent 长期运行、记忆文件 > 100 个 |
| `prompt-guard` | ~70% | 对外服务 / 多用户环境 |
| `memory-search` | 50-60% | 轻量替代 QMD（内置，无需下载） |
| `token-saver` | 70%+ | 高频调用、长 workflow |

### 安装

```bash
# 查看当前所有工具安装状态
exec("python3 ~/.openclaw/workspace/skills/token-saver/scripts/tool_manager.py list 2>&1")

# 安装指定工具（含自动备份 + 验证，失败自动回滚）
exec("python3 ~/.openclaw/workspace/skills/token-saver/scripts/tool_manager.py install qmd --allow-global 2>&1")
exec("python3 ~/.openclaw/workspace/skills/token-saver/scripts/tool_manager.py install memory-hygiene 2>&1")
exec("python3 ~/.openclaw/workspace/skills/token-saver/scripts/tool_manager.py install prompt-guard 2>&1")
exec("python3 ~/.openclaw/workspace/skills/token-saver/scripts/tool_manager.py install memory-search 2>&1")
exec("python3 ~/.openclaw/workspace/skills/token-saver/scripts/tool_manager.py install token-saver 2>&1")
```

### 验证与健康检查

安装完成后，以及每周一 Token 周报时，自动执行健康检查：

```bash
# 检查所有已安装工具是否正常运行
exec("python3 ~/.openclaw/workspace/skills/token-saver/scripts/tool_manager.py health 2>&1")

# 单独验证某个工具
exec("python3 ~/.openclaw/workspace/skills/token-saver/scripts/tool_manager.py verify qmd 2>&1")
```

健康检查会输出每个工具的状态（✅ 健康 / ⚠️ 异常），异常时自动给出修复建议。

### 卸载与还原

若工具造成问题，或用户希望还原安装前状态：

```bash
# 卸载并按参数执行回滚策略（推荐 safe）
exec("python3 ~/.openclaw/workspace/skills/token-saver/scripts/tool_manager.py uninstall qmd --restore-mode safe 2>&1")
```

执行前先问用户：
- `safe`：只回滚 `openclaw.json` / `models.json`（推荐）
- `full`：全量回滚到备份快照
- `none`：只卸载不回滚

卸载流程：
1. 运行工具自带卸载命令
2. 从 `openclaw.json` 移除相关配置键
3. 按用户确认的 `--restore-mode` 执行回滚（非交互，无阻塞）

---

## 维度 1：工作区文件精简

**为什么**：每次心跳和对话，工作区 MD 都会被完整读入。文件越大，每次调用越贵。

### 各文件上限

| 文件 | 行数上限 | 禁止事项 |
|------|---------|---------|
| `SOUL.md` | 30 行 | 举例说明、重复性描述 |
| `AGENTS.md` | 20 行 | 内联 Skill 全文 |
| `MEMORY.md` | 30 行 | 原始对话、完整日志 |
| `HEARTBEAT.md` | 每任务 ≤5 行 | 把执行逻辑写进 MD |
| `TOOLS.md` | 20 行 | 重复 openclaw.json 的内容 |

### 反模式 vs 正确做法

| ❌ 反模式 | ✅ 正确做法 |
|---------|-----------|
| HEARTBEAT.md 里写 50 行任务说明 | `exec("python3 scripts/task.py 2>&1")` |
| MEMORY.md 内联外部 Skill 全文 | `详见 skills/xxx/SKILL.md` |
| SOUL.md 举 3 个举例 | 删掉举例，只留规则本身 |
| 把配置全部内联进 AGENTS.md | 只写文件引用路径 |

### 检查命令（Agent 可直接执行）

```bash
exec("wc -c ~/.openclaw/workspace/SOUL.md ~/.openclaw/workspace/AGENTS.md ~/.openclaw/workspace/MEMORY.md ~/.openclaw/workspace/HEARTBEAT.md ~/.openclaw/workspace/TOOLS.md 2>/dev/null")
# 目标：每个文件 < 2KB，合计 < 5KB
```

---

## 维度 2：心跳优化

**消耗参考**：

| 心跳行为 | 单次 Token | 每天（18次） |
|---------|-----------|------------|
| 无事 → `HEARTBEAT_OK` | ~3,000 | ~54,000 |
| exec 脚本任务 | ~5,000 | 按频率 |
| LLM 直接执行任务 | ~15,000+ | 每次×频率 |

### 规则

1. **无事立即结束**：没有待执行任务 → 直接回复 `HEARTBEAT_OK`，不展开推理。

2. **防重标记**：任务执行后写 `[已执行] 任务名` 到 `memory/YYYY-MM-DD.md`，后续心跳读到标记直接跳过。

3. **固定时间任务改 cron**：
   ```
   # ❌ 心跳里判断 "如果是 20:00 就发新闻"
   # ✅ openclaw cron add --schedule "0 20 * * *" --name daily-news
   ```

4. **心跳只触发，不执行**：
   ```markdown
   ## HH:MM 任务名（`task_name`）
   已有 `[已执行] task_name` 则跳过。
   exec("python3 scripts/task_name.py 2>&1")
   ```

5. **缩短活跃时段**：
   ```json
   "heartbeat": {
     "activeHours": { "start": "08:00", "end": "17:00", "timezone": "Asia/Shanghai" },
     "every": "30m"
   }
   ```

---

## 维度 3：脚本化决策框架（Script vs LLM）

**这是节省最多 Token 的行为改变**。

### 决策表

**用 Python 脚本（零 Token）**：

| 场景 | 判断依据 |
|------|---------|
| 定时通知（每天重复） | 逻辑固定，不需推理 |
| 去重检查（今天是否已发） | 纯状态机 |
| 调用 API（发消息、读数据） | 参数固定，有确定结果 |
| 文件读写、JSON 状态更新 | I/O 操作 |
| 截止日期计算、条件过滤 | 纯计算 |

**保留给 LLM**：

| 场景 | 判断依据 |
|------|---------|
| 理解用户意图 | 自然语言理解 |
| 内容摘要、翻译 | 语言生成 |
| 根据上下文做决策 | 需要推理 |
| 生成报告、日报文案 | 内容创作 |

### 通用脚本模式（与业务无关，适用任何 Agent）

以下模式是纯基础设施层，**不绑定任何具体业务**（通知内容、API 类型、数据源均可替换），按需选用：

---

**模式 A：幂等执行护盾（任何任务都应套用）**

防止同一任务在同一天内因心跳重复执行或程序崩溃重试而多次运行。

```python
#!/usr/bin/env python3
"""
用法：在任何脚本开头 import 后调用 guard_or_exit("task_name")
若今日已执行则直接退出，否则执行后写入标记。
"""
import json, os, sys
from datetime import datetime, timezone, timedelta

_STATE = os.path.expanduser("~/.openclaw/workspace/state/exec_guard.json")
_TZ    = timezone(timedelta(hours=8))

def _today() -> str:
    return datetime.now(_TZ).strftime("%Y-%m-%d")

def guard_or_exit(task_id: str) -> None:
    """已执行则打印提示并退出，否则继续。"""
    state = {}
    if os.path.exists(_STATE):
        state = json.loads(open(_STATE).read())
    if state.get(task_id) == _today():
        print(f"[skip] {task_id} 今日已执行（{_today()}）")
        sys.exit(0)

def mark_done(task_id: str) -> None:
    """任务完成后调用，写入执行标记。"""
    state = {}
    if os.path.exists(_STATE):
        state = json.loads(open(_STATE).read())
    state[task_id] = _today()
    os.makedirs(os.path.dirname(_STATE), exist_ok=True)
    open(_STATE, "w").write(json.dumps(state, ensure_ascii=False, indent=2))

# 使用示例：
# guard_or_exit("daily_report")
# ... 执行业务逻辑 ...
# mark_done("daily_report")
```

---

**模式 B：安全配置读取（零硬编码）**

从 `openclaw.json` 读取凭据，适配任意渠道，不侵入业务代码。

```python
import json, os

def get_cfg(*key_path, default=None):
    """
    按路径读取 openclaw.json 中的值，找不到返回 default。
    示例：
      get_cfg("channels", "telegram", "botToken")
      get_cfg("channels", "feishu", "appId")
      get_cfg("llm", "apiKey")
    """
    config_path = os.path.expanduser("~/.openclaw/openclaw.json")
    try:
        data = json.loads(open(config_path).read())
        for k in key_path:
            data = data[k]
        return data
    except (KeyError, FileNotFoundError, json.JSONDecodeError):
        return default
```

---

**模式 C：文件原子写入（防止写一半崩溃导致数据损坏）**

任何需要更新 JSON/MD 文件的脚本都应使用此模式，而非直接 `open(..., "w")`。

```python
import json, os, tempfile

def atomic_write_json(path: str, data: dict) -> None:
    """先写临时文件，再原子替换，避免写入中途崩溃导致文件损坏。"""
    os.makedirs(os.path.dirname(os.path.abspath(path)), exist_ok=True)
    tmp = path + ".tmp"
    with open(tmp, "w", encoding="utf-8") as f:
        json.dump(data, f, ensure_ascii=False, indent=2)
    os.replace(tmp, path)

def atomic_write_text(path: str, content: str) -> None:
    os.makedirs(os.path.dirname(os.path.abspath(path)), exist_ok=True)
    tmp = path + ".tmp"
    with open(tmp, "w", encoding="utf-8") as f:
        f.write(content)
    os.replace(tmp, path)
```

---

**模式 D：轻量结果上报（脚本执行结果让 Agent 知晓）**

脚本执行后将结果写到固定位置，心跳读取后转发给用户，避免 Agent 在上下文中等待长时间运行的脚本。

```python
import json, os
from datetime import datetime, timezone, timedelta

_REPORT = os.path.expanduser("~/.openclaw/workspace/state/last_run_report.json")

def write_report(task_id: str, status: str, detail: str = "") -> None:
    """
    status: "ok" | "error" | "skip"
    心跳中可用：exec("cat state/last_run_report.json") 读取结果。
    """
    report = {
        "task_id": task_id,
        "status": status,
        "detail": detail,
        "ts": datetime.now(timezone(timedelta(hours=8))).isoformat(),
    }
    os.makedirs(os.path.dirname(_REPORT), exist_ok=True)
    open(_REPORT, "w").write(json.dumps(report, ensure_ascii=False, indent=2))

# 使用示例：
# try:
#     do_something()
#     write_report("daily_report", "ok", "已发送 10 条")
# except Exception as e:
#     write_report("daily_report", "error", str(e))
```

---

## 维度 4：上下文选择加载

1. **数据先过滤再投喂**：
   ```bash
   # ❌ 让 LLM 读整个 JSON 来找状态
   # ✅ 用 jq 先提取
   exec("jq '[.items[] | select(.status==\"待处理\") | {id,title}]' data.json")
   ```

2. **网页/RSS 优先级**：
   ```
   RSS XML (web_fetch) > 专用 API > 页面 HTML > 浏览器自动化
   ```
   RSS 比完整 HTML 小 90%+，且结构化。

3. **Skill 文件按需读取**：不在每次会话都内联所有 Skill，只在实际执行该 Skill 时才读取对应 SKILL.md。

4. **历史文件不进默认上下文**：
   - 历史日志 → `memory/YYYY-MM-DD.md`（显式读取时才用）
   - 一次性材料 → `archive/`
   - 工作区根目录只留当前任务必需的文件

---

## 维度 5：模型降级策略

| 任务类型 | 推荐模型 |
|---------|---------|
| 心跳判断 / 简单通知 | gemini-flash / qwen-turbo |
| 内容摘要 / 翻译 | gemini-flash |
| 复杂推理 / 代码生成 | gemini-pro / claude-sonnet |
| **定时/去重/API 调用** | **Python 脚本（不用 LLM）** |

### models.json 价格自动填充

price 缺失时 `token_stats.py` 只能统计 Token 量，无法算出费用。激活流程中会自动检测并尝试补全。

**步骤 1：检查哪些模型缺价格**

```bash
exec("python3 ~/.openclaw/workspace/skills/token-saver/scripts/model_pricing.py --check 2>&1")
```

输出示例：
```
✅ 已有价格（1 个）：gemini-2.0-flash
🟡 可自动填充（2 个）：claude-3-5-sonnet / gpt-4o
🔴 内置表未收录（1 个）：my-custom-model → （需手动查询）
```

**步骤 2：自动填充已知模型**

```bash
# 先预览（不写入）
exec("python3 ~/.openclaw/workspace/skills/token-saver/scripts/model_pricing.py --fill --dry-run 2>&1")

# 确认无误后写入
exec("python3 ~/.openclaw/workspace/skills/token-saver/scripts/model_pricing.py --fill 2>&1")
```

脚本内置覆盖以下主流模型的官方定价（价格单位：USD / 1M tokens，更新至 2026-03）：

| 家族 | 覆盖模型（部分示例） | 定价参考页 |
|------|----------------|-----------|
| Google Gemini | gemini-2.5-pro/flash、2.0-flash、1.5-pro/flash | [ai.google.dev/pricing](https://ai.google.dev/pricing) |
| Anthropic Claude | claude-opus-4、sonnet-4、3-7-sonnet、3-5-haiku 等 | [anthropic.com/pricing](https://www.anthropic.com/pricing) |
| OpenAI | gpt-4o/mini、gpt-4.1 系列、o3、o4-mini | [platform.openai.com/pricing](https://platform.openai.com/pricing) |
| DeepSeek | deepseek-v3、deepseek-r1、v2.5 | [api-docs.deepseek.com/pricing](https://api-docs.deepseek.com/quick_start/pricing/) |
| Qwen / 阿里云 | qwen-max/plus/turbo/long | [阿里云 Qwen 计费说明](https://help.aliyun.com/zh/model-studio/qwen-model-billing-notice) |
| Mistral | mistral-large/small、codestral | [mistral.ai/pricing](https://mistral.ai/pricing) |

> 链接校验日期：2026-03-30。建议每月复查一次。

**步骤 3：内置表未收录的模型 → Agent 实时查询**

若 `--check` 输出了🔴条目，告知 Agent：

```
帮我查一下 <模型名> 的官方 API 价格并写入 models.json
```

Agent 执行流程：
1. 根据模型名判断所属家族，用 `web_fetch` 访问对应官方定价页
2. 从页面中解析 input/output 价格（USD/1M tokens）
3. 备份 models.json（`backup.py pre-change`）
4. 运行 `model_pricing.py --fill` 或直接写入对应模型的 `cost` 字段
5. 告知用户写入结果和备份 ID

---

## 维度 6：Token 监控

### 周报（心跳中添加）

```markdown
## 周一 09:00 — Token 周报（`weekly_token_report`）
已有 `[已执行] weekly_token_report_YYYY-WW` 则跳过。

exec("python3 ~/.openclaw/workspace/skills/token-saver/scripts/token_stats.py --days 7 2>&1")
exec("python3 ~/.openclaw/workspace/skills/token-saver/scripts/tool_manager.py health 2>&1")
将两份结果合并，用 message 工具发送给用户。如工具健康检查出现 ⚠️，附上修复建议。
```

### 异常告警规则

若某类型费用较上周增加 > 50%，立即通知用户并附明细。

---

## 仅用本 Skill（不安装任何外部工具）能节省多少？

**结论：通常可节省 40–70% 的总费用，完全不依赖任何第三方工具。**

本 Skill 针对的是**行为层浪费**，外部工具（QMD 等）针对的是**记忆检索层浪费**，两者互补而非替代。

### 逐项估算

| 优化维度 | 典型节省幅度 | 生效条件 |
|---------|------------|---------|
| **心跳优化**（无事 → HEARTBEAT_OK） | 60–80% 心跳费用 | Agent 有持续心跳 |
| **固定任务改 cron + Python 脚本** | 80–95%（针对该任务） | 有每日/定期重复任务 |
| **模型降级**（心跳/通知用 flash） | 70–87%（针对降级的任务） | 当前用 pro 跑简单任务 |
| **工作区文件精简**（< 5KB） | 20–40% 每次上下文开销 | 工作区 MD 文件偏大 |
| **上下文选择加载** | 10–30% | 有大文件被无谓读入 |

### 最有价值的两个改变

1. **心跳优化 × 模型降级**（组合）
   - 场景：心跳每 30 分钟一次，全天 48 次，用 pro 模型
   - 修改前：48 次 × 10,000 tokens × $1.25/1M = **$0.60/天**
   - 修改后：48 次 × 3,000 tokens × $0.15/1M = **$0.022/天**
   - 节省：**96%**，每月省约 ¥130（按 7.25 汇率）

2. **固定任务脚本化**（将 LLM 驱动的 cron 改为 Python 脚本）
   - 场景：每日新闻推送原由 LLM 执行，15,000 tokens/次
   - 修改前：15,000 tokens × $1.25/1M = **$0.019/次**
   - 修改后：脚本触发 ~1,000 tokens = **$0.000125/次**
   - 节省：**99%（对该任务）**

### 什么情况下 QMD 才是首要优先？

若 `MEMORY.md` 超过 **2000 tokens**，每次会话都要读取完整记忆，QMD 的收益会超过本 Skill 的行为优化。这种情况下建议两者都用。

**推荐决策顺序**：
```
1. 先运行本 Skill 的激活诊断（行为层，免费立竿见影）
2. 检查 MEMORY.md 大小
   → 超过 2000 tokens：再安装 QMD
   → 未超过：暂不需要
3. 观察一周，再决定是否安装 memory-hygiene 等工具
```

---

## 综合效果参考

| 已做的优化 | 预期节省 |
|-----------|---------|
| 仅装 QMD | ~90% |
| QMD + memory-hygiene | ~92% |
| 工作区精简 + 心跳优化 | ~60% |
| 定时任务全走脚本 | ~80%（针对 cron/heartbeat） |
| **全套叠加** | **95%+** |

---

## Agent 自检清单（每次激活时执行）

```
诊断阶段：
□ 1. token_stats.py 已运行，基线费用已知
□ 2. 工作区 MD 合计已测量
□ 3. 已向用户确认消息渠道和使用场景
□ 4. 已根据诊断结果生成优先级建议
□ 5. 已询问用户是否需要协助安装推荐工具
□ 6. 如有已安装的生态工具，已运行 tool_manager.py health 确认正常

修改文件前（每次对工作区文件做改动时）：
□ 7. 已运行 backup.py pre-change 创建快照
□ 8. 已运行 backup.py log 写入变更计划
□ 9. 修改完成后已告知用户备份 ID 和回滚方法

安装工具后：
□ 10. tool_manager.py 输出显示安装成功 ✅
□ 11. 已告知用户备份 ID，说明随时可执行 uninstall 还原
```

---

## 附录：随附脚本说明

| 脚本 | 用途 | 常用命令 |
|------|------|---------|
| `scripts/token_stats.py` | 统计最近 N 天 Token 用量和费用 | `python3 token_stats.py --days 7` |
| `scripts/backup.py` | 工作区文件备份、变更记录、回滚 | `backup.py pre-change` / `backup.py restore <ID>` / `backup.py list` |
| `scripts/tool_manager.py` | 生态工具安装、验证、健康检查、卸载 | `tool_manager.py install <tool>` / `tool_manager.py health` / `tool_manager.py uninstall <tool>` |
| `scripts/model_pricing.py` | 自动填充 models.json 价格（内置主流模型表 + Agent web_fetch 补全） | `model_pricing.py --check` / `model_pricing.py --fill` |
| `pricing_sources.md` | 定价来源与链接校验记录（可审计） | 每月复查 URL 与价格单位 |

所有脚本均使用 Python 3 标准库，无需额外依赖。
