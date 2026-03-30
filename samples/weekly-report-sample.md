# Token 费用周报 — 样本（脱敏版）

> 此文件是 `token_stats.py` 输出的标准格式参考，用于：
> 1. 告知用户报告长什么样
> 2. Agent 按此格式排版周报消息
> 3. 后续升级 `token_stats.py` 时对齐输出规范

---

## 完整报告示例

```
📊 Token 用量周报 (YYYY-MM-DD ~ YYYY-MM-DD)
[货币：CNY  汇率：1 USD = 7.25 CNY  更新于 YYYY-MM-DD]

💰 总计: NNN 次 | 输入 X,XXX,XXX + 输出 XXX,XXX = XX,XXX,XXX tokens | ¥XXX.XXXX

🤖 按 Agent:
  • Agent-A: NN 次 | 入 XXX,XXX + 出 X,XXX | ¥X.XXXX
  • Agent-B: NN 次 | 入 X,XXX,XXX + 出 XX,XXX | ¥XXX.XXXX
  • Agent-C:  N 次 | 入  XX,XXX + 出   XXX | ¥X.XXXX

🧠 按模型:
  • provider/model-name-1: NN 次 | 入 X,XXX,XXX + 出 XX,XXX | ¥XXX.XXXX
  • provider/model-name-2:  N 次 | 入  XX,XXX + 出   XXX | ¥X.XXXX
  • provider/model-name-3: NN 次 | 入 XXX,XXX + 出 X,XXX | ¥X.XXXX

⚠️ 高消耗会话 (>20% 总费用):
  • Agent-B | 私聊 用户名: NN 次 | ¥XXX.XXXX (XX%)

📋 各会话明细 (输入/输出):

  【Agent-A】
    ⏰ Cron 任务
       NN 次 | 入 XXX,XXX + 出 X,XXX | ¥X.XXXX
    💬 私聊 用户名
        N 次 | 入  XX,XXX + 出   XXX | ¥X.XXXX
    ⏰ 心跳
        N 次 | 入  XX,XXX + 出    XX | ¥X.XXXX

  【Agent-B】
    💬 私聊 用户名
       NN 次 | 入 X,XXX,XXX + 出 XX,XXX | ¥XXX.XXXX
    🔔 群聊 群组名
        N 次 | 入  XX,XXX + 出   XXX | ¥X.XXXX

  【Agent-C】
    ⏰ Cron 任务
        N 次 | 入  XX,XXX + 出   XXX | ¥X.XXXX
```

---

## 字段说明

| 字段 | 含义 | 来源 |
|------|------|------|
| `次` | 该维度下的 LLM 调用次数 | session 日志 `usage` 条目计数 |
| `入 X` | 输入 Token 总量 | `usage.input` 累加 |
| `出 X` | 输出 Token 总量 | `usage.output` 累加 |
| `= X tokens` | 加权折算后的"等效 Token"（按价格比折算到同一基准） | 可选字段 |
| `¥X.XXXX` | 按 `models.json` 中 `cost` 字段计算的人民币费用 | `cost.total × 汇率` |
| `(XX%)` | 该会话费用占总费用的百分比 | 计算得出 |

> 货币符号可配置：`token_stats.py --currency CNY`（默认）或 `--currency USD`。
> 汇率固定参考值：1 USD ≈ 7.25 CNY，可在脚本顶部 `FX_RATE` 常量修改。

---

## 会话类型图标约定

| 图标 | 会话类型 | session key 特征 |
|------|---------|----------------|
| ⏰ | Cron 定时任务 | key 含 `cron` |
| ⏰ | 心跳 | key 含 `heartbeat` |
| 💬 | 用户私聊 | key 含 `private` / `dm` |
| 🔔 | 群聊 / 频道 | key 含 `group` / `channel` |
| 🛠️ | 工具调用会话 | key 含 `tool` |

---

## 告警阈值（可在 token_stats.py 中调整）

| 场景 | 默认阈值 | 行为 |
|------|---------|------|
| 单会话占比 > 20% | `HIGH_USAGE_RATIO = 0.20` | 在 ⚠️ 区块高亮 |
| 本周费用较上周增幅 > 50% | `SPIKE_RATIO = 0.50` | 周报附加告警消息 |
| 单次调用 > 10,000 tokens | `SINGLE_CALL_WARN = 10000` | 日志中标记 |
