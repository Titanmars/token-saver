#!/usr/bin/env python3
"""
model_pricing.py — Token Saver Skill: models.json 价格自动填充

Copyright (c) 2026 Woody. All rights reserved.
Token Saver Skill v2.3.0

用法：
  python3 model_pricing.py --check          # 检查哪些模型缺少价格
  python3 model_pricing.py --fill           # 用内置表填充已知模型价格
  python3 model_pricing.py --fill --dry-run # 预览将写入的内容，不实际修改
  python3 model_pricing.py --model <id>     # 查询单个模型的内置价格

价格存储单位：USD / 百万 Token（models.json 内部始终用 USD）
显示货币：由 skill 根目录 config.json 控制（激活流程设置）
数据来源：各模型官方定价页，更新至 2026-03
如价格有变化，请修改 PRICING_TABLE 后重新运行。
Last verified: 2026-03-30
"""

import argparse, json, os, sys
from contextlib import contextmanager

try:
    import fcntl
except Exception:
    fcntl = None

# 引入共享配置
sys.path.insert(0, os.path.dirname(os.path.abspath(__file__)))
import skill_config

# ── 内置价格表（USD / 1M tokens）───────────────────────────────────────────────
# 格式："模型ID匹配前缀或全名": {"input": x, "output": y, "cacheRead": z, "cacheWrite": w}
# 匹配逻辑：按 key 做「包含匹配」，越长的 key 优先级越高
# 来源参考：
#   Google AI Studio: https://ai.google.dev/pricing
#   Anthropic:        https://www.anthropic.com/pricing
#   OpenAI:           https://platform.openai.com/pricing
#   DeepSeek:         https://api-docs.deepseek.com/quick_start/pricing/
#   Qwen/Alibaba:     https://help.aliyun.com/zh/model-studio/qwen-model-billing-notice
# ─────────────────────────────────────────────────────────────────────────────
PRICING_TABLE: dict[str, dict] = {
    # ── Google Gemini ──────────────────────────────────────────────────────
    "gemini-2.5-pro":           {"input": 1.25,  "output": 10.0,  "cacheRead": 0.31,  "cacheWrite": 4.5},
    "gemini-2.5-flash":         {"input": 0.15,  "output": 0.60,  "cacheRead": 0.0375,"cacheWrite": 1.0},
    "gemini-2.0-flash-exp":     {"input": 0.0,   "output": 0.0,   "cacheRead": 0.0,   "cacheWrite": 0.0},
    "gemini-2.0-flash":         {"input": 0.10,  "output": 0.40,  "cacheRead": 0.025, "cacheWrite": 1.0},
    "gemini-2.0-flash-lite":    {"input": 0.075, "output": 0.30,  "cacheRead": 0.01875,"cacheWrite": 0.0},
    "gemini-1.5-pro":           {"input": 1.25,  "output": 5.0,   "cacheRead": 0.3125,"cacheWrite": 0.0},
    "gemini-1.5-flash":         {"input": 0.075, "output": 0.30,  "cacheRead": 0.01875,"cacheWrite": 0.0},
    "gemini-1.5-flash-8b":      {"input": 0.0375,"output": 0.15,  "cacheRead": 0.01,  "cacheWrite": 0.0},
    # ── Anthropic Claude ──────────────────────────────────────────────────
    "claude-opus-4":            {"input": 15.0,  "output": 75.0,  "cacheRead": 1.5,   "cacheWrite": 18.75},
    "claude-sonnet-4":          {"input": 3.0,   "output": 15.0,  "cacheRead": 0.30,  "cacheWrite": 3.75},
    "claude-3-7-sonnet":        {"input": 3.0,   "output": 15.0,  "cacheRead": 0.30,  "cacheWrite": 3.75},
    "claude-3-5-sonnet":        {"input": 3.0,   "output": 15.0,  "cacheRead": 0.30,  "cacheWrite": 3.75},
    "claude-3-5-haiku":         {"input": 0.80,  "output": 4.0,   "cacheRead": 0.08,  "cacheWrite": 1.0},
    "claude-3-opus":            {"input": 15.0,  "output": 75.0,  "cacheRead": 1.5,   "cacheWrite": 18.75},
    "claude-3-haiku":           {"input": 0.25,  "output": 1.25,  "cacheRead": 0.03,  "cacheWrite": 0.30},
    # ── OpenAI ────────────────────────────────────────────────────────────
    "gpt-4o":                   {"input": 2.50,  "output": 10.0,  "cacheRead": 1.25,  "cacheWrite": 0.0},
    "gpt-4o-mini":              {"input": 0.15,  "output": 0.60,  "cacheRead": 0.075, "cacheWrite": 0.0},
    "gpt-4.1":                  {"input": 2.0,   "output": 8.0,   "cacheRead": 0.50,  "cacheWrite": 0.0},
    "gpt-4.1-mini":             {"input": 0.40,  "output": 1.60,  "cacheRead": 0.10,  "cacheWrite": 0.0},
    "gpt-4.1-nano":             {"input": 0.10,  "output": 0.40,  "cacheRead": 0.025, "cacheWrite": 0.0},
    "o3":                       {"input": 10.0,  "output": 40.0,  "cacheRead": 2.50,  "cacheWrite": 0.0},
    "o4-mini":                  {"input": 1.10,  "output": 4.40,  "cacheRead": 0.275, "cacheWrite": 0.0},
    "o3-mini":                  {"input": 1.10,  "output": 4.40,  "cacheRead": 0.55,  "cacheWrite": 0.0},
    # ── DeepSeek ──────────────────────────────────────────────────────────
    "deepseek-v3":              {"input": 0.27,  "output": 1.10,  "cacheRead": 0.07,  "cacheWrite": 0.0},
    "deepseek-r1":              {"input": 0.55,  "output": 2.19,  "cacheRead": 0.14,  "cacheWrite": 0.0},
    "deepseek-v2.5":            {"input": 0.14,  "output": 0.28,  "cacheRead": 0.014, "cacheWrite": 0.0},
    # ── Qwen / Alibaba ────────────────────────────────────────────────────
    "qwen-max":                 {"input": 0.40,  "output": 1.20,  "cacheRead": 0.0,   "cacheWrite": 0.0},
    "qwen-plus":                {"input": 0.08,  "output": 0.24,  "cacheRead": 0.0,   "cacheWrite": 0.0},
    "qwen-turbo":               {"input": 0.02,  "output": 0.06,  "cacheRead": 0.0,   "cacheWrite": 0.0},
    "qwen-long":                {"input": 0.005, "output": 0.02,  "cacheRead": 0.0,   "cacheWrite": 0.0},
    # ── Mistral ───────────────────────────────────────────────────────────
    "mistral-large":            {"input": 2.0,   "output": 6.0,   "cacheRead": 0.0,   "cacheWrite": 0.0},
    "mistral-small":            {"input": 0.10,  "output": 0.30,  "cacheRead": 0.0,   "cacheWrite": 0.0},
    "codestral":                {"input": 0.30,  "output": 0.90,  "cacheRead": 0.0,   "cacheWrite": 0.0},
}

# 官方定价页 URL（供 Agent web_fetch 查询未知模型时参考）
PRICING_URLS: dict[str, str] = {
    "gemini":    "https://ai.google.dev/pricing",
    "claude":    "https://www.anthropic.com/pricing",
    "gpt":       "https://platform.openai.com/pricing",
    "o3":        "https://platform.openai.com/pricing",
    "o4":        "https://platform.openai.com/pricing",
    "deepseek":  "https://api-docs.deepseek.com/quick_start/pricing/",
    "qwen":      "https://help.aliyun.com/zh/model-studio/qwen-model-billing-notice",
    "mistral":   "https://mistral.ai/pricing",
}

_MODELS_JSON = os.path.expanduser("~/.openclaw/models.json")
_OC_JSON     = os.path.expanduser("~/.openclaw/openclaw.json")


def _lock_path(path: str) -> str:
    return path + ".lock"


@contextmanager
def _file_lock(path: str):
    os.makedirs(os.path.dirname(path) or ".", exist_ok=True)
    fd = open(_lock_path(path), "w", encoding="utf-8")
    try:
        if fcntl:
            fcntl.flock(fd.fileno(), fcntl.LOCK_EX)
        yield
    finally:
        try:
            if fcntl:
                fcntl.flock(fd.fileno(), fcntl.LOCK_UN)
        finally:
            fd.close()


def _load_json(path: str) -> list | dict:
    with _file_lock(path):
        if not os.path.exists(path):
            return []
        return json.loads(open(path, encoding="utf-8").read())


def _save_json(path: str, data) -> None:
    with _file_lock(path):
        tmp = path + ".tmp"
        open(tmp, "w", encoding="utf-8").write(
            json.dumps(data, ensure_ascii=False, indent=2)
        )
        os.replace(tmp, path)


def _match_pricing(model_id: str) -> dict | None:
    """
    按 key 做「包含匹配」，优先采用最长匹配（更精确）。
    例如 "gemini-2.0-flash-lite" 会优先命中 "gemini-2.0-flash-lite" 而非 "gemini-2.0-flash"。
    """
    mid = model_id.lower()
    candidates = [(k, v) for k, v in PRICING_TABLE.items() if k in mid]
    if not candidates:
        return None
    candidates.sort(key=lambda x: len(x[0]), reverse=True)
    return candidates[0][1]


def _pricing_url_hint(model_id: str) -> str:
    mid = model_id.lower()
    for prefix, url in PRICING_URLS.items():
        if prefix in mid:
            return url
    return "（未知来源，请手动查询）"


def _get_models() -> list[dict]:
    """读取 models.json，返回模型列表。"""
    data = _load_json(_models_json_path())
    if isinstance(data, list):
        return data
    if isinstance(data, dict) and "models" in data:
        return data["models"]
    return []


def _models_json_path() -> str:
    # 优先 models.json，其次从 openclaw.json 推断
    if os.path.exists(_MODELS_JSON):
        return _MODELS_JSON
    # 尝试同目录
    alt = os.path.join(os.path.dirname(_OC_JSON), "models.json")
    return alt


def cmd_check() -> None:
    """列出缺少 cost 字段的模型，以及能否从内置表自动填充。"""
    models = _get_models()
    if not models:
        print("[info] 未找到 models.json，或文件为空。")
        print(f"       预期路径：{_models_json_path()}")
        return

    missing, found, already = [], [], []
    for m in models:
        mid = m.get("id") or m.get("name") or ""
        cost = m.get("cost") or {}
        if cost.get("input") is not None and cost.get("output") is not None:
            already.append(mid)
        else:
            price = _match_pricing(mid)
            if price:
                found.append((mid, price))
            else:
                missing.append(mid)

    if already:
        print(f"✅ 已有价格（{len(already)} 个）：")
        for m in already:
            print(f"   {m}")

    if found:
        print(f"\n🟡 可自动填充（{len(found)} 个）：")
        for mid, price in found:
            inp_disp  = skill_config.fmt_cost(price["input"]  / 1000)  # per 1K tokens
            out_disp  = skill_config.fmt_cost(price["output"] / 1000)
            print(f"   {mid}")
            print(f"      → 输入 {inp_disp}/1K tokens  输出 {out_disp}/1K tokens  "
                  f"（原始：${price['input']}/${price['output']} per 1M USD）")
        print(f"\n   运行 --fill 写入价格。")

    if missing:
        print(f"\n🔴 内置表中未找到（{len(missing)} 个，需手动查询或 Agent web_fetch）：")
        for mid in missing:
            url = _pricing_url_hint(mid)
            print(f"   {mid}")
            print(f"      → 参考定价页：{url}")

    if not found and not missing:
        print("\n所有模型价格已完整，无需操作。")


def cmd_fill(dry_run: bool = False) -> list[str]:
    """用内置表填充缺少 cost 的模型，返回仍缺失的模型 ID 列表。"""
    path = _models_json_path()
    raw  = _load_json(path)

    if isinstance(raw, list):
        models = raw
        wrap   = False
    elif isinstance(raw, dict) and "models" in raw:
        models = raw["models"]
        wrap   = True
    else:
        print(f"[error] models.json 格式不识别：{path}")
        sys.exit(1)

    filled, skipped, unfound = [], [], []

    for m in models:
        mid   = m.get("id") or m.get("name") or ""
        cost  = m.get("cost") or {}
        if cost.get("input") is not None and cost.get("output") is not None:
            skipped.append(mid)
            continue
        price = _match_pricing(mid)
        if price:
            if not dry_run:
                m["cost"] = price
            filled.append((mid, price))
        else:
            unfound.append(mid)

    if not dry_run and filled:
        if wrap:
            raw["models"] = models
            _save_json(path, raw)
        else:
            _save_json(path, models)

    tag = "[dry-run] " if dry_run else ""
    if filled:
        print(f"{tag}✅ 已填充 {len(filled)} 个模型价格：")
        for mid, price in filled:
            inp_disp = skill_config.fmt_cost(price["input"]  / 1000)
            out_disp = skill_config.fmt_cost(price["output"] / 1000)
            cr_disp  = skill_config.fmt_cost(price["cacheRead"] / 1000)
            print(f"   {mid}")
            print(f"      输入 {inp_disp}/1K  输出 {out_disp}/1K  "
                  f"缓存读 {cr_disp}/1K")
    if skipped:
        print(f"{tag}⬜ 跳过（已有价格）：{', '.join(skipped)}")
    if unfound:
        print(f"\n{tag}🔴 内置表未收录（需 Agent web_fetch 查询后手动补充）：")
        for mid in unfound:
            url = _pricing_url_hint(mid)
            print(f"   {mid}  →  {url}")

    return unfound


def cmd_model(model_id: str) -> None:
    """查询单个模型 ID 在内置表中的价格。"""
    price = _match_pricing(model_id)
    if price:
        inp_disp = skill_config.fmt_cost(price["input"]     / 1000)
        out_disp = skill_config.fmt_cost(price["output"]    / 1000)
        cr_disp  = skill_config.fmt_cost(price["cacheRead"] / 1000)
        cw_disp  = skill_config.fmt_cost(price["cacheWrite"]/ 1000)
        print(f"✅ {model_id}")
        print(f"   输入        = {inp_disp} / 1K tokens  (${price['input']} / 1M USD)")
        print(f"   输出        = {out_disp} / 1K tokens  (${price['output']} / 1M USD)")
        print(f"   缓存读      = {cr_disp} / 1K tokens  (${price['cacheRead']} / 1M USD)")
        print(f"   缓存写      = {cw_disp} / 1K tokens  (${price['cacheWrite']} / 1M USD)")
        cfg = skill_config.load()
        print(f"\n   [货币：{cfg['currency']}", end="")
        if cfg["currency"] == "CNY":
            print(f"  汇率：1 USD = {cfg['fx_rate']} CNY  更新于 {cfg.get('fx_updated', '未知')}]")
        else:
            print("]")
    else:
        url = _pricing_url_hint(model_id)
        print(f"❌ {model_id} 不在内置价格表中。")
        print(f"   参考定价页：{url}")
        print(f"   如需 Agent 实时查询，运行激活流程或告知 Agent：")
        print(f'   "帮我查一下 {model_id} 的官方 API 价格并写入 models.json"')


def main():
    parser = argparse.ArgumentParser(description="models.json 价格自动填充工具")
    group = parser.add_mutually_exclusive_group(required=True)
    group.add_argument("--check",  action="store_true", help="检查缺少价格的模型")
    group.add_argument("--fill",   action="store_true", help="填充已知模型价格")
    group.add_argument("--model",  metavar="MODEL_ID",  help="查询单个模型价格")
    parser.add_argument("--dry-run", action="store_true",
                        help="配合 --fill 使用：预览变更，不实际写入")
    args = parser.parse_args()

    if args.check:
        cmd_check()
    elif args.fill:
        unfound = cmd_fill(dry_run=args.dry_run)
        if unfound:
            print("\n[hint] 对于内置表未收录的模型，Agent 可通过以下方式补全：")
            print("  1. 告知 Agent：\"帮我查一下 <模型名> 的官方 API 价格并写入 models.json\"")
            print("  2. Agent 会用 web_fetch 访问对应官方定价页，解析价格后调用本脚本写入。")
    elif args.model:
        cmd_model(args.model)


if __name__ == "__main__":
    main()
