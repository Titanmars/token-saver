# Token Saver Skill

> Copyright (c) 2026 Woody · MIT License · v2.3.0 · First released 2026-03-29

帮助任意 OpenClaw Agent 节省 40–97% 的 Token 消耗，拆箱即用，无外部 Skill 依赖。

完整规范见 → **[SKILL.md](SKILL.md)**

## 5 分钟上手

1. 运行 `scripts/token_stats.py` 看基线费用
2. 选择货币并写入配置：`scripts/skill_config.py set --currency CNY --fx-rate 7.25`
3. 检查工作区 MD 文件总大小（目标 < 5KB）
4. 把固定时间任务从 HEARTBEAT.md 改为 cron job + Python 脚本

## 安全与回滚（v2.3.0 新增）

- 所有配置修改前都通过 `scripts/backup.py pre-change` 自动备份
- 先问用户，再执行参数化命令（安装 / 卸载 / 回滚），避免无响应卡死
- 回滚支持两种范围：
  - `--scope config`：仅回滚 `openclaw.json` / `models.json`
  - `--scope all`：全量回滚
- 生态工具卸载使用非交互参数：
  - `tool_manager.py uninstall <tool> --restore-mode safe|full|none`
- 全局安装默认阻止（如 QMD），需显式 `--allow-global`
- 标准确认话术模板见 `SKILL.md` 中“标准确认话术模板（可直接复制）”

## 核心决策

```
去重 / API 调用 / 定时任务  →  Python 脚本（零 Token）
理解意图 / 摘要 / 生成内容  →  LLM
```

## 附带文件

- `SKILL.md` — 完整指南（执行流程 + 风险控制）
- `scripts/token_stats.py` — Token 用量周报
- `scripts/backup.py` — 备份与回滚（safe/full）
- `scripts/tool_manager.py` — 第三方工具安装/验证/健康检查/卸载
- `scripts/model_pricing.py` — 自动填充模型价格
- `scripts/skill_config.py` — 货币与汇率统一配置
- `samples/weekly-report-sample.md` — 周报模板（脱敏版）
