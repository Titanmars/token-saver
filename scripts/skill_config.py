#!/usr/bin/env python3
"""
skill_config.py — Token Saver Skill 共享配置读写工具

Copyright (c) 2026 Woody. All rights reserved.
Token Saver Skill v2.3.0
"""

import json
import os
from contextlib import contextmanager
from datetime import datetime, timezone, timedelta

try:
    import fcntl
except Exception:  # pragma: no cover
    fcntl = None

_SKILL_ROOT = os.path.dirname(os.path.dirname(os.path.abspath(__file__)))
_CONFIG_FILE = os.path.join(_SKILL_ROOT, "config.json")

_DEFAULTS = {
    "currency": "USD",
    "fx_rate": 7.25,
    "fx_updated": "2026-03-29",
}


def _lock_path(path: str) -> str:
    return path + ".lock"


@contextmanager
def _file_lock(path: str):
    os.makedirs(os.path.dirname(path), exist_ok=True)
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


def load() -> dict:
    cfg = dict(_DEFAULTS)
    with _file_lock(_CONFIG_FILE):
        if os.path.exists(_CONFIG_FILE):
            try:
                cfg.update(json.loads(open(_CONFIG_FILE, encoding="utf-8").read()))
            except (json.JSONDecodeError, OSError):
                pass
    return cfg


def save(cfg: dict) -> None:
    with _file_lock(_CONFIG_FILE):
        tmp = _CONFIG_FILE + ".tmp"
        open(tmp, "w", encoding="utf-8").write(json.dumps(cfg, ensure_ascii=False, indent=2))
        os.replace(tmp, _CONFIG_FILE)


def fmt_cost(usd: float) -> str:
    cfg = load()
    if cfg.get("currency") == "CNY":
        return f"¥{usd * float(cfg.get('fx_rate', _DEFAULTS['fx_rate'])):.4f}"
    return f"${usd:.4f}"


if __name__ == "__main__":
    import argparse

    parser = argparse.ArgumentParser(description="token-saver Skill 配置工具")
    sub = parser.add_subparsers(dest="cmd")

    sub.add_parser("show", help="显示当前配置")
    p_set = sub.add_parser("set", help="设置货币和汇率")
    p_set.add_argument("--currency", choices=["USD", "CNY"])
    p_set.add_argument("--fx-rate", type=float)
    args = parser.parse_args()

    if args.cmd in (None, "show"):
        cfg = load()
        print(f"当前配置（{_CONFIG_FILE}）：")
        print(f"  currency  : {cfg['currency']}")
        if cfg["currency"] == "CNY":
            print(f"  fx_rate   : 1 USD = {cfg['fx_rate']} CNY（更新于 {cfg.get('fx_updated', '未知')}）")
    elif args.cmd == "set":
        cfg = load()
        changed = []
        if args.currency:
            cfg["currency"] = args.currency
            changed.append(f"currency={args.currency}")
        if args.fx_rate is not None:
            cfg["fx_rate"] = args.fx_rate
            cfg["fx_updated"] = datetime.now(timezone(timedelta(hours=8))).strftime("%Y-%m-%d")
            changed.append(f"fx_rate={args.fx_rate}")
        if changed:
            save(cfg)
            print("✅ 已更新：" + ", ".join(changed))
        else:
            print("[info] 未指定修改项")
