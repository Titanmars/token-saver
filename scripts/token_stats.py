#!/usr/bin/env python3
"""
token_stats.py — Token Saver Skill: OpenClaw Token 用量周报

Copyright (c) 2026 Woody. All rights reserved.
Token Saver Skill v2.3.0

用法：
  python3 token_stats.py [--days N] [--sessions-dir PATH]
                         [--spike-ratio F] [--high-ratio F]

货币单位从 skill 根目录的 config.json 读取（由激活流程写入）。
修改货币：python3 skill_config.py set --currency CNY --fx-rate 7.25

输出格式见 samples/weekly-report-sample.md
"""
import argparse, glob, json, os, re, sys
from collections import defaultdict
from datetime import datetime, timezone, timedelta

# 引入共享配置（同目录的 skill_config.py）
sys.path.insert(0, os.path.dirname(os.path.abspath(__file__)))
import skill_config

# ── 可配置常量 ────────────────────────────────────────────
HIGH_USAGE_RATIO = 0.20  # 单会话占总费用 > 此值时在 ⚠️ 区块高亮
SPIKE_RATIO      = 0.50  # 本周费用较上周增幅 > 此值时触发告警
# ─────────────────────────────────────────────────────────


def _fmt_num(n: int) -> str:
    return f"{n:,}"


def _fmt_cost(cost_usd: float) -> str:
    """统一入口：所有费用显示都走 skill_config.fmt_cost。"""
    return skill_config.fmt_cost(cost_usd)


def _session_type(key: str) -> tuple[str, str]:
    """
    返回 (图标, 类型名称)。
    key 来自 message.sessionKey，通常含频道/会话信息。
    """
    k = str(key).lower()
    if "heartbeat" in k:
        return "⏰", "心跳"
    if "cron" in k:
        return "⏰", "Cron 任务"
    if "private" in k or "dm" in k or "direct" in k:
        # 尝试提取用户名
        m = re.search(r"(?:private|dm|direct)[_\s:]+([^\s|/]+)", k)
        label = f"私聊 {m.group(1)}" if m else "私聊"
        return "💬", label
    if "group" in k or "channel" in k:
        m = re.search(r"(?:group|channel)[_\s:]+([^\s|/]+)", k)
        label = f"群聊 {m.group(1)}" if m else "群聊"
        return "🔔", label
    if "tool" in k:
        return "🛠️", "工具调用"
    # 兜底：取 key 最后一段作为标签
    parts = re.split(r"[|/\s_]+", str(key).strip())
    label = parts[-1] if parts else str(key)
    return "💬", label


def _agent_name(key: str) -> str:
    """从 sessionKey 中提取 Agent 名称（取第一段）。"""
    parts = re.split(r"[|/\s_]+", str(key).strip())
    return parts[0] if parts else "unknown"


def main():
    parser = argparse.ArgumentParser(description="OpenClaw Token 用量周报")
    parser.add_argument("--days",         type=int, default=7)
    parser.add_argument("--sessions-dir", default=os.path.expanduser(
        "~/.openclaw/agents/main/sessions"))
    parser.add_argument("--spike-ratio",  type=float, default=SPIKE_RATIO)
    parser.add_argument("--high-ratio",   type=float, default=HIGH_USAGE_RATIO)
    args = parser.parse_args()

    # 显示当前生效的货币设置
    cfg = skill_config.load()
    currency_info = cfg["currency"]
    if cfg["currency"] == "CNY":
        currency_info += f" (1 USD = {cfg['fx_rate']} CNY，更新于 {cfg.get('fx_updated', '未知')})"
    print(f"[config] 货币：{currency_info}")

    now     = datetime.now(timezone.utc)
    cutoff  = now - timedelta(days=args.days)
    date_from = (now - timedelta(days=args.days - 1)).strftime("%Y-%m-%d")
    date_to   = now.strftime("%Y-%m-%d")

    # ── 收集数据 ──────────────────────────────────────────
    total_calls = 0
    total_inp   = 0
    total_out   = 0
    total_cost  = 0.0

    # by_agent[agent] = {"calls", "inp", "out", "cost"}
    by_agent: dict[str, dict] = defaultdict(lambda: {"calls": 0, "inp": 0, "out": 0, "cost": 0.0})
    # by_model[model] = same
    by_model: dict[str, dict] = defaultdict(lambda: {"calls": 0, "inp": 0, "out": 0, "cost": 0.0})
    # by_session[agent][session_label] = same
    by_session: dict[str, dict[str, dict]] = defaultdict(
        lambda: defaultdict(lambda: {"calls": 0, "inp": 0, "out": 0, "cost": 0.0})
    )

    session_files = glob.glob(os.path.join(args.sessions_dir, "*.jsonl"))
    if not session_files:
        print(f"[warn] 未找到 session 文件：{args.sessions_dir}")
        print("  请用 --sessions-dir 指定正确路径。")

    for fpath in session_files:
        try:
            mtime = datetime.fromtimestamp(os.path.getmtime(fpath), tz=timezone.utc)
            if mtime < cutoff:
                continue
        except OSError:
            continue

        with open(fpath, encoding="utf-8", errors="ignore") as fp:
            for line in fp:
                line = line.strip()
                if not line:
                    continue
                try:
                    d     = json.loads(line)
                    msg   = d.get("message", {})
                    usage = msg.get("usage", {})
                    if not usage:
                        continue

                    inp  = usage.get("input", 0)
                    out  = usage.get("output", 0)
                    cost_obj = usage.get("cost", {})
                    cost = (cost_obj.get("total", 0.0)
                            if isinstance(cost_obj, dict) else float(cost_obj or 0))
                    model = (msg.get("model") or
                             d.get("model") or "unknown")
                    key   = msg.get("sessionKey") or d.get("sessionKey") or "user"

                    agent = _agent_name(str(key))
                    icon, sess_label = _session_type(str(key))
                    sess_display = f"{icon} {sess_label}"

                    total_calls += 1
                    total_inp   += inp
                    total_out   += out
                    total_cost  += cost

                    for bucket in [by_agent[agent], by_model[model]]:
                        bucket["calls"] += 1
                        bucket["inp"]   += inp
                        bucket["out"]   += out
                        bucket["cost"]  += cost

                    by_session[agent][sess_display]["calls"] += 1
                    by_session[agent][sess_display]["inp"]   += inp
                    by_session[agent][sess_display]["out"]   += out
                    by_session[agent][sess_display]["cost"]  += cost

                except Exception:
                    continue

    # ── 格式化输出 ────────────────────────────────────────
    C = lambda c: _fmt_cost(c)
    N = _fmt_num

    lines = []
    lines.append(f"📊 **Token 用量周报** ({date_from} ~ {date_to})")
    lines.append("")

    equiv = total_inp + total_out
    lines.append(
        f"💰 **总计**: {total_calls} 次 | "
        f"输入 {N(total_inp)} + 输出 {N(total_out)} = {N(equiv)} tokens | "
        f"{C(total_cost)}"
    )
    lines.append("")

    # 按 Agent
    if by_agent:
        lines.append("🤖 **按 Agent:**")
        for agent, s in sorted(by_agent.items(), key=lambda x: -x[1]["cost"]):
            lines.append(
                f"  • {agent}: {s['calls']} 次 | "
                f"入 {N(s['inp'])} + 出 {N(s['out'])} | {C(s['cost'])}"
            )
        lines.append("")

    # 按模型
    if by_model:
        lines.append("🧠 **按模型:**")
        for model, s in sorted(by_model.items(), key=lambda x: -x[1]["cost"]):
            lines.append(
                f"  • {model}: {s['calls']} 次 | "
                f"入 {N(s['inp'])} + 出 {N(s['out'])} | {C(s['cost'])}"
            )
        lines.append("")

    # 高消耗会话
    high_lines = []
    for agent, sessions in by_session.items():
        for sess, s in sessions.items():
            ratio = s["cost"] / total_cost if total_cost > 0 else 0
            if ratio >= args.high_ratio:
                pct = int(ratio * 100)
                high_lines.append(
                    f"  • {agent} | {sess.lstrip('⏰💬🔔🛠️ ')}: "
                    f"{s['calls']} 次 | {C(s['cost'])} ({pct}%)"
                )

    if high_lines:
        pct_threshold = int(args.high_ratio * 100)
        lines.append(f"⚠️ **高消耗会话 (>{pct_threshold}% 总费用):**")
        lines.extend(high_lines)
        lines.append("")

    # 各会话明细
    if by_session:
        lines.append("📋 **各会话明细 (输入/输出):**")
        for agent in sorted(by_session.keys()):
            lines.append("")
            lines.append(f"  【{agent}】")
            for sess, s in sorted(by_session[agent].items(),
                                  key=lambda x: -x[1]["cost"]):
                lines.append(f"    {sess}")
                lines.append(
                    f"       {s['calls']} 次 | "
                    f"入 {N(s['inp'])} + 出 {N(s['out'])} | {C(s['cost'])}"
                )

    if not by_agent:
        lines.append("  （无数据）")

    report = "\n".join(lines)
    print(report)

    # 周对比告警（需要上周数据，此处仅输出提示）
    if total_cost == 0:
        print("\n[hint] 费用全为 0，请确认 models.json 中已填写 cost 价格字段。")
        print("       运行：python3 model_pricing.py --check")


if __name__ == "__main__":
    main()
