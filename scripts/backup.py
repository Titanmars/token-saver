#!/usr/bin/env python3
"""
backup.py — Token Saver Skill: 工作区备份与回滚工具

Copyright (c) 2026 Woody. All rights reserved.
Token Saver Skill v2.3.0

用法：
  python3 backup.py pre-change                          # 创建快照
  python3 backup.py log "修改内容描述"                   # 记录变更计划
  python3 backup.py restore YYYYMMDD_HHMMSS             # 全量回滚
  python3 backup.py restore YYYYMMDD_HHMMSS --scope config
                                                       # 仅回滚配置文件（openclaw.json/models.json）
  python3 backup.py list                                # 列出所有快照
"""

import argparse
import json
import os
import shutil
import sys
from datetime import datetime, timezone, timedelta

_TZ = timezone(timedelta(hours=8))
_WORKSPACE = os.path.expanduser("~/.openclaw/workspace")
_SKILL_DIR = os.path.join(_WORKSPACE, "skills", "token-saver")
_BACKUP_DIR = os.path.join(_SKILL_DIR, "backups")
_CHANGELOG = os.path.join(_SKILL_DIR, "changelog.md")

_TARGETS = [
    "SOUL.md", "AGENTS.md", "MEMORY.md", "HEARTBEAT.md", "TOOLS.md", "IDENTITY.md",
]
_OPTIONAL_TARGETS = [
    os.path.expanduser("~/.openclaw/openclaw.json"),
    os.path.expanduser("~/.openclaw/models.json"),
]


def _now_str() -> str:
    return datetime.now(_TZ).strftime("%Y%m%d_%H%M%S")


def _append_changelog(entry: str) -> None:
    os.makedirs(os.path.dirname(_CHANGELOG), exist_ok=True)
    ts = datetime.now(_TZ).strftime("%Y-%m-%d %H:%M:%S")
    line = f"\n## {ts}\n{entry}\n"
    with open(_CHANGELOG, "a", encoding="utf-8") as f:
        f.write(line)


def cmd_pre_change() -> str:
    snap_id = _now_str()
    snap_dir = os.path.join(_BACKUP_DIR, snap_id)
    os.makedirs(snap_dir, exist_ok=True)

    saved = []
    for fname in _TARGETS:
        src = os.path.join(_WORKSPACE, fname)
        if os.path.exists(src):
            shutil.copy2(src, os.path.join(snap_dir, fname))
            saved.append(fname)

    for src in _OPTIONAL_TARGETS:
        if os.path.exists(src):
            dst_name = os.path.basename(src)
            shutil.copy2(src, os.path.join(snap_dir, dst_name))
            saved.append(dst_name)

    _append_changelog(f"**[备份]** 快照 ID：`{snap_id}`\n已备份：{', '.join(saved) if saved else '无'}")

    print(f"[backup] 快照已创建：{snap_id}")
    print(f"[backup] 已备份文件：{', '.join(saved) if saved else '无'}")
    print(f"[backup] 路径：{snap_dir}")
    print(f"\n备份 ID：{snap_id}（告知用户此 ID，方便回滚）")
    return snap_id


def cmd_log(message: str) -> None:
    _append_changelog(f"**[变更计划]** {message}")
    print(f"[changelog] 已记录：{message}")


def cmd_restore(snap_id: str, scope: str) -> None:
    snap_dir = os.path.join(_BACKUP_DIR, snap_id)
    if not os.path.isdir(snap_dir):
        print(f"[error] 快照不存在：{snap_id}")
        print(f"[hint]  可用快照：{_list_snaps()}")
        sys.exit(1)

    restored = []
    for fname in os.listdir(snap_dir):
        src = os.path.join(snap_dir, fname)

        if scope == "config" and fname not in {"openclaw.json", "models.json"}:
            continue

        if fname == "openclaw.json":
            dst = os.path.expanduser("~/.openclaw/openclaw.json")
        elif fname == "models.json":
            dst = os.path.expanduser("~/.openclaw/models.json")
        else:
            dst = os.path.join(_WORKSPACE, fname)

        os.makedirs(os.path.dirname(dst), exist_ok=True)
        shutil.copy2(src, dst)
        restored.append(fname)

    _append_changelog(
        f"**[回滚]** scope=`{scope}`，快照 `{snap_id}` 恢复：{', '.join(restored) if restored else '无'}"
    )

    print(f"[restore] 已回滚到快照：{snap_id}")
    print(f"[restore] scope={scope}")
    print(f"[restore] 恢复的文件：{', '.join(restored) if restored else '无'}")


def _list_snaps() -> list[str]:
    if not os.path.isdir(_BACKUP_DIR):
        return []
    return sorted(
        [d for d in os.listdir(_BACKUP_DIR) if os.path.isdir(os.path.join(_BACKUP_DIR, d))],
        reverse=True,
    )


def cmd_list() -> None:
    snaps = _list_snaps()
    if not snaps:
        print("[info] 暂无快照。")
        return
    print(f"[backups] 共 {len(snaps)} 个快照（最新在前）：")
    for s in snaps:
        snap_dir = os.path.join(_BACKUP_DIR, s)
        files = os.listdir(snap_dir)
        print(f"  {s}  ({len(files)} 个文件：{', '.join(sorted(files))})")


def main() -> None:
    parser = argparse.ArgumentParser(description="token-saver 备份与回滚工具")
    sub = parser.add_subparsers(dest="cmd")

    sub.add_parser("pre-change", help="创建工作区快照")

    p_log = sub.add_parser("log", help="记录变更计划")
    p_log.add_argument("message", help="变更内容描述")

    p_restore = sub.add_parser("restore", help="回滚到指定快照")
    p_restore.add_argument("snap_id", help="快照 ID（YYYYMMDD_HHMMSS）")
    p_restore.add_argument("--scope", choices=["all", "config"], default="all",
                           help="回滚范围：all=全量，config=仅配置文件")

    sub.add_parser("list", help="列出所有快照")

    args = parser.parse_args()
    if args.cmd == "pre-change":
        cmd_pre_change()
    elif args.cmd == "log":
        cmd_log(args.message)
    elif args.cmd == "restore":
        cmd_restore(args.snap_id, args.scope)
    elif args.cmd == "list":
        cmd_list()
    else:
        parser.print_help()
        sys.exit(1)


if __name__ == "__main__":
    main()
