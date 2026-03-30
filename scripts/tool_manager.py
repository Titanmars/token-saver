#!/usr/bin/env python3
"""
tool_manager.py — Token Saver Skill: 生态工具安装、验证、健康检查与卸载

Copyright (c) 2026 Woody. All rights reserved.
Token Saver Skill v2.3.0

改进点：
- 非交互卸载：使用 --restore-mode none|safe|full，避免 input() 阻塞
- 安装前强校验备份：备份失败则中止
- 回滚双模式：safe=仅配置文件；full=完整文件
- 依赖预检：检查命令是否存在
- 全局安装保护：默认禁止全局安装，需 --allow-global 显式确认
"""

import argparse
import json
import os
import shutil
import subprocess
import sys
import urllib.request
from contextlib import contextmanager
from datetime import datetime, timezone, timedelta

try:
    import fcntl
except Exception:  # pragma: no cover
    fcntl = None

_TZ = timezone(timedelta(hours=8))
_WORKSPACE = os.path.expanduser("~/.openclaw/workspace")
_OC_JSON = os.path.expanduser("~/.openclaw/openclaw.json")
_SKILL_DIR = os.path.join(_WORKSPACE, "skills", "token-saver")
_STATE_FILE = os.path.join(_SKILL_DIR, "tool_state.json")
_BACKUP_PY = os.path.join(_SKILL_DIR, "scripts", "backup.py")

TOOLS: dict[str, dict] = {
    "qmd": {
        "description": "本地语义记忆搜索，节省 90% Token",
        "install_cmd": ["bun", "install", "-g", "qmd"],
        "uninstall_cmd": ["bun", "uninstall", "-g", "qmd"],
        "global_install": True,
        "config_patch": {
            ("memory", "backend"): "qmd",
            ("memory", "qmd", "enabled"): True,
            ("memory", "qmd", "max_retrievals"): 5,
            ("memory", "qmd", "truncation_limit"): 10,
            ("memory", "qmd", "timeout_ms"): 3000,
        },
        "config_keys": [("memory", "backend"), ("memory", "qmd")],
        "verify_cmd": ["qmd", "--version"],
        "health_cmd": ["qmd", "status"],
    },
    "memory-hygiene": {
        "description": "自动清理过期记忆，节省 30-40% Token",
        "install_cmd": ["openclaw", "skills", "install", "memory-hygiene"],
        "uninstall_cmd": ["openclaw", "skills", "uninstall", "memory-hygiene"],
        "global_install": False,
        "config_patch": {
            ("skills", "memory-hygiene", "enabled"): True,
            ("skills", "memory-hygiene", "autoClean"): True,
            ("skills", "memory-hygiene", "cleanInterval"): "24h",
            ("skills", "memory-hygiene", "keepImportant"): True,
        },
        "config_keys": [("skills", "memory-hygiene")],
        "verify_cmd": ["openclaw", "skills", "list"],
        "health_cmd": None,
    },
    "prompt-guard": {
        "description": "分层提示防御 + Token 缓存，节省 70%",
        "install_cmd": ["openclaw", "skills", "install", "prompt-guard"],
        "uninstall_cmd": ["openclaw", "skills", "uninstall", "prompt-guard"],
        "global_install": False,
        "config_patch": {
            ("skills", "prompt-guard", "enabled"): True,
            ("skills", "prompt-guard", "mode"): "tiered",
            ("skills", "prompt-guard", "cacheTTL"): "1h",
        },
        "config_keys": [("skills", "prompt-guard")],
        "verify_cmd": ["openclaw", "skills", "list"],
        "health_cmd": None,
    },
    "memory-search": {
        "description": "内置记忆检索，节省 50-60% Token",
        "install_cmd": None,
        "uninstall_cmd": None,
        "global_install": False,
        "config_patch": {
            ("memory", "search", "enabled"): True,
        },
        "config_keys": [("memory", "search")],
        "verify_cmd": None,
        "health_cmd": None,
    },
    # 注意：这是社区工具名称，不是本 Skill 的名称
    "token-saver": {
        "description": "社区 Token 加速器（第三方 Skill），高频调用收益明显",
        "install_cmd": ["openclaw", "skills", "install", "token-saver"],
        "uninstall_cmd": ["openclaw", "skills", "uninstall", "token-saver"],
        "global_install": False,
        "config_patch": {
            ("skills", "token-saver", "enabled"): True,
        },
        "config_keys": [("skills", "token-saver")],
        "verify_cmd": ["openclaw", "skills", "list"],
        "health_cmd": None,
    },
}


def _lock_path(path: str) -> str:
    return path + ".lock"


@contextmanager
def _file_lock(path: str):
    os.makedirs(os.path.dirname(path), exist_ok=True)
    lock_file = _lock_path(path)
    fd = open(lock_file, "w", encoding="utf-8")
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


def _load_state() -> dict:
    with _file_lock(_STATE_FILE):
        if os.path.exists(_STATE_FILE):
            return json.loads(open(_STATE_FILE, encoding="utf-8").read())
        return {}


def _save_state(state: dict) -> None:
    with _file_lock(_STATE_FILE):
        os.makedirs(os.path.dirname(_STATE_FILE), exist_ok=True)
        tmp = _STATE_FILE + ".tmp"
        open(tmp, "w", encoding="utf-8").write(json.dumps(state, ensure_ascii=False, indent=2))
        os.replace(tmp, _STATE_FILE)


def _load_oc_json() -> dict:
    with _file_lock(_OC_JSON):
        if not os.path.exists(_OC_JSON):
            return {}
        return json.loads(open(_OC_JSON, encoding="utf-8").read())


def _save_oc_json(data: dict) -> None:
    with _file_lock(_OC_JSON):
        os.makedirs(os.path.dirname(_OC_JSON), exist_ok=True)
        tmp = _OC_JSON + ".tmp"
        open(tmp, "w", encoding="utf-8").write(json.dumps(data, ensure_ascii=False, indent=2))
        os.replace(tmp, _OC_JSON)


def _set_nested(d: dict, keys: tuple, value) -> None:
    for k in keys[:-1]:
        d = d.setdefault(k, {})
    d[keys[-1]] = value


def _del_nested(d: dict, keys: tuple) -> None:
    try:
        node = d
        path = []
        for k in keys[:-1]:
            path.append((node, k))
            node = node[k]
        node.pop(keys[-1], None)
        for parent, k in reversed(path):
            if not parent[k]:
                parent.pop(k)
    except Exception:
        pass


def _apply_config_patch(patch: dict) -> None:
    data = _load_oc_json()
    for keys, value in patch.items():
        _set_nested(data, keys, value)
    _save_oc_json(data)


def _remove_config_keys(keys_list: list[tuple]) -> None:
    data = _load_oc_json()
    for keys in keys_list:
        _del_nested(data, keys)
    _save_oc_json(data)


def _require_cmd_exists(cmd: str) -> None:
    if shutil.which(cmd) is None:
        print(f"[error] 依赖缺失：未找到命令 `{cmd}`")
        print("[hint]  请先安装依赖后重试。")
        sys.exit(1)


def _check_network(tool_cmd: list[str], skip_network_check: bool) -> None:
    if skip_network_check:
        return
    url = "https://registry.npmjs.org" if tool_cmd and tool_cmd[0] == "bun" else "https://github.com"
    try:
        urllib.request.urlopen(url, timeout=5)
    except Exception:
        print(f"[warn] 网络预检失败：无法访问 {url}")
        print("[hint]  若你确认当前环境可离线安装/已有缓存，可加参数 --skip-network-check")
        sys.exit(1)


def _preflight_install(spec: dict, allow_global: bool, skip_network_check: bool) -> None:
    install_cmd = spec.get("install_cmd")
    if not install_cmd:
        return

    # 全局安装保护
    if spec.get("global_install") and not allow_global:
        print("[error] 该工具需要全局安装，默认已阻止（防止污染系统环境）。")
        print("[hint]  若你确认允许全局安装，请加参数：--allow-global")
        sys.exit(1)

    _require_cmd_exists(install_cmd[0])
    _check_network(install_cmd, skip_network_check)


def _do_backup(reason: str) -> str:
    result = subprocess.run(
        [sys.executable, _BACKUP_PY, "pre-change"],
        capture_output=True, text=True
    )
    if result.returncode != 0:
        print("[error] 创建备份失败，已中止安装。")
        print(result.stdout)
        print(result.stderr)
        sys.exit(1)

    snap_id = ""
    for line in result.stdout.splitlines():
        if line.startswith("[backup] 快照已创建："):
            snap_id = line.split("：", 1)[1].strip()
            break

    if not snap_id:
        print("[error] 备份输出未返回快照 ID，已中止安装。")
        print(result.stdout)
        sys.exit(1)

    subprocess.run([sys.executable, _BACKUP_PY, "log", reason], capture_output=True)
    return snap_id


def _do_restore(snap_id: str, scope: str = "all") -> bool:
    result = subprocess.run(
        [sys.executable, _BACKUP_PY, "restore", snap_id, "--scope", scope],
        capture_output=True, text=True
    )
    print(result.stdout)
    return result.returncode == 0


def _run_verify(tool_name: str, spec: dict) -> bool:
    if not spec["verify_cmd"]:
        data = _load_oc_json()
        first_key = next(iter(spec["config_patch"]))
        try:
            node = data
            for k in first_key:
                node = node[k]
            print("[verify] openclaw.json 配置已写入 ✓")
            return True
        except Exception:
            print("[verify] openclaw.json 配置未找到 ✗")
            return False

    result = subprocess.run(spec["verify_cmd"], capture_output=True, text=True)
    if result.returncode != 0:
        print(f"[verify] 失败（exit {result.returncode}）：{result.stderr[:200]}")
        return False

    if spec["verify_cmd"][0:3] == ["openclaw", "skills", "list"]:
        if tool_name in result.stdout:
            print(f"[verify] {tool_name} 出现在 skills list ✓")
            return True
        print(f"[verify] {tool_name} 未出现在 skills list ✗")
        return False

    print("[verify] 命令返回 0 ✓")
    return True


def cmd_install(tool_name: str, allow_global: bool, skip_network_check: bool) -> None:
    if tool_name not in TOOLS:
        print(f"[error] 未知工具：{tool_name}，可用：{list(TOOLS.keys())}")
        sys.exit(1)

    spec = TOOLS[tool_name]
    state = _load_state()

    if state.get(tool_name, {}).get("installed"):
        print(f"[info] {tool_name} 已安装，如需重新安装请先卸载。")
        return

    _preflight_install(spec, allow_global, skip_network_check)

    print(f"[install] 开始安装 {tool_name}（{spec['description']}）")
    print("[install] 步骤 1/4：创建备份...")
    snap_id = _do_backup(f"安装 {tool_name} 前备份")
    print(f"[install] 备份 ID：{snap_id}")

    if spec["install_cmd"]:
        print(f"[install] 步骤 2/4：运行 {' '.join(spec['install_cmd'])}...")
        result = subprocess.run(spec["install_cmd"], capture_output=True, text=True)
        print(result.stdout)
        if result.returncode != 0:
            print(f"[error] 安装命令失败：\n{result.stderr}")
            print(f"[rollback] 正在完整回滚到备份 {snap_id}...")
            _do_restore(snap_id, scope="all")
            sys.exit(1)
    else:
        print("[install] 步骤 2/4：无需安装命令（仅配置）。")

    print("[install] 步骤 3/4：写入 openclaw.json 配置...")
    _apply_config_patch(spec["config_patch"])

    print("[install] 步骤 4/4：验证安装...")
    if not _run_verify(tool_name, spec):
        print("[error] 验证失败，自动回滚...")
        if spec["install_cmd"] and spec["uninstall_cmd"]:
            subprocess.run(spec["uninstall_cmd"], capture_output=True, text=True)
        _do_restore(snap_id, scope="all")
        sys.exit(1)

    state[tool_name] = {
        "installed": True,
        "snap_id": snap_id,
        "installed_at": datetime.now(_TZ).isoformat(),
    }
    _save_state(state)

    print(f"\n✅ {tool_name} 安装成功！")
    print(f"📦 安装前备份 ID：{snap_id}")
    print("   卸载（默认安全回滚配置）：")
    print(f"   python3 tool_manager.py uninstall {tool_name} --restore-mode safe")


def cmd_verify(tool_name: str) -> None:
    if tool_name not in TOOLS:
        print(f"[error] 未知工具：{tool_name}")
        sys.exit(1)
    ok = _run_verify(tool_name, TOOLS[tool_name])
    if ok:
        print(f"✅ {tool_name} 验证通过")
    else:
        print(f"❌ {tool_name} 验证失败")
        sys.exit(1)


def cmd_health() -> None:
    state = _load_state()
    installed = [t for t, s in state.items() if s.get("installed")]
    if not installed:
        print("[health] 暂未通过 tool_manager 安装任何工具。")
        return

    all_ok = True
    for tool_name in installed:
        spec = TOOLS.get(tool_name)
        if not spec:
            continue
        print(f"── {tool_name} ──")
        ok = _run_verify(tool_name, spec)
        if spec["health_cmd"]:
            result = subprocess.run(spec["health_cmd"], capture_output=True, text=True)
            if result.returncode == 0:
                print(f"[health] {' '.join(spec['health_cmd'])} 正常 ✓")
            else:
                print(f"[health] {' '.join(spec['health_cmd'])} 异常 ✗")
                ok = False
        if not ok:
            all_ok = False
            snap_id = state.get(tool_name, {}).get("snap_id", "")
            print(f"⚠️  {tool_name} 异常，建议：python3 tool_manager.py uninstall {tool_name} --restore-mode safe")
            if snap_id:
                print(f"   备份 ID：{snap_id}")
        else:
            print(f"✅ {tool_name} 健康")

    if not all_ok:
        sys.exit(1)


def cmd_uninstall(tool_name: str, restore_mode: str) -> None:
    if tool_name not in TOOLS:
        print(f"[error] 未知工具：{tool_name}")
        sys.exit(1)

    spec = TOOLS[tool_name]
    state = _load_state()
    if not state.get(tool_name, {}).get("installed"):
        print(f"[info] {tool_name} 未通过 tool_manager 安装，跳过。")
        return

    snap_id = state[tool_name].get("snap_id", "")

    if spec["uninstall_cmd"]:
        print(f"[uninstall] 运行 {' '.join(spec['uninstall_cmd'])}...")
        result = subprocess.run(spec["uninstall_cmd"], capture_output=True, text=True)
        print(result.stdout)
        if result.returncode != 0:
            print(f"[warn] 卸载命令返回非零（{result.returncode}），继续清理配置...")

    print("[uninstall] 清理 openclaw.json 配置...")
    _remove_config_keys(spec["config_keys"])

    if snap_id and restore_mode != "none":
        scope = "config" if restore_mode == "safe" else "all"
        print(f"[uninstall] 执行回滚：mode={restore_mode}, scope={scope}, snap={snap_id}")
        _do_restore(snap_id, scope=scope)

    state[tool_name] = {
        "installed": False,
        "uninstalled_at": datetime.now(_TZ).isoformat(),
        "last_restore_mode": restore_mode,
    }
    _save_state(state)
    print(f"✅ {tool_name} 已卸载。")


def cmd_list() -> None:
    state = _load_state()
    print("生态工具安装状态：\n")
    for name, spec in TOOLS.items():
        s = state.get(name, {})
        if s.get("installed"):
            status = f"✅ 已安装  安装时间：{s.get('installed_at', '')[:16]}  备份ID：{s.get('snap_id', '无')}"
        else:
            status = "⬜ 未安装"
        print(f"  {name:<15} {status}")
        print(f"  {'':15} {spec['description']}")


def main() -> None:
    parser = argparse.ArgumentParser(description="OpenClaw 生态工具管理器（加固版）")
    sub = parser.add_subparsers(dest="cmd")

    p_install = sub.add_parser("install", help="安装工具（含备份+验证）")
    p_install.add_argument("tool", choices=list(TOOLS.keys()))
    p_install.add_argument("--allow-global", action="store_true",
                           help="允许全局安装（默认禁止）")
    p_install.add_argument("--skip-network-check", action="store_true",
                           help="跳过网络连通性预检")

    p_verify = sub.add_parser("verify", help="验证工具安装状态")
    p_verify.add_argument("tool", choices=list(TOOLS.keys()))

    sub.add_parser("health", help="所有已安装工具健康检查")

    p_uninst = sub.add_parser("uninstall", help="卸载工具并按模式回滚")
    p_uninst.add_argument("tool", choices=list(TOOLS.keys()))
    p_uninst.add_argument("--restore-mode", choices=["none", "safe", "full"], default="safe",
                          help="none=不回滚，safe=仅配置文件，full=完整回滚")

    sub.add_parser("list", help="列出工具安装状态")

    args = parser.parse_args()
    if args.cmd == "install":
        cmd_install(args.tool, allow_global=args.allow_global, skip_network_check=args.skip_network_check)
    elif args.cmd == "verify":
        cmd_verify(args.tool)
    elif args.cmd == "health":
        cmd_health()
    elif args.cmd == "uninstall":
        cmd_uninstall(args.tool, restore_mode=args.restore_mode)
    elif args.cmd == "list":
        cmd_list()
    else:
        parser.print_help()
        sys.exit(1)


if __name__ == "__main__":
    main()
