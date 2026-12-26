#!/usr/bin/env python3
from __future__ import annotations

import argparse
import curses
import datetime
import json
import locale
import os
import re
import shlex
import shutil
import subprocess
import sys
import tempfile
import time
import unicodedata
from dataclasses import dataclass, field
from typing import Optional

VERSION = "1.0.0"

SECTION_RE = re.compile(r"^\s*(Host|Match)(?:\s+|=)\s*(.+?)\s*$", re.IGNORECASE)
COMMENT_RE = re.compile(r"^\s*#\s*(.*?)\s*$")
DIVIDER_RE = re.compile(r"^\s*#\s*[-=*#]{3,}\s*$")
DESC_RE = re.compile(r"^\s*#\s*desc:\s*(.*?)\s*$", re.IGNORECASE)
DIRECTIVE_RE = re.compile(r"^\s*([A-Za-z][A-Za-z0-9]*)(?:\s*=\s*|\s+)(.+?)\s*$")

SORT_MODES = ("recent", "config", "name")

I18N = {
    "zh": {
        "sort.recent": "最近使用",
        "sort.config": "配置顺序",
        "sort.name": "名称 A-Z",
        "time.just_now": "刚刚",
        "time.min_ago": "{n}m前",
        "time.hour_ago": "{n}h前",
        "time.day_ago": "{n}d前",
        "err.alias_empty": "别名不能为空",
        "err.alias_invalid": "别名不能包含空格或通配符 (* ? !)",
        "err.alias_exists": "别名已存在: {alias}",
        "err.host_empty": "主机地址不能为空",
        "err.host_space": "主机地址不能包含空格",
        "err.port_nan": "端口必须是 1-65535 的数字",
        "err.port_range": "端口范围必须是 1-65535",
        "err.invalid_args": "参数无效",
        "form.edit_title": " 编辑服务器: {alias} ",
        "form.add_title": " 添加新服务器 ",
        "form.alias": "别名 (Host) *",
        "form.hostname": "主机 (HostName) *",
        "form.user": "用户 (User)",
        "form.port": "端口 (Port)",
        "form.identity": "密钥 (IdentityFile)",
        "form.desc": "备注 (Description)",
        "form.help": "[Tab/↑/↓] 切换字段  [Enter] 保存  [Esc] 取消",
        "form.help_key": "[Tab/↑/↓] 切换  [Ctrl+O] 选择密钥  [Enter] 保存  [Esc] 取消",
        "del.title": " 删除确认 ",
        "del.msg1": '确认删除服务器 "{alias}" ({target}) 吗？',
        "del.msg2": "修改前会自动备份原配置文件",
        "del.cancel": "[ 取消 (n/Esc) ]",
        "del.confirm": "[ 确认删除 (y) ]",
        "header.count_all": "共 {total} 台",
        "header.count_filtered": "{shown}/{total} 台",
        "header.sort": "排序: {mode}",
        "search.prefix": " 搜索 (/): ",
        "search.clear_hint": "{query}  (Esc 清除)",
        "search.placeholder": "按 / 输入关键词过滤别名、地址、用户或备注",
        "col.alias": "别名",
        "col.target": "目标地址",
        "col.last_used": "最近连接",
        "col.desc": "备注",
        "empty.none": "暂无服务器配置，按 [a] 添加第一台服务器",
        "empty.no_match": "未找到匹配的服务器，按 [Esc] 清除搜索",
        "info.key": "密钥: {val}",
        "info.desc": "备注: {val}",
        "footer.search": " [Enter] 连接选中  [↑/↓] 选择  [Tab] 完成筛选  [Esc] 清除搜索 ",
        "footer.normal": " [↑/↓] 选择 [Enter] 连接 [a] 添加 [e] 编辑 [d] 删除 [K] 密钥 [/] 搜索 [s] 排序 [q] 退出 ",
        "status.sort": "排序已切换为: {mode}",
        "status.added": "已添加服务器: {alias}",
        "status.add_failed": "添加失败: {err}",
        "status.updated": "已更新服务器: {alias}",
        "status.update_failed": "更新失败: {err}",
        "status.deleted": "已删除服务器: {alias}",
        "status.delete_failed": "删除失败: {err}",
        "cli.desc": "交互式 SSH 服务器 TUI 列表管理器",
        "cli.config_help": "SSH 配置文件路径",
        "cli.connecting": "正在连接 {alias} ...",
        "cli.no_ssh": "错误: 未找到 ssh 命令，请先安装 OpenSSH 客户端",
        "cli.key_help": "管理 SSH 密钥 (list / gen / import / delete)",
        "key.err.name_empty": "密钥名称不能为空",
        "key.err.name_invalid": "密钥名称只能包含字母、数字、.、_、-，且不能以 . 开头或以 .pub 结尾",
        "key.err.exists": "密钥已存在: {path}（如需覆盖请加 --force）",
        "key.err.not_found": "未找到密钥: {name}",
        "key.err.in_use": "密钥仍被以下服务器引用: {hosts}（如需强制删除请加 --force）",
        "key.err.no_keygen": "未找到 ssh-keygen 命令，请先安装 OpenSSH 客户端",
        "key.err.file_missing": "源文件不存在: {path}",
        "key.err.file_too_large": "源文件过大，不像有效私钥: {path}",
        "key.err.invalid_format": "不是有效的私钥内容（缺少 BEGIN/END PRIVATE KEY 标记）",
        "key.err.validate_failed": "私钥格式校验失败: {detail}",
        "key.err.gen_failed": "生成密钥失败: {detail}",
        "key.err.no_clipboard": "未检测到可用剪贴板工具（pbpaste / wl-paste / xclip / xsel）",
        "key.err.clipboard_empty": "剪贴板为空或不包含有效私钥",
        "key.err.passphrase_pub": "该私钥设有口令，无法自动提取公钥",
        "key.err.empty_input": "未读取到私钥内容",
        "key.prompt.paste": "请粘贴私钥内容，结束后按回车再按 Ctrl+D 保存:",
        "key.msg.generated": "已生成密钥: {path}",
        "key.msg.imported": "已导入私钥: {path} (0600)",
        "key.msg.imported_passphrase": "已导入加密私钥: {path} (0600，含口令未自动生成 .pub)",
        "key.msg.pub_saved": "对应公钥: {path}",
        "key.msg.fingerprint": "指纹: {fp}",
        "key.msg.copied": "已复制公钥到剪贴板",
        "key.msg.deleted": "已删除密钥: {path}",
        "key.list.empty": "暂无 SSH 密钥",
        "key.col.name": "名称",
        "key.col.mode": "权限",
        "key.col.type": "类型",
        "key.col.used": "关联主机",
        "key.modal.title": " SSH 密钥管理 ({dir}) ",
        "key.modal.empty": "暂无密钥，按 [g] 生成或 [i] 导入私钥",
        "key.modal.footer": " [↑/↓] 选择  [g] 生成  [i] 导入  [c] 复制公钥  [d] 删除  [Esc] 返回 ",
        "key.gen.title": " 生成新 SSH 密钥 (ed25519) ",
        "key.gen.name": "密钥名称 *",
        "key.gen.comment": "备注 (Comment)",
        "key.gen.help": "[Tab/↑/↓] 切换  [Enter] 生成  [Esc] 取消",
        "key.imp.title": " 导入 SSH 私钥 ",
        "key.imp.name": "保存名称 *",
        "key.imp.source": "文件路径 (留空读剪贴板)",
        "key.imp.help": "[Tab/↑/↓] 切换  [Enter] 导入  [Esc] 取消",
        "key.del.title": " 删除密钥确认 ",
        "key.del.msg1": '确认删除密钥 "{name}" ({path}) 吗？',
        "key.del.msg_used": "警告: 仍被以下主机引用: {hosts}",
        "key.del.msg_unused": "将同时删除对应的 .pub 公钥（不可恢复）",
        "key.status.generated_copied": "已生成密钥 {name}，公钥已复制到剪贴板",
        "key.status.generated": "已生成密钥 {name} ({path})",
        "key.status.imported": "已导入密钥 {name} ({path})",
        "key.status.imported_passphrase": "已导入加密私钥 {name} ({path})",
        "key.status.copied": "已复制 {name} 的公钥到剪贴板",
        "key.status.copy_failed": "复制失败: {err}",
        "key.status.deleted": "已删除密钥: {name}",
        "key.status.failed": "操作失败: {err}",
        "key.pick.title": " 选择 SSH 密钥 ",
        "key.pick.empty": "暂无可用密钥，可在主界面按 [K] 生成或导入",
        "key.pick.footer": " [↑/↓] 选择  [Enter] 填入  [Esc] 取消 ",
    },
    "en": {
        "sort.recent": "Recent",
        "sort.config": "Config order",
        "sort.name": "Name A-Z",
        "time.just_now": "just now",
        "time.min_ago": "{n}m ago",
        "time.hour_ago": "{n}h ago",
        "time.day_ago": "{n}d ago",
        "err.alias_empty": "Alias cannot be empty",
        "err.alias_invalid": "Alias cannot contain spaces or wildcards (* ? !)",
        "err.alias_exists": "Alias already exists: {alias}",
        "err.host_empty": "HostName cannot be empty",
        "err.host_space": "HostName cannot contain spaces",
        "err.port_nan": "Port must be a number between 1 and 65535",
        "err.port_range": "Port must be between 1 and 65535",
        "err.invalid_args": "Invalid arguments",
        "form.edit_title": " Edit Host: {alias} ",
        "form.add_title": " Add New Host ",
        "form.alias": "Alias (Host) *",
        "form.hostname": "HostName *",
        "form.user": "User",
        "form.port": "Port",
        "form.identity": "IdentityFile",
        "form.desc": "Description",
        "form.help": "[Tab/↑/↓] Switch field  [Enter] Save  [Esc] Cancel",
        "form.help_key": "[Tab/↑/↓] Switch  [Ctrl+O] Pick key  [Enter] Save  [Esc] Cancel",
        "del.title": " Confirm Delete ",
        "del.msg1": 'Delete host "{alias}" ({target})?',
        "del.msg2": "A backup will be created before saving",
        "del.cancel": "[ Cancel (n/Esc) ]",
        "del.confirm": "[ Delete (y) ]",
        "header.count_all": "{total} hosts",
        "header.count_filtered": "{shown}/{total} hosts",
        "header.sort": "Sort: {mode}",
        "search.prefix": " Search (/): ",
        "search.clear_hint": "{query}  (Esc to clear)",
        "search.placeholder": "Press / to filter by alias, host, user, or description",
        "col.alias": "Alias",
        "col.target": "Target",
        "col.last_used": "Last Used",
        "col.desc": "Description",
        "empty.none": "No hosts configured. Press [a] to add your first host.",
        "empty.no_match": "No matching hosts. Press [Esc] to clear search.",
        "info.key": "Key: {val}",
        "info.desc": "Desc: {val}",
        "footer.search": " [Enter] Connect  [↑/↓] Select  [Tab] Done  [Esc] Clear ",
        "footer.normal": " [↑/↓] Select [Enter] Conn [a] Add [e] Edit [d] Del [K] Keys [/] Find [s] Sort [q] Quit ",
        "status.sort": "Sort mode: {mode}",
        "status.added": "Added host: {alias}",
        "status.add_failed": "Failed to add host: {err}",
        "status.updated": "Updated host: {alias}",
        "status.update_failed": "Failed to update host: {err}",
        "status.deleted": "Deleted host: {alias}",
        "status.delete_failed": "Failed to delete host: {err}",
        "cli.desc": "Interactive TUI manager for SSH hosts",
        "cli.config_help": "Path to SSH config file",
        "cli.connecting": "Connecting to {alias} ...",
        "cli.no_ssh": "Error: ssh command not found. Please install an OpenSSH client.",
        "cli.key_help": "Manage SSH keys (list / gen / import / delete)",
        "key.err.name_empty": "Key name cannot be empty",
        "key.err.name_invalid": "Key name may only contain letters, digits, '.', '_', '-', and cannot start with '.' or end with '.pub'",
        "key.err.exists": "Key already exists: {path} (pass --force to overwrite)",
        "key.err.not_found": "Key not found: {name}",
        "key.err.in_use": "Key is still referenced by hosts: {hosts} (pass --force to delete anyway)",
        "key.err.no_keygen": "ssh-keygen not found. Please install an OpenSSH client.",
        "key.err.file_missing": "Source file not found: {path}",
        "key.err.file_too_large": "Source file is too large to be an SSH private key: {path}",
        "key.err.invalid_format": "Invalid private key format (missing BEGIN/END PRIVATE KEY markers)",
        "key.err.validate_failed": "Private key validation failed: {detail}",
        "key.err.gen_failed": "Failed to generate key: {detail}",
        "key.err.no_clipboard": "No clipboard tool found (pbpaste / wl-paste / xclip / xsel)",
        "key.err.clipboard_empty": "Clipboard is empty or does not contain a private key",
        "key.err.passphrase_pub": "Private key is passphrase-protected; cannot extract public key automatically",
        "key.err.empty_input": "No private key content provided",
        "key.prompt.paste": "Paste private key below, then press Enter and Ctrl+D to save:",
        "key.msg.generated": "Generated key: {path}",
        "key.msg.imported": "Imported private key: {path} (0600)",
        "key.msg.imported_passphrase": "Imported encrypted private key: {path} (0600; passphrase set, .pub skipped)",
        "key.msg.pub_saved": "Public key: {path}",
        "key.msg.fingerprint": "Fingerprint: {fp}",
        "key.msg.copied": "Public key copied to clipboard",
        "key.msg.deleted": "Deleted key: {path}",
        "key.list.empty": "No SSH keys found",
        "key.col.name": "Name",
        "key.col.mode": "Mode",
        "key.col.type": "Type",
        "key.col.used": "Used By",
        "key.modal.title": " SSH Keys ({dir}) ",
        "key.modal.empty": "No SSH keys found. Press [g] to generate or [i] to import.",
        "key.modal.footer": " [↑/↓] Select  [g] Generate  [i] Import  [c] Copy Pub  [d] Delete  [Esc] Back ",
        "key.gen.title": " Generate SSH Key (ed25519) ",
        "key.gen.name": "Key Name *",
        "key.gen.comment": "Comment",
        "key.gen.help": "[Tab/↑/↓] Switch  [Enter] Generate  [Esc] Cancel",
        "key.imp.title": " Import SSH Private Key ",
        "key.imp.name": "Key Name *",
        "key.imp.source": "File (blank=clipboard)",
        "key.imp.help": "[Tab/↑/↓] Switch  [Enter] Import  [Esc] Cancel",
        "key.del.title": " Confirm Key Delete ",
        "key.del.msg1": 'Delete SSH key "{name}" ({path})?',
        "key.del.msg_used": "Warning: still referenced by: {hosts}",
        "key.del.msg_unused": "The matching .pub file will also be deleted permanently",
        "key.status.generated_copied": "Generated {name} (public key copied to clipboard)",
        "key.status.generated": "Generated {name} ({path})",
        "key.status.imported": "Imported {name} ({path})",
        "key.status.imported_passphrase": "Imported encrypted key {name} ({path})",
        "key.status.copied": "Copied public key for {name} to clipboard",
        "key.status.copy_failed": "Copy failed: {err}",
        "key.status.deleted": "Deleted key: {name}",
        "key.status.failed": "Failed: {err}",
        "key.pick.title": " Pick SSH Key ",
        "key.pick.empty": "No keys found. Press [K] on the main list to generate or import.",
        "key.pick.footer": " [↑/↓] Select  [Enter] Choose  [Esc] Cancel ",
    },
}


def detect_lang() -> str:
    override = os.environ.get("SSHLIST_LANG", "").strip().lower()
    if override.startswith("zh"):
        return "zh"
    if override.startswith("en"):
        return "en"
    for var in ("LC_ALL", "LC_MESSAGES", "LANG", "LANGUAGE"):
        val = os.environ.get(var, "").strip().lower()
        if val and val not in ("c", "posix"):
            return "zh" if val.startswith("zh") else "en"
    return "en"


def t(key: str, **kwargs) -> str:
    lang = detect_lang()
    template = I18N.get(lang, I18N["en"]).get(key, I18N["en"].get(key, key))
    return template.format(**kwargs) if kwargs else template


def sort_label(mode: str) -> str:
    return t(f"sort.{mode}")


def char_width(ch: str) -> int:
    if not ch:
        return 0
    if unicodedata.combining(ch):
        return 0
    if unicodedata.category(ch).startswith("C"):
        return 0
    if unicodedata.east_asian_width(ch) in ("W", "F"):
        return 2
    return 1


def display_width(text: str) -> int:
    return sum(char_width(ch) for ch in text)


def truncate_to_width(text: str, max_cols: int) -> str:
    if max_cols <= 0:
        return ""
    if display_width(text) <= max_cols:
        return text
    if max_cols == 1:
        return "…"
    out = []
    width = 0
    limit = max_cols - 1
    for ch in text:
        cw = char_width(ch)
        if width + cw > limit:
            break
        out.append(ch)
        width += cw
    out.append("…")
    return "".join(out)


def pad_to_width(text: str, target_cols: int) -> str:
    clipped = truncate_to_width(text, target_cols)
    cur = display_width(clipped)
    if cur < target_cols:
        return clipped + (" " * (target_cols - cur))
    return clipped


def safe_addstr(win, y: int, x: int, text: str, attr: int = 0) -> None:
    max_y, max_x = win.getmaxyx()
    if y < 0 or y >= max_y or x < 0 or x >= max_x:
        return
    avail = max_x - x - (1 if y == max_y - 1 else 0)
    if avail <= 0:
        return
    clipped = truncate_to_width(text, avail)
    try:
        win.addstr(y, x, clipped, attr)
    except curses.error:
        pass


def parse_tokens(text: str) -> list[str]:
    try:
        return shlex.split(text)
    except ValueError:
        return text.split()


def strip_quotes(val: str) -> str:
    val = val.strip()
    if len(val) >= 2 and val[0] == val[-1] and val[0] in ('"', "'"):
        return val[1:-1]
    return val


def format_ssh_value(val: str) -> str:
    if any(ch.isspace() for ch in val):
        escaped = val.replace('"', '\\"')
        return f'"{escaped}"'
    return val


def format_last_used(ts: Optional[float], now: Optional[float] = None) -> str:
    if ts is None:
        return "-"
    cur = time.time() if now is None else now
    delta = max(0.0, cur - ts)
    if delta < 60:
        return t("time.just_now")
    if delta < 3600:
        return t("time.min_ago", n=int(delta // 60))
    if delta < 86400:
        return t("time.hour_ago", n=int(delta // 3600))
    if delta < 30 * 86400:
        return t("time.day_ago", n=int(delta // 86400))
    return datetime.datetime.fromtimestamp(ts).strftime("%Y-%m-%d")


@dataclass
class HostEntry:
    section_index: int
    alias: str
    hostname: str = ""
    user: str = ""
    port: str = "22"
    identity_file: str = ""
    desc: str = ""
    config_order: int = 0

    def target_display(self) -> str:
        host = self.hostname or self.alias
        prefix = f"{self.user}@" if self.user else ""
        suffix = f":{self.port}" if self.port and self.port != "22" else ""
        return f"{prefix}{host}{suffix}"


@dataclass
class ConfigSection:
    kind: str
    raw_lines: list[str] = field(default_factory=list)
    has_header_comment: bool = False


class StateManager:
    def __init__(self, state_path: str) -> None:
        self.state_path = os.path.expanduser(state_path)
        self.sort_mode = "recent"
        self.last_used: dict[str, float] = {}
        self.load()

    def state_dir(self) -> str:
        return os.path.dirname(self.state_path)

    def load(self) -> None:
        if not os.path.exists(self.state_path):
            return
        try:
            with open(self.state_path, "r", encoding="utf-8") as fh:
                data = json.load(fh)
            if isinstance(data, dict):
                mode = data.get("sort_mode")
                if mode in SORT_MODES:
                    self.sort_mode = mode
                used = data.get("last_used")
                if isinstance(used, dict):
                    self.last_used = {
                        str(k): float(v)
                        for k, v in used.items()
                        if isinstance(v, (int, float))
                    }
        except (OSError, ValueError, TypeError):
            self.sort_mode = "recent"
            self.last_used = {}

    def save(self) -> None:
        parent = self.state_dir()
        if parent:
            os.makedirs(parent, exist_ok=True)
        payload = {
            "sort_mode": self.sort_mode,
            "last_used": self.last_used,
        }
        tmp_path = None
        try:
            with tempfile.NamedTemporaryFile(
                "w",
                encoding="utf-8",
                dir=parent or ".",
                prefix=".state.",
                suffix=".tmp",
                delete=False,
            ) as fh:
                tmp_path = fh.name
                json.dump(payload, fh, ensure_ascii=False, indent=2)
                fh.write("\n")
            os.chmod(tmp_path, 0o600)
            os.replace(tmp_path, self.state_path)
        except OSError:
            if tmp_path and os.path.exists(tmp_path):
                try:
                    os.unlink(tmp_path)
                except OSError:
                    pass

    def record_use(self, alias: str) -> None:
        self.last_used[alias] = time.time()
        self.save()

    def rename_alias(self, old_alias: str, new_alias: str) -> None:
        if old_alias != new_alias and old_alias in self.last_used:
            self.last_used[new_alias] = self.last_used.pop(old_alias)
            self.save()

    def remove_alias(self, alias: str) -> None:
        if alias in self.last_used:
            self.last_used.pop(alias, None)
            self.save()

    def cycle_sort_mode(self) -> str:
        idx = SORT_MODES.index(self.sort_mode)
        self.sort_mode = SORT_MODES[(idx + 1) % len(SORT_MODES)]
        self.save()
        return self.sort_mode

    def sort_hosts(self, hosts: list[HostEntry]) -> list[HostEntry]:
        if self.sort_mode == "config":
            return sorted(hosts, key=lambda h: h.config_order)
        if self.sort_mode == "name":
            return sorted(hosts, key=lambda h: (h.alias.lower(), h.alias, h.config_order))
        used_hosts = [h for h in hosts if h.alias in self.last_used]
        unused_hosts = [h for h in hosts if h.alias not in self.last_used]
        used_hosts.sort(key=lambda h: (-self.last_used[h.alias], h.config_order))
        unused_hosts.sort(key=lambda h: h.config_order)
        return used_hosts + unused_hosts


class SSHConfigManager:
    def __init__(self, config_path: str, backup_dir: str) -> None:
        self.config_path = os.path.expanduser(config_path)
        self.backup_dir = os.path.expanduser(backup_dir)
        self.sections: list[ConfigSection] = []
        self.hosts: list[HostEntry] = []
        self.load()

    def load(self) -> list[HostEntry]:
        if not os.path.exists(self.config_path):
            self.sections = []
            self.hosts = []
            return self.hosts
        with open(self.config_path, "r", encoding="utf-8", errors="replace") as fh:
            raw = fh.read()
        lines = raw.splitlines(keepends=True)
        normalized = [ln if ln.endswith("\n") else ln + "\n" for ln in lines]
        self.sections = self._split_sections(normalized)
        self.hosts = self._extract_hosts()
        return self.hosts

    def _split_sections(self, lines: list[str]) -> list[ConfigSection]:
        starts: list[tuple[int, str]] = []
        for idx, line in enumerate(lines):
            match = SECTION_RE.match(line)
            if match:
                starts.append((idx, match.group(1).lower()))
        if not starts:
            if not lines:
                return []
            return [ConfigSection(kind="preamble", raw_lines=list(lines), has_header_comment=False)]

        adjusted: list[tuple[int, str, bool]] = []
        for pos, (idx, kind) in enumerate(starts):
            prev_directive_idx = starts[pos - 1][0] if pos > 0 else -1
            attach = False
            if idx - 1 > prev_directive_idx and idx - 1 >= 0:
                prev_line = lines[idx - 1]
                if (
                    COMMENT_RE.match(prev_line)
                    and not DIVIDER_RE.match(prev_line)
                    and not DESC_RE.match(prev_line)
                ):
                    if idx - 1 == 0 or lines[idx - 2].strip() == "":
                        attach = True
            adjusted.append((idx - 1 if attach else idx, kind, attach))

        sections: list[ConfigSection] = []
        if adjusted[0][0] > 0:
            sections.append(
                ConfigSection(
                    kind="preamble",
                    raw_lines=lines[: adjusted[0][0]],
                    has_header_comment=False,
                )
            )
        for pos, (start_idx, kind, has_hc) in enumerate(adjusted):
            end_idx = adjusted[pos + 1][0] if pos + 1 < len(adjusted) else len(lines)
            sections.append(
                ConfigSection(
                    kind=kind,
                    raw_lines=lines[start_idx:end_idx],
                    has_header_comment=has_hc,
                )
            )
        return sections

    def _extract_hosts(self) -> list[HostEntry]:
        hosts: list[HostEntry] = []
        order = 0
        for sec_idx, sec in enumerate(self.sections):
            if sec.kind != "host":
                continue
            host_line_idx = 1 if sec.has_header_comment else 0
            if host_line_idx >= len(sec.raw_lines):
                continue
            m = SECTION_RE.match(sec.raw_lines[host_line_idx])
            if not m:
                continue
            tokens = parse_tokens(m.group(2))
            concrete = [t for t in tokens if not any(c in t for c in "*?!")]
            if not concrete:
                continue
            alias = concrete[0]
            hostname = ""
            user = ""
            port = "22"
            identity_file = ""
            seen_keys: set[str] = set()
            internal_desc: Optional[str] = None

            for line in sec.raw_lines[host_line_idx + 1 :]:
                dm = DESC_RE.match(line)
                if dm:
                    if internal_desc is None:
                        internal_desc = dm.group(1).strip()
                    continue
                if COMMENT_RE.match(line):
                    continue
                kv = DIRECTIVE_RE.match(line)
                if not kv:
                    continue
                key = kv.group(1).lower()
                val = strip_quotes(kv.group(2))
                if key in seen_keys:
                    continue
                seen_keys.add(key)
                if key == "hostname":
                    hostname = val
                elif key == "user":
                    user = val
                elif key == "port":
                    port = val or "22"
                elif key == "identityfile":
                    identity_file = val

            if internal_desc is not None:
                desc = internal_desc
            elif sec.has_header_comment:
                hc = COMMENT_RE.match(sec.raw_lines[0])
                desc = hc.group(1).strip() if hc else ""
            else:
                desc = ""

            hosts.append(
                HostEntry(
                    section_index=sec_idx,
                    alias=alias,
                    hostname=hostname,
                    user=user,
                    port=port,
                    identity_file=identity_file,
                    desc=desc,
                    config_order=order,
                )
            )
            order += 1
        return hosts

    def validate(
        self,
        alias: str,
        hostname: str,
        user: str,
        port: str,
        identity_file: str,
        desc: str,
        exclude_section: Optional[int] = None,
    ) -> tuple[Optional[tuple[str, str, str, str, str, str]], Optional[tuple[int, str]]]:
        alias = alias.strip()
        hostname = hostname.strip()
        user = user.strip()
        port = port.strip() or "22"
        identity_file = identity_file.strip()
        desc = desc.replace("\r", "").replace("\n", "").strip()

        if not alias:
            return None, (0, t("err.alias_empty"))
        if any(ch.isspace() for ch in alias) or any(ch in alias for ch in "*?!"):
            return None, (0, t("err.alias_invalid"))
        for host in self.hosts:
            if host.section_index != exclude_section and host.alias == alias:
                return None, (0, t("err.alias_exists", alias=alias))
        if not hostname:
            return None, (1, t("err.host_empty"))
        if any(ch.isspace() for ch in hostname):
            return None, (1, t("err.host_space"))
        if not port.isdigit():
            return None, (3, t("err.port_nan"))
        port_num = int(port)
        if port_num < 1 or port_num > 65535:
            return None, (3, t("err.port_range"))

        return (alias, hostname, user, str(port_num), identity_file, desc), None

    def _backup_config(self) -> Optional[str]:
        if not os.path.exists(self.config_path):
            return None
        os.makedirs(self.backup_dir, mode=0o700, exist_ok=True)
        stamp = datetime.datetime.now().strftime("%Y%m%d-%H%M%S-%f")
        backup_path = os.path.join(self.backup_dir, f"config.{stamp}.bak")
        shutil.copy2(self.config_path, backup_path)
        os.chmod(backup_path, 0o600)
        existing = sorted(
            (
                os.path.join(self.backup_dir, name)
                for name in os.listdir(self.backup_dir)
                if name.startswith("config.") and name.endswith(".bak")
            ),
            reverse=True,
        )
        for old_path in existing[20:]:
            try:
                os.unlink(old_path)
            except OSError:
                pass
        return backup_path

    def _write_sections(self) -> None:
        self._backup_config()
        parent = os.path.dirname(os.path.abspath(self.config_path))
        if parent and not os.path.exists(parent):
            if os.path.basename(parent) == ".ssh":
                os.makedirs(parent, mode=0o700, exist_ok=True)
            else:
                os.makedirs(parent, exist_ok=True)
        existed = os.path.exists(self.config_path)
        mode = os.stat(self.config_path).st_mode & 0o777 if existed else 0o600
        content = "".join("".join(sec.raw_lines) for sec in self.sections)
        tmp_path = None
        try:
            with tempfile.NamedTemporaryFile(
                "w",
                encoding="utf-8",
                dir=parent or ".",
                prefix=".config.",
                suffix=".tmp",
                delete=False,
            ) as fh:
                tmp_path = fh.name
                fh.write(content)
            os.chmod(tmp_path, mode)
            os.replace(tmp_path, self.config_path)
        except OSError:
            if tmp_path and os.path.exists(tmp_path):
                try:
                    os.unlink(tmp_path)
                except OSError:
                    pass
            raise

    def add_host(
        self,
        alias: str,
        hostname: str,
        user: str,
        port: str,
        identity_file: str,
        desc: str,
    ) -> str:
        cleaned, err = self.validate(alias, hostname, user, port, identity_file, desc)
        if err is not None or cleaned is None:
            raise ValueError(err[1] if err else t("err.invalid_args"))
        alias, hostname, user, port, identity_file, desc = cleaned

        if self.sections:
            last_lines = self.sections[-1].raw_lines
            if last_lines and last_lines[-1].strip() != "":
                last_lines.append("\n")

        block = [f"Host {format_ssh_value(alias)}\n"]
        if desc:
            block.append(f"    # desc: {desc}\n")
        block.append(f"    HostName {format_ssh_value(hostname)}\n")
        if user:
            block.append(f"    User {format_ssh_value(user)}\n")
        if port and port != "22":
            block.append(f"    Port {port}\n")
        if identity_file:
            block.append(f"    IdentityFile {format_ssh_value(identity_file)}\n")

        self.sections.append(ConfigSection(kind="host", raw_lines=block, has_header_comment=False))
        self._write_sections()
        self.load()
        return alias

    def update_host(
        self,
        host: HostEntry,
        alias: str,
        hostname: str,
        user: str,
        port: str,
        identity_file: str,
        desc: str,
    ) -> str:
        cleaned, err = self.validate(
            alias,
            hostname,
            user,
            port,
            identity_file,
            desc,
            exclude_section=host.section_index,
        )
        if err is not None or cleaned is None:
            raise ValueError(err[1] if err else t("err.invalid_args"))
        alias, hostname, user, port, identity_file, desc = cleaned

        sec = self.sections[host.section_index]
        raw = list(sec.raw_lines)
        host_line_idx = 1 if sec.has_header_comment else 0

        host_line = raw[host_line_idx]
        lead_match = re.match(r"^(\s*)", host_line)
        host_lead = lead_match.group(1) if lead_match else ""
        hm = SECTION_RE.match(host_line)
        if hm:
            tokens = parse_tokens(hm.group(2))
            replaced = False
            new_tokens = []
            for tok in tokens:
                if not replaced and tok == host.alias:
                    new_tokens.append(format_ssh_value(alias))
                    replaced = True
                else:
                    new_tokens.append(format_ssh_value(tok))
            if not replaced:
                new_tokens.insert(0, format_ssh_value(alias))
            raw[host_line_idx] = f"{host_lead}Host {' '.join(new_tokens)}\n"

        indent = "    "
        for line in raw[host_line_idx + 1 :]:
            if line.strip() and not COMMENT_RE.match(line):
                im = re.match(r"^(\s+)", line)
                if im:
                    indent = im.group(1)
                    break

        desc_indices = [
            i for i in range(host_line_idx + 1, len(raw)) if DESC_RE.match(raw[i])
        ]
        if desc_indices:
            if desc:
                raw[desc_indices[0]] = f"{indent}# desc: {desc}\n"
                for idx in reversed(desc_indices[1:]):
                    del raw[idx]
            else:
                for idx in reversed(desc_indices):
                    del raw[idx]
                if sec.has_header_comment:
                    del raw[0]
                    sec.has_header_comment = False
                    host_line_idx = 0
        elif sec.has_header_comment:
            if desc:
                raw[0] = f"# {desc}\n"
            else:
                del raw[0]
                sec.has_header_comment = False
                host_line_idx = 0
        elif desc:
            raw.insert(host_line_idx + 1, f"{indent}# desc: {desc}\n")

        managed = [
            ("HostName", hostname),
            ("User", user),
            ("Port", "" if port in ("", "22") else port),
            ("IdentityFile", identity_file),
        ]
        for key, val in managed:
            key_lower = key.lower()
            matches = []
            for i in range(host_line_idx + 1, len(raw)):
                if COMMENT_RE.match(raw[i]):
                    continue
                kv = DIRECTIVE_RE.match(raw[i])
                if kv and kv.group(1).lower() == key_lower:
                    matches.append(i)
            if val:
                new_line = f"{indent}{key} {format_ssh_value(val)}\n"
                if matches:
                    raw[matches[0]] = new_line
                    for idx in reversed(matches[1:]):
                        del raw[idx]
                else:
                    insert_idx = len(raw)
                    while insert_idx > host_line_idx + 1 and raw[insert_idx - 1].strip() == "":
                        insert_idx -= 1
                    raw.insert(insert_idx, new_line)
            else:
                for idx in reversed(matches):
                    del raw[idx]

        sec.raw_lines = raw
        self._write_sections()
        self.load()
        return alias

    def delete_host(self, host: HostEntry) -> None:
        idx = host.section_index
        del self.sections[idx]
        if idx > 0 and idx < len(self.sections):
            prev_lines = self.sections[idx - 1].raw_lines
            while (
                len(prev_lines) >= 2
                and prev_lines[-1].strip() == ""
                and prev_lines[-2].strip() == ""
            ):
                prev_lines.pop()
        if idx == 0 and self.sections:
            first_lines = self.sections[0].raw_lines
            while first_lines and first_lines[0].strip() == "":
                first_lines.pop(0)
        self._write_sections()
        self.load()


def init_colors() -> dict[str, int]:
    styles = {
        "header": curses.A_REVERSE | curses.A_BOLD,
        "selected": curses.A_REVERSE | curses.A_BOLD,
        "col_header": curses.A_BOLD | curses.A_UNDERLINE,
        "accent": curses.A_BOLD,
        "muted": curses.A_DIM,
        "error": curses.A_BOLD,
        "ok": curses.A_BOLD,
        "modal_border": curses.A_BOLD,
        "footer": curses.A_REVERSE,
        "danger": curses.A_REVERSE | curses.A_BOLD,
    }
    if not curses.has_colors():
        return styles
    curses.use_default_colors()
    curses.init_pair(1, curses.COLOR_BLACK, curses.COLOR_CYAN)
    curses.init_pair(2, curses.COLOR_BLACK, curses.COLOR_GREEN)
    curses.init_pair(3, curses.COLOR_CYAN, -1)
    curses.init_pair(4, curses.COLOR_YELLOW, -1)
    curses.init_pair(5, curses.COLOR_RED, -1)
    curses.init_pair(6, curses.COLOR_GREEN, -1)
    curses.init_pair(7, curses.COLOR_WHITE, curses.COLOR_RED)
    curses.init_pair(8, curses.COLOR_WHITE, curses.COLOR_BLUE)
    styles["header"] = curses.color_pair(1) | curses.A_BOLD
    styles["selected"] = curses.color_pair(2) | curses.A_BOLD
    styles["col_header"] = curses.color_pair(3) | curses.A_BOLD
    styles["accent"] = curses.color_pair(4) | curses.A_BOLD
    styles["muted"] = curses.A_DIM
    styles["error"] = curses.color_pair(5) | curses.A_BOLD
    styles["ok"] = curses.color_pair(6) | curses.A_BOLD
    styles["modal_border"] = curses.color_pair(3) | curses.A_BOLD
    styles["footer"] = curses.color_pair(8)
    styles["danger"] = curses.color_pair(7) | curses.A_BOLD
    return styles


def draw_box(win, top: int, left: int, height: int, width: int, attr: int) -> None:
    if height < 2 or width < 2:
        return
    horiz = "─" * (width - 2)
    safe_addstr(win, top, left, "┌" + horiz + "┐", attr)
    for row in range(top + 1, top + height - 1):
        safe_addstr(win, row, left, "│" + (" " * (width - 2)) + "│", attr)
    safe_addstr(win, top + height - 1, left, "└" + horiz + "┘", attr)


def visible_slice_for_input(text: str, cursor: int, box_width: int) -> tuple[str, int]:
    if box_width <= 0:
        return "", 0
    cursor = max(0, min(cursor, len(text)))
    start = 0
    max_cursor_cols = max(0, box_width - 1)
    while start < cursor and display_width(text[start:cursor]) > max_cursor_cols:
        start += 1
    visible_chars = []
    cur_w = 0
    for ch in text[start:]:
        cw = char_width(ch)
        if cur_w + cw > box_width:
            break
        visible_chars.append(ch)
        cur_w += cw
    cursor_col = display_width(text[start:cursor])
    return "".join(visible_chars), cursor_col


def read_key(stdscr):
    try:
        return stdscr.get_wch()
    except curses.error:
        return None


def is_enter(ch) -> bool:
    return ch in ("\n", "\r", curses.KEY_ENTER, 10, 13)


def is_backspace(ch) -> bool:
    return ch in (curses.KEY_BACKSPACE, "\x7f", "\x08", 127, 8)


def is_esc(ch) -> bool:
    return ch in ("\x1b", 27)


def resolve_identity_input(raw_val: str, key_mgr: SSHKeyManager) -> str:
    val = raw_val.strip()
    if not val:
        return ""
    if "/" in val or "~" in val or os.sep in val:
        if val.endswith(".pub"):
            base_val = val[:-4]
            if os.path.isfile(os.path.expanduser(base_val)):
                return base_val
        return val
    candidates = [val[:-4], val] if val.endswith(".pub") else [val]
    for cand in candidates:
        in_keys = os.path.join(key_mgr.keys_dir, cand)
        if os.path.isfile(in_keys):
            return shorten_home(in_keys)
        in_ssh = os.path.join(key_mgr.ssh_dir, cand)
        if os.path.isfile(in_ssh):
            return shorten_home(in_ssh)
    return val


def open_key_picker_modal(
    stdscr,
    styles: dict[str, int],
    cfg: SSHConfigManager,
    key_mgr: SSHKeyManager,
    current_value: str = "",
) -> Optional[str]:
    keys = key_mgr.list_keys(cfg.hosts)
    selected_idx = 0
    if current_value.strip():
        cur_real = os.path.realpath(os.path.expanduser(current_value.strip()))
        for idx, item in enumerate(keys):
            if os.path.realpath(item.path) == cur_real or item.name == current_value.strip():
                selected_idx = idx
                break
    scroll_offset = 0

    try:
        curses.curs_set(0)
    except curses.error:
        pass

    while True:
        max_y, max_x = stdscr.getmaxyx()
        modal_h = max(10, min(max_y - 2, 14))
        modal_w = max(50, min(max_x - 2, 70))
        top = max(0, (max_y - modal_h) // 2)
        left = max(0, (max_x - modal_w) // 2)

        draw_box(stdscr, top, left, modal_h, modal_w, styles["modal_border"])
        title = t("key.pick.title")
        title_x = left + max(2, (modal_w - display_width(title)) // 2)
        safe_addstr(stdscr, top, title_x, title, styles["header"])

        inner_w = max(20, modal_w - 4)
        list_top = top + 2
        list_height = max(1, modal_h - 4)
        if keys:
            selected_idx = max(0, min(selected_idx, len(keys) - 1))
        if selected_idx < scroll_offset:
            scroll_offset = selected_idx
        elif selected_idx >= scroll_offset + list_height:
            scroll_offset = selected_idx - list_height + 1
        scroll_offset = max(0, min(scroll_offset, max(0, len(keys) - list_height)))

        if not keys:
            empty_msg = t("key.pick.empty")
            mid_y = list_top + list_height // 2
            mid_x = left + max(2, (modal_w - display_width(empty_msg)) // 2)
            safe_addstr(stdscr, mid_y, mid_x, pad_to_width(empty_msg, inner_w), styles["muted"])
        else:
            name_w = max(12, min(22, int(inner_w * 0.34)))
            type_w = 9
            path_w = max(10, inner_w - 2 - name_w - 2 - type_w - 2)
            for row_offset in range(list_height):
                idx = scroll_offset + row_offset
                if idx >= len(keys):
                    break
                item = keys[idx]
                is_sel = idx == selected_idx
                marker = "> " if is_sel else "  "
                row_text = (
                    marker
                    + pad_to_width(item.name, name_w)
                    + "  "
                    + pad_to_width(item.key_type or "-", type_w)
                    + "  "
                    + pad_to_width(item.display_path, path_w)
                )
                row_attr = styles["selected"] if is_sel else 0
                safe_addstr(stdscr, list_top + row_offset, left + 2, pad_to_width(row_text, inner_w), row_attr)

        footer_row = top + modal_h - 2
        if footer_row > top + 1:
            safe_addstr(stdscr, footer_row, left + 2, pad_to_width(t("key.pick.footer"), inner_w), styles["footer"])

        stdscr.refresh()
        ch = read_key(stdscr)
        if ch is None or ch == curses.KEY_RESIZE:
            continue
        if is_esc(ch) or ch in ("q", "Q"):
            return None
        if ch in (curses.KEY_UP, "k"):
            if keys:
                selected_idx = max(0, selected_idx - 1)
            continue
        if ch in (curses.KEY_DOWN, "j"):
            if keys:
                selected_idx = min(len(keys) - 1, selected_idx + 1)
            continue
        if is_enter(ch):
            if keys:
                return keys[selected_idx].display_path
            return None


def open_host_form_modal(
    stdscr,
    styles: dict[str, int],
    cfg: SSHConfigManager,
    host: Optional[HostEntry] = None,
    key_mgr: Optional[SSHKeyManager] = None,
) -> Optional[tuple[str, str, str, str, str, str]]:
    if key_mgr is None:
        key_mgr = SSHKeyManager(default_keys_dir())
    is_edit = host is not None
    title = t("form.edit_title", alias=host.alias) if host else t("form.add_title")
    labels = [
        t("form.alias"),
        t("form.hostname"),
        t("form.user"),
        t("form.port"),
        t("form.identity"),
        t("form.desc"),
    ]
    values = (
        [
            host.alias,
            host.hostname,
            host.user,
            host.port or "22",
            host.identity_file,
            host.desc,
        ]
        if host
        else ["", "", "", "22", "", ""]
    )
    cursors = [len(v) for v in values]
    active_field = 0
    error_msg = ""

    try:
        curses.curs_set(1)
    except curses.error:
        pass

    while True:
        max_y, max_x = stdscr.getmaxyx()
        modal_h = min(max_y, 14)
        modal_w = min(max_x, max(54, min(74, max_x - 4)))
        top = max(0, (max_y - modal_h) // 2)
        left = max(0, (max_x - modal_w) // 2)

        draw_box(stdscr, top, left, modal_h, modal_w, styles["modal_border"])
        title_x = left + max(2, (modal_w - display_width(title)) // 2)
        safe_addstr(stdscr, top, title_x, title, styles["header"])

        label_cols = 20
        input_x = left + 2 + label_cols + 1
        input_w = max(8, modal_w - (input_x - left) - 3)
        cursor_pos = (top + 2, input_x)

        for idx, label in enumerate(labels):
            row = top + 2 + idx
            if row >= top + modal_h - 3:
                break
            is_active = idx == active_field
            lbl_attr = styles["accent"] if is_active else 0
            safe_addstr(stdscr, row, left + 2, pad_to_width(label, label_cols), lbl_attr)
            vis_text, cur_col = visible_slice_for_input(values[idx], cursors[idx], input_w)
            field_attr = curses.A_UNDERLINE | (curses.A_BOLD if is_active else 0)
            safe_addstr(stdscr, row, input_x, pad_to_width(vis_text, input_w), field_attr)
            if is_active:
                cursor_pos = (row, min(input_x + cur_col, max_x - 1))

        err_row = top + modal_h - 3
        if err_row > top + 1:
            safe_addstr(stdscr, err_row, left + 2, " " * max(0, modal_w - 4), 0)
            if error_msg:
                safe_addstr(stdscr, err_row, left + 2, error_msg, styles["error"])

        help_row = top + modal_h - 2
        if help_row > top + 1:
            help_text = t("form.help_key") if active_field == 4 else t("form.help")
            safe_addstr(stdscr, help_row, left + 2, pad_to_width(help_text, modal_w - 4), styles["muted"])

        try:
            stdscr.move(cursor_pos[0], cursor_pos[1])
        except curses.error:
            pass
        stdscr.refresh()

        ch = read_key(stdscr)
        if ch is None or ch == curses.KEY_RESIZE:
            continue
        if is_esc(ch):
            try:
                curses.curs_set(0)
            except curses.error:
                pass
            return None

        if ch in ("\t", curses.KEY_DOWN):
            active_field = (active_field + 1) % len(labels)
            continue
        if ch in (curses.KEY_BTAB, curses.KEY_UP):
            active_field = (active_field - 1) % len(labels)
            continue
        if ch == curses.KEY_LEFT:
            if cursors[active_field] > 0:
                cursors[active_field] -= 1
            continue
        if ch == curses.KEY_RIGHT:
            if cursors[active_field] < len(values[active_field]):
                cursors[active_field] += 1
            continue
        if ch in (curses.KEY_HOME, "\x01"):
            cursors[active_field] = 0
            continue
        if ch in (curses.KEY_END, "\x05"):
            cursors[active_field] = len(values[active_field])
            continue
        if ch == "\x15":
            values[active_field] = ""
            cursors[active_field] = 0
            error_msg = ""
            continue
        if ch == "\x0b":
            values[active_field] = values[active_field][: cursors[active_field]]
            error_msg = ""
            continue
        if is_backspace(ch):
            pos = cursors[active_field]
            if pos > 0:
                val = values[active_field]
                values[active_field] = val[: pos - 1] + val[pos:]
                cursors[active_field] = pos - 1
                error_msg = ""
            continue
        if ch == curses.KEY_DC:
            pos = cursors[active_field]
            val = values[active_field]
            if pos < len(val):
                values[active_field] = val[:pos] + val[pos + 1 :]
                error_msg = ""
            continue

        if active_field == 4 and ch in ("\x0f", curses.KEY_F2):
            picked = open_key_picker_modal(stdscr, styles, cfg, key_mgr, values[4])
            try:
                curses.curs_set(1)
            except curses.error:
                pass
            if picked is not None:
                values[4] = picked
                cursors[4] = len(picked)
                error_msg = ""
            continue

        if is_enter(ch) or ch == "\x13":
            if is_enter(ch) and not is_edit and active_field == 0 and values[0].strip() and not values[1].strip():
                active_field = 1
                error_msg = ""
                continue
            resolved_identity = resolve_identity_input(values[4], key_mgr)
            cleaned, err = cfg.validate(
                values[0],
                values[1],
                values[2],
                values[3],
                resolved_identity,
                values[5],
                exclude_section=host.section_index if host else None,
            )
            if err is not None:
                active_field, error_msg = err
                cursors[active_field] = len(values[active_field])
                continue
            try:
                curses.curs_set(0)
            except curses.error:
                pass
            return cleaned

        if isinstance(ch, str) and ch.isprintable():
            pos = cursors[active_field]
            val = values[active_field]
            values[active_field] = val[:pos] + ch + val[pos:]
            cursors[active_field] = pos + len(ch)
            error_msg = ""


def open_delete_modal(stdscr, styles: dict[str, int], host: HostEntry) -> bool:
    focus_delete = False
    try:
        curses.curs_set(0)
    except curses.error:
        pass

    while True:
        max_y, max_x = stdscr.getmaxyx()
        modal_h = min(max_y, 9)
        modal_w = min(max_x, max(48, min(66, max_x - 4)))
        top = max(0, (max_y - modal_h) // 2)
        left = max(0, (max_x - modal_w) // 2)

        draw_box(stdscr, top, left, modal_h, modal_w, styles["error"])
        title = t("del.title")
        safe_addstr(
            stdscr,
            top,
            left + max(2, (modal_w - display_width(title)) // 2),
            title,
            styles["danger"],
        )

        msg1 = t("del.msg1", alias=host.alias, target=host.target_display())
        msg2 = t("del.msg2")
        safe_addstr(stdscr, top + 2, left + 3, pad_to_width(msg1, modal_w - 6), curses.A_BOLD)
        safe_addstr(stdscr, top + 3, left + 3, pad_to_width(msg2, modal_w - 6), styles["muted"])

        cancel_btn = t("del.cancel")
        delete_btn = t("del.confirm")
        btn_row = top + modal_h - 3
        total_btn_w = display_width(cancel_btn) + 4 + display_width(delete_btn)
        btn_x = left + max(2, (modal_w - total_btn_w) // 2)
        cancel_attr = styles["selected"] if not focus_delete else 0
        delete_attr = styles["danger"] if focus_delete else styles["error"]
        safe_addstr(stdscr, btn_row, btn_x, cancel_btn, cancel_attr)
        safe_addstr(stdscr, btn_row, btn_x + display_width(cancel_btn) + 4, delete_btn, delete_attr)

        stdscr.refresh()
        ch = read_key(stdscr)
        if ch is None or ch == curses.KEY_RESIZE:
            continue
        if is_esc(ch) or ch in ("n", "N"):
            return False
        if ch in ("y", "Y"):
            return True
        if ch in (curses.KEY_LEFT, curses.KEY_RIGHT, "\t", curses.KEY_BTAB, "h", "l"):
            focus_delete = not focus_delete
            continue
        if is_enter(ch):
            return focus_delete


KEY_NAME_RE = re.compile(r"^[A-Za-z0-9][A-Za-z0-9._-]*$")
SSH_IGNORED_FILES = {
    "config",
    "known_hosts",
    "known_hosts.old",
    "authorized_keys",
    "authorized_keys2",
    "environment",
    "rc",
}
MAX_PRIVATE_KEY_BYTES = 1024 * 1024


def default_keys_dir() -> str:
    env_dir = os.environ.get("SSHLIST_KEYS_DIR")
    if env_dir:
        return os.path.expanduser(env_dir)
    return os.path.expanduser("~/.ssh/keys")


def shorten_home(path: str) -> str:
    home = os.path.expanduser("~")
    if path == home:
        return "~"
    prefix = home + os.sep
    if path.startswith(prefix):
        return "~/" + path[len(prefix) :]
    return path


def read_clipboard() -> Optional[str]:
    candidates = (
        [["pbpaste"]]
        if sys.platform == "darwin"
        else [
            ["wl-paste", "--no-newline"],
            ["xclip", "-o", "-selection", "clipboard"],
            ["xsel", "-ob"],
        ]
    )
    for cmd in candidates:
        if not shutil.which(cmd[0]):
            continue
        try:
            proc = subprocess.run(
                cmd,
                capture_output=True,
                text=True,
                timeout=3,
                check=False,
            )
        except (OSError, subprocess.TimeoutExpired):
            continue
        if proc.returncode == 0:
            return proc.stdout
    return None


def write_clipboard(text: str) -> bool:
    candidates = (
        [["pbcopy"]]
        if sys.platform == "darwin"
        else [
            ["wl-copy"],
            ["xclip", "-selection", "clipboard"],
            ["xsel", "-ib"],
        ]
    )
    for cmd in candidates:
        if not shutil.which(cmd[0]):
            continue
        try:
            proc = subprocess.run(
                cmd,
                input=text,
                capture_output=True,
                text=True,
                timeout=3,
                check=False,
            )
        except (OSError, subprocess.TimeoutExpired):
            continue
        if proc.returncode == 0:
            return True
    return False


def looks_like_private_key(text: str) -> bool:
    return "-----BEGIN " in text and "PRIVATE KEY-----" in text and "-----END " in text


def normalize_private_key(text: str) -> str:
    normalized = text.replace("\r\n", "\n").replace("\r", "\n").strip("\n")
    if not normalized:
        return ""
    return normalized + "\n"


def inspect_key_fingerprint(path: str) -> tuple[str, str]:
    try:
        proc = subprocess.run(
            ["ssh-keygen", "-lf", path],
            stdin=subprocess.DEVNULL,
            capture_output=True,
            text=True,
            timeout=5,
            check=False,
        )
    except (OSError, subprocess.TimeoutExpired):
        return "", ""
    if proc.returncode != 0:
        return "", ""
    line = proc.stdout.strip().splitlines()[0] if proc.stdout.strip() else ""
    if not line:
        return "", ""
    parts = line.split()
    fingerprint = parts[1] if len(parts) >= 2 else ""
    key_type = ""
    tm = re.search(r"\(([^()]+)\)\s*$", line)
    if tm:
        key_type = tm.group(1)
    return key_type, fingerprint


@dataclass
class KeyEntry:
    name: str
    path: str
    display_path: str
    pub_path: str = ""
    mode: str = ""
    mode_ok: bool = True
    key_type: str = ""
    fingerprint: str = ""
    used_by: list[str] = field(default_factory=list)
    managed: bool = True


class SSHKeyManager:
    def __init__(self, keys_dir: str) -> None:
        self.keys_dir = os.path.expanduser(keys_dir)
        self.ssh_dir = os.path.expanduser("~/.ssh")

    def validate_name(self, name: str) -> str:
        name = name.strip()
        if not name:
            raise ValueError(t("key.err.name_empty"))
        if not KEY_NAME_RE.match(name) or name.endswith(".pub") or ".." in name:
            raise ValueError(t("key.err.name_invalid"))
        return name

    def _ensure_keys_dir(self) -> None:
        ssh_parent = os.path.dirname(os.path.abspath(self.keys_dir))
        if os.path.basename(ssh_parent) == ".ssh" and not os.path.exists(ssh_parent):
            os.makedirs(ssh_parent, mode=0o700, exist_ok=True)
        os.makedirs(self.keys_dir, mode=0o700, exist_ok=True)
        try:
            os.chmod(self.keys_dir, 0o700)
        except OSError:
            pass

    def _build_entry(self, path: str, used_map: dict[str, list[str]]) -> KeyEntry:
        abs_path = os.path.abspath(os.path.expanduser(path))
        real = os.path.realpath(abs_path)
        pub_candidate = abs_path + ".pub"
        pub_path = pub_candidate if os.path.isfile(pub_candidate) else ""
        mode = ""
        mode_ok = True
        try:
            st_mode = os.stat(abs_path).st_mode & 0o777
            mode = f"{st_mode:04o}"
            mode_ok = (st_mode & 0o077) == 0
        except OSError:
            pass
        key_type, fingerprint = inspect_key_fingerprint(pub_path or abs_path)
        managed_root = os.path.realpath(self.keys_dir) if os.path.exists(self.keys_dir) else os.path.abspath(self.keys_dir)
        managed = os.path.dirname(real) == managed_root
        return KeyEntry(
            name=os.path.basename(abs_path),
            path=abs_path,
            display_path=shorten_home(abs_path),
            pub_path=pub_path,
            mode=mode,
            mode_ok=mode_ok,
            key_type=key_type,
            fingerprint=fingerprint,
            used_by=list(used_map.get(real, [])),
            managed=managed,
        )

    def _build_used_map(self, hosts: list[HostEntry]) -> dict[str, list[str]]:
        used_map: dict[str, list[str]] = {}
        for h in hosts:
            if not h.identity_file:
                continue
            real = os.path.realpath(os.path.expanduser(h.identity_file))
            used_map.setdefault(real, [])
            if h.alias not in used_map[real]:
                used_map[real].append(h.alias)
        return used_map

    def list_keys(self, hosts: list[HostEntry]) -> list[KeyEntry]:
        used_map = self._build_used_map(hosts)
        seen: set[str] = set()
        entries: list[KeyEntry] = []

        def add_candidate(path: str) -> None:
            if not os.path.isfile(path):
                return
            real = os.path.realpath(path)
            if real in seen:
                return
            seen.add(real)
            entries.append(self._build_entry(path, used_map))

        if os.path.isdir(self.keys_dir):
            try:
                for fname in sorted(os.listdir(self.keys_dir)):
                    if fname.startswith(".") or fname.endswith((".pub", ".bak", ".tmp")):
                        continue
                    add_candidate(os.path.join(self.keys_dir, fname))
            except OSError:
                pass

        if os.path.isdir(self.ssh_dir):
            try:
                for fname in sorted(os.listdir(self.ssh_dir)):
                    if fname.startswith(".") or fname in SSH_IGNORED_FILES or fname.endswith((".pub", ".bak", ".tmp")):
                        continue
                    full = os.path.join(self.ssh_dir, fname)
                    if not os.path.isfile(full):
                        continue
                    if (
                        os.path.isfile(full + ".pub")
                        or fname.startswith("id_")
                        or fname.endswith((".pem", ".key"))
                    ):
                        add_candidate(full)
            except OSError:
                pass

        for h in hosts:
            if h.identity_file:
                expanded = os.path.expanduser(h.identity_file)
                if os.path.isfile(expanded):
                    add_candidate(expanded)

        entries.sort(key=lambda k: (0 if k.managed else 1, k.name.lower(), k.display_path))
        return entries

    def find_key(self, name_or_path: str, hosts: list[HostEntry]) -> Optional[KeyEntry]:
        query = name_or_path.strip()
        if not query:
            return None
        expanded = os.path.realpath(os.path.expanduser(query))
        keys = self.list_keys(hosts)
        for item in keys:
            if item.name == query and item.managed:
                return item
        for item in keys:
            if item.name == query or os.path.realpath(item.path) == expanded:
                return item
        return None

    def generate_key(
        self,
        name: str,
        hosts: list[HostEntry],
        comment: str = "",
        force: bool = False,
    ) -> tuple[KeyEntry, str]:
        name = self.validate_name(name)
        if not shutil.which("ssh-keygen"):
            raise RuntimeError(t("key.err.no_keygen"))
        self._ensure_keys_dir()
        target = os.path.join(self.keys_dir, name)
        pub_target = target + ".pub"
        if os.path.exists(target) and not force:
            raise ValueError(t("key.err.exists", path=shorten_home(target)))
        if force:
            for p in (target, pub_target):
                if os.path.exists(p):
                    os.unlink(p)
        cmd = [
            "ssh-keygen",
            "-t",
            "ed25519",
            "-N",
            "",
            "-C",
            comment.strip() or name,
            "-f",
            target,
        ]
        proc = subprocess.run(
            cmd,
            stdin=subprocess.DEVNULL,
            capture_output=True,
            text=True,
            timeout=15,
            check=False,
        )
        if proc.returncode != 0:
            detail = (proc.stderr or proc.stdout).strip() or f"exit {proc.returncode}"
            raise RuntimeError(t("key.err.gen_failed", detail=detail))
        os.chmod(target, 0o600)
        pub_text = ""
        if os.path.isfile(pub_target):
            os.chmod(pub_target, 0o644)
            with open(pub_target, "r", encoding="utf-8", errors="replace") as fh:
                pub_text = fh.read().strip()
        entry = self._build_entry(target, self._build_used_map(hosts))
        return entry, pub_text

    def import_key_text(
        self,
        name: str,
        raw_text: str,
        hosts: list[HostEntry],
        force: bool = False,
    ) -> tuple[KeyEntry, str, bool]:
        name = self.validate_name(name)
        if not shutil.which("ssh-keygen"):
            raise RuntimeError(t("key.err.no_keygen"))
        normalized = normalize_private_key(raw_text)
        if not normalized or not looks_like_private_key(normalized):
            raise ValueError(t("key.err.invalid_format"))
        self._ensure_keys_dir()
        target = os.path.join(self.keys_dir, name)
        pub_target = target + ".pub"
        if os.path.exists(target) and not force:
            raise ValueError(t("key.err.exists", path=shorten_home(target)))

        tmp_path = None
        pub_tmp = None
        try:
            fd, tmp_path = tempfile.mkstemp(prefix=".key.", suffix=".tmp", dir=self.keys_dir)
            try:
                os.chmod(tmp_path, 0o600)
                with os.fdopen(fd, "w", encoding="utf-8") as fh:
                    fh.write(normalized)
            except Exception:
                try:
                    os.close(fd)
                except OSError:
                    pass
                raise

            proc = subprocess.run(
                ["ssh-keygen", "-y", "-P", "", "-f", tmp_path],
                stdin=subprocess.DEVNULL,
                capture_output=True,
                text=True,
                timeout=5,
                check=False,
            )
            passphrase_protected = False
            pub_text = ""
            if proc.returncode == 0 and proc.stdout.strip().startswith(("ssh-", "ecdsa-", "sk-")):
                pub_text = proc.stdout.strip()
            elif "passphrase" in (proc.stderr or "").lower():
                passphrase_protected = True
            else:
                detail = (proc.stderr or proc.stdout).strip() or f"exit {proc.returncode}"
                raise ValueError(t("key.err.validate_failed", detail=detail))

            os.chmod(tmp_path, 0o600)
            os.replace(tmp_path, target)
            tmp_path = None

            if pub_text:
                pfd, pub_tmp = tempfile.mkstemp(prefix=".pub.", suffix=".tmp", dir=self.keys_dir)
                with os.fdopen(pfd, "w", encoding="utf-8") as fh:
                    fh.write(pub_text + "\n")
                os.chmod(pub_tmp, 0o644)
                os.replace(pub_tmp, pub_target)
                pub_tmp = None
            elif os.path.exists(pub_target):
                try:
                    os.unlink(pub_target)
                except OSError:
                    pass
        finally:
            for p in (tmp_path, pub_tmp):
                if p and os.path.exists(p):
                    try:
                        os.unlink(p)
                    except OSError:
                        pass

        entry = self._build_entry(target, self._build_used_map(hosts))
        return entry, pub_text, passphrase_protected

    def import_key_file(
        self,
        name: str,
        src_path: str,
        hosts: list[HostEntry],
        force: bool = False,
    ) -> tuple[KeyEntry, str, bool]:
        expanded = os.path.expanduser(src_path.strip())
        if not os.path.isfile(expanded):
            raise ValueError(t("key.err.file_missing", path=src_path))
        if os.path.getsize(expanded) > MAX_PRIVATE_KEY_BYTES:
            raise ValueError(t("key.err.file_too_large", path=src_path))
        with open(expanded, "r", encoding="utf-8", errors="strict") as fh:
            raw_text = fh.read()
        return self.import_key_text(name, raw_text, hosts, force=force)

    def get_public_key(self, entry: KeyEntry) -> str:
        if entry.pub_path and os.path.isfile(entry.pub_path):
            with open(entry.pub_path, "r", encoding="utf-8", errors="replace") as fh:
                content = fh.read().strip()
            if content:
                return content
        if not shutil.which("ssh-keygen"):
            raise RuntimeError(t("key.err.no_keygen"))
        proc = subprocess.run(
            ["ssh-keygen", "-y", "-P", "", "-f", entry.path],
            stdin=subprocess.DEVNULL,
            capture_output=True,
            text=True,
            timeout=5,
            check=False,
        )
        if proc.returncode == 0 and proc.stdout.strip():
            return proc.stdout.strip()
        if "passphrase" in (proc.stderr or "").lower():
            raise ValueError(t("key.err.passphrase_pub"))
        detail = (proc.stderr or proc.stdout).strip() or f"exit {proc.returncode}"
        raise ValueError(t("key.err.validate_failed", detail=detail))

    def delete_key(self, entry: KeyEntry, hosts: list[HostEntry], force: bool = False) -> list[str]:
        used_map = self._build_used_map(hosts)
        used = used_map.get(os.path.realpath(entry.path), [])
        if used and not force:
            raise ValueError(t("key.err.in_use", hosts=", ".join(used)))
        removed = []
        for p in (entry.path, entry.path + ".pub"):
            if os.path.exists(p):
                os.unlink(p)
                removed.append(p)
        return removed


def open_two_field_modal(
    stdscr,
    styles: dict[str, int],
    title: str,
    labels: list[str],
    help_text: str,
    defaults: list[str],
    validator,
) -> Optional[list[str]]:
    values = list(defaults)
    cursors = [len(v) for v in values]
    active_field = 0
    error_msg = ""

    try:
        curses.curs_set(1)
    except curses.error:
        pass

    while True:
        max_y, max_x = stdscr.getmaxyx()
        modal_h = min(max_y, 10)
        modal_w = min(max_x, max(54, min(74, max_x - 4)))
        top = max(0, (max_y - modal_h) // 2)
        left = max(0, (max_x - modal_w) // 2)

        draw_box(stdscr, top, left, modal_h, modal_w, styles["modal_border"])
        title_x = left + max(2, (modal_w - display_width(title)) // 2)
        safe_addstr(stdscr, top, title_x, title, styles["header"])

        label_cols = 24
        input_x = left + 2 + label_cols + 1
        input_w = max(8, modal_w - (input_x - left) - 3)
        cursor_pos = (top + 2, input_x)

        for idx, label in enumerate(labels):
            row = top + 2 + idx
            if row >= top + modal_h - 3:
                break
            is_active = idx == active_field
            lbl_attr = styles["accent"] if is_active else 0
            safe_addstr(stdscr, row, left + 2, pad_to_width(label, label_cols), lbl_attr)
            vis_text, cur_col = visible_slice_for_input(values[idx], cursors[idx], input_w)
            field_attr = curses.A_UNDERLINE | (curses.A_BOLD if is_active else 0)
            safe_addstr(stdscr, row, input_x, pad_to_width(vis_text, input_w), field_attr)
            if is_active:
                cursor_pos = (row, min(input_x + cur_col, max_x - 1))

        err_row = top + modal_h - 3
        if err_row > top + 1:
            safe_addstr(stdscr, err_row, left + 2, " " * max(0, modal_w - 4), 0)
            if error_msg:
                safe_addstr(stdscr, err_row, left + 2, error_msg, styles["error"])

        help_row = top + modal_h - 2
        if help_row > top + 1:
            safe_addstr(stdscr, help_row, left + 2, pad_to_width(help_text, modal_w - 4), styles["muted"])

        try:
            stdscr.move(cursor_pos[0], cursor_pos[1])
        except curses.error:
            pass
        stdscr.refresh()

        ch = read_key(stdscr)
        if ch is None or ch == curses.KEY_RESIZE:
            continue
        if is_esc(ch):
            try:
                curses.curs_set(0)
            except curses.error:
                pass
            return None
        if ch in ("\t", curses.KEY_DOWN):
            active_field = (active_field + 1) % len(labels)
            continue
        if ch in (curses.KEY_BTAB, curses.KEY_UP):
            active_field = (active_field - 1) % len(labels)
            continue
        if ch == curses.KEY_LEFT:
            if cursors[active_field] > 0:
                cursors[active_field] -= 1
            continue
        if ch == curses.KEY_RIGHT:
            if cursors[active_field] < len(values[active_field]):
                cursors[active_field] += 1
            continue
        if ch in (curses.KEY_HOME, "\x01"):
            cursors[active_field] = 0
            continue
        if ch in (curses.KEY_END, "\x05"):
            cursors[active_field] = len(values[active_field])
            continue
        if ch == "\x15":
            values[active_field] = ""
            cursors[active_field] = 0
            error_msg = ""
            continue
        if is_backspace(ch):
            pos = cursors[active_field]
            if pos > 0:
                val = values[active_field]
                values[active_field] = val[: pos - 1] + val[pos:]
                cursors[active_field] = pos - 1
                error_msg = ""
            continue
        if ch == curses.KEY_DC:
            pos = cursors[active_field]
            val = values[active_field]
            if pos < len(val):
                values[active_field] = val[:pos] + val[pos + 1 :]
                error_msg = ""
            continue
        if is_enter(ch):
            err = validator(values)
            if err is not None:
                active_field, error_msg = err
                cursors[active_field] = len(values[active_field])
                continue
            try:
                curses.curs_set(0)
            except curses.error:
                pass
            return values
        if isinstance(ch, str) and ch.isprintable():
            pos = cursors[active_field]
            val = values[active_field]
            values[active_field] = val[:pos] + ch + val[pos:]
            cursors[active_field] = pos + len(ch)
            error_msg = ""


def open_key_delete_modal(stdscr, styles: dict[str, int], entry: KeyEntry) -> bool:
    focus_delete = False
    try:
        curses.curs_set(0)
    except curses.error:
        pass

    while True:
        max_y, max_x = stdscr.getmaxyx()
        modal_h = min(max_y, 9)
        modal_w = min(max_x, max(50, min(70, max_x - 4)))
        top = max(0, (max_y - modal_h) // 2)
        left = max(0, (max_x - modal_w) // 2)

        draw_box(stdscr, top, left, modal_h, modal_w, styles["error"])
        title = t("key.del.title")
        safe_addstr(
            stdscr,
            top,
            left + max(2, (modal_w - display_width(title)) // 2),
            title,
            styles["danger"],
        )

        msg1 = t("key.del.msg1", name=entry.name, path=entry.display_path)
        if entry.used_by:
            msg2 = t("key.del.msg_used", hosts=", ".join(entry.used_by))
            msg2_attr = styles["error"]
        else:
            msg2 = t("key.del.msg_unused")
            msg2_attr = styles["muted"]
        safe_addstr(stdscr, top + 2, left + 3, pad_to_width(msg1, modal_w - 6), curses.A_BOLD)
        safe_addstr(stdscr, top + 3, left + 3, pad_to_width(msg2, modal_w - 6), msg2_attr)

        cancel_btn = t("del.cancel")
        delete_btn = t("del.confirm")
        btn_row = top + modal_h - 3
        total_btn_w = display_width(cancel_btn) + 4 + display_width(delete_btn)
        btn_x = left + max(2, (modal_w - total_btn_w) // 2)
        cancel_attr = styles["selected"] if not focus_delete else 0
        delete_attr = styles["danger"] if focus_delete else styles["error"]
        safe_addstr(stdscr, btn_row, btn_x, cancel_btn, cancel_attr)
        safe_addstr(stdscr, btn_row, btn_x + display_width(cancel_btn) + 4, delete_btn, delete_attr)

        stdscr.refresh()
        ch = read_key(stdscr)
        if ch is None or ch == curses.KEY_RESIZE:
            continue
        if is_esc(ch) or ch in ("n", "N"):
            return False
        if ch in ("y", "Y"):
            return True
        if ch in (curses.KEY_LEFT, curses.KEY_RIGHT, "\t", curses.KEY_BTAB, "h", "l"):
            focus_delete = not focus_delete
            continue
        if is_enter(ch):
            return focus_delete


def open_keys_modal(
    stdscr,
    styles: dict[str, int],
    cfg: SSHConfigManager,
    key_mgr: SSHKeyManager,
) -> None:
    selected_idx = 0
    scroll_offset = 0
    status_msg = ""
    status_is_error = False

    def select_path(target_path: str, keys: list[KeyEntry]) -> None:
        nonlocal selected_idx
        real = os.path.realpath(target_path)
        for idx, item in enumerate(keys):
            if os.path.realpath(item.path) == real:
                selected_idx = idx
                return

    while True:
        keys = key_mgr.list_keys(cfg.hosts)
        if keys:
            selected_idx = max(0, min(selected_idx, len(keys) - 1))
        else:
            selected_idx = 0

        max_y, max_x = stdscr.getmaxyx()
        modal_h = max(12, min(max_y - 2, max(16, max_y - 4)))
        modal_w = max(56, min(max_x - 2, max(76, max_x - 6)))
        top = max(0, (max_y - modal_h) // 2)
        left = max(0, (max_x - modal_w) // 2)

        draw_box(stdscr, top, left, modal_h, modal_w, styles["modal_border"])
        title = t("key.modal.title", dir=shorten_home(key_mgr.keys_dir))
        title_x = left + max(2, (modal_w - display_width(title)) // 2)
        safe_addstr(stdscr, top, title_x, title, styles["header"])

        inner_w = max(20, modal_w - 4)
        usable_w = max(16, inner_w - 8)
        name_w = max(12, min(22, int(usable_w * 0.28)))
        mode_w = 6
        type_w = 10
        used_w = max(8, usable_w - name_w - mode_w - type_w)

        col_line = (
            "  "
            + pad_to_width(t("key.col.name"), name_w)
            + "  "
            + pad_to_width(t("key.col.mode"), mode_w)
            + "  "
            + pad_to_width(t("key.col.type"), type_w)
            + "  "
            + pad_to_width(t("key.col.used"), used_w)
        )
        safe_addstr(stdscr, top + 1, left + 2, pad_to_width(col_line, inner_w), styles["col_header"])

        list_top = top + 2
        list_height = max(1, modal_h - 6)
        if selected_idx < scroll_offset:
            scroll_offset = selected_idx
        elif selected_idx >= scroll_offset + list_height:
            scroll_offset = selected_idx - list_height + 1
        scroll_offset = max(0, min(scroll_offset, max(0, len(keys) - list_height)))

        if not keys:
            empty_msg = t("key.modal.empty")
            mid_y = list_top + list_height // 2
            mid_x = left + max(2, (modal_w - display_width(empty_msg)) // 2)
            safe_addstr(stdscr, mid_y, mid_x, pad_to_width(empty_msg, inner_w), styles["muted"])
        else:
            for row_offset in range(list_height):
                idx = scroll_offset + row_offset
                if idx >= len(keys):
                    break
                item = keys[idx]
                is_sel = idx == selected_idx
                marker = "> " if is_sel else "  "
                mode_disp = item.mode if item.mode_ok else f"{item.mode}!"
                used_disp = ", ".join(item.used_by) if item.used_by else "-"
                row_text = (
                    marker
                    + pad_to_width(item.name, name_w)
                    + "  "
                    + pad_to_width(mode_disp, mode_w)
                    + "  "
                    + pad_to_width(item.key_type or "-", type_w)
                    + "  "
                    + pad_to_width(used_disp, used_w)
                )
                row_attr = styles["selected"] if is_sel else 0
                safe_addstr(stdscr, list_top + row_offset, left + 2, pad_to_width(row_text, inner_w), row_attr)

        detail_row = top + modal_h - 4
        if detail_row > list_top:
            safe_addstr(stdscr, detail_row, left + 2, " " * inner_w, 0)
            if keys:
                cur = keys[selected_idx]
                parts = [cur.display_path]
                if cur.fingerprint:
                    parts.append(cur.fingerprint)
                safe_addstr(stdscr, detail_row, left + 2, pad_to_width("  |  ".join(parts), inner_w), styles["muted"])

        status_row = top + modal_h - 3
        if status_row > list_top:
            safe_addstr(stdscr, status_row, left + 2, " " * inner_w, 0)
            if status_msg:
                s_attr = styles["error"] if status_is_error else styles["ok"]
                safe_addstr(stdscr, status_row, left + 2, pad_to_width(status_msg, inner_w), s_attr)

        footer_row = top + modal_h - 2
        if footer_row > list_top:
            safe_addstr(stdscr, footer_row, left + 2, pad_to_width(t("key.modal.footer"), inner_w), styles["footer"])

        try:
            curses.curs_set(0)
        except curses.error:
            pass
        stdscr.refresh()

        ch = read_key(stdscr)
        if ch is None or ch == curses.KEY_RESIZE:
            continue
        if is_esc(ch) or ch in ("q", "Q"):
            return

        status_msg = ""
        status_is_error = False

        if ch in (curses.KEY_UP, "k"):
            if keys:
                selected_idx = max(0, selected_idx - 1)
            continue
        if ch in (curses.KEY_DOWN, "j"):
            if keys:
                selected_idx = min(len(keys) - 1, selected_idx + 1)
            continue
        if ch in ("g", "G"):
            def validate_gen(vals: list[str]):
                try:
                    key_mgr.validate_name(vals[0])
                except ValueError as exc:
                    return (0, str(exc))
                target = os.path.join(key_mgr.keys_dir, vals[0].strip())
                if os.path.exists(target):
                    return (0, t("key.err.exists", path=shorten_home(target)))
                return None

            res = open_two_field_modal(
                stdscr,
                styles,
                t("key.gen.title"),
                [t("key.gen.name"), t("key.gen.comment")],
                t("key.gen.help"),
                ["", ""],
                validate_gen,
            )
            if res is not None:
                try:
                    entry, pub_text = key_mgr.generate_key(res[0], cfg.hosts, comment=res[1])
                    keys = key_mgr.list_keys(cfg.hosts)
                    select_path(entry.path, keys)
                    if pub_text and write_clipboard(pub_text):
                        status_msg = t("key.status.generated_copied", name=entry.name)
                    else:
                        status_msg = t("key.status.generated", name=entry.name, path=entry.display_path)
                except (OSError, ValueError, RuntimeError) as exc:
                    status_msg = t("key.status.failed", err=exc)
                    status_is_error = True
            continue
        if ch in ("i", "I"):
            def validate_imp(vals: list[str]):
                try:
                    key_mgr.validate_name(vals[0])
                except ValueError as exc:
                    return (0, str(exc))
                target = os.path.join(key_mgr.keys_dir, vals[0].strip())
                if os.path.exists(target):
                    return (0, t("key.err.exists", path=shorten_home(target)))
                src = vals[1].strip()
                if src and not os.path.isfile(os.path.expanduser(src)):
                    return (1, t("key.err.file_missing", path=src))
                return None

            res = open_two_field_modal(
                stdscr,
                styles,
                t("key.imp.title"),
                [t("key.imp.name"), t("key.imp.source")],
                t("key.imp.help"),
                ["", ""],
                validate_imp,
            )
            if res is not None:
                try:
                    name, src = res[0].strip(), res[1].strip()
                    if src:
                        entry, _, pp = key_mgr.import_key_file(name, src, cfg.hosts)
                    else:
                        clip = read_clipboard()
                        if clip is None:
                            raise ValueError(t("key.err.no_clipboard"))
                        if not looks_like_private_key(clip):
                            raise ValueError(t("key.err.clipboard_empty"))
                        entry, _, pp = key_mgr.import_key_text(name, clip, cfg.hosts)
                    keys = key_mgr.list_keys(cfg.hosts)
                    select_path(entry.path, keys)
                    if pp:
                        status_msg = t("key.status.imported_passphrase", name=entry.name, path=entry.display_path)
                    else:
                        status_msg = t("key.status.imported", name=entry.name, path=entry.display_path)
                except (OSError, ValueError, RuntimeError, UnicodeDecodeError) as exc:
                    status_msg = t("key.status.failed", err=exc)
                    status_is_error = True
            continue
        if ch in ("c", "C"):
            if not keys:
                continue
            cur = keys[selected_idx]
            try:
                pub_text = key_mgr.get_public_key(cur)
                if not write_clipboard(pub_text):
                    raise ValueError(t("key.err.no_clipboard"))
                status_msg = t("key.status.copied", name=cur.name)
            except (OSError, ValueError, RuntimeError) as exc:
                status_msg = t("key.status.copy_failed", err=exc)
                status_is_error = True
            continue
        if ch in ("d", "D"):
            if not keys:
                continue
            cur = keys[selected_idx]
            if open_key_delete_modal(stdscr, styles, cur):
                try:
                    key_mgr.delete_key(cur, cfg.hosts, force=True)
                    status_msg = t("key.status.deleted", name=cur.name)
                except (OSError, ValueError) as exc:
                    status_msg = t("key.status.failed", err=exc)
                    status_is_error = True
            continue


def filter_hosts(hosts: list[HostEntry], query: str) -> list[HostEntry]:
    q = query.strip().lower()
    if not q:
        return hosts
    out = []
    for h in hosts:
        haystack = " ".join(
            [h.alias, h.hostname, h.user, h.port, h.identity_file, h.desc]
        ).lower()
        if q in haystack:
            out.append(h)
    return out


def run_tui(
    stdscr,
    cfg: SSHConfigManager,
    state: StateManager,
    key_mgr: Optional[SSHKeyManager] = None,
) -> Optional[str]:
    if key_mgr is None:
        key_mgr = SSHKeyManager(default_keys_dir())
    if hasattr(curses, "set_escdelay"):
        try:
            curses.set_escdelay(25)
        except curses.error:
            pass
    curses.noecho()
    curses.cbreak()
    stdscr.keypad(True)
    try:
        curses.curs_set(0)
    except curses.error:
        pass

    styles = init_colors()
    search_query = ""
    search_mode = False
    selected_idx = 0
    scroll_offset = 0
    status_msg = ""
    status_is_error = False

    def get_visible() -> list[HostEntry]:
        sorted_all = state.sort_hosts(cfg.hosts)
        return filter_hosts(sorted_all, search_query)

    def select_alias(target_alias: str) -> None:
        nonlocal selected_idx
        vis = get_visible()
        for idx, item in enumerate(vis):
            if item.alias == target_alias:
                selected_idx = idx
                return

    while True:
        visible = get_visible()
        if visible:
            selected_idx = max(0, min(selected_idx, len(visible) - 1))
        else:
            selected_idx = 0

        max_y, max_x = stdscr.getmaxyx()
        stdscr.erase()

        total_count = len(cfg.hosts)
        shown_count = len(visible)
        count_text = (
            t("header.count_all", total=total_count)
            if not search_query.strip()
            else t("header.count_filtered", shown=shown_count, total=total_count)
        )
        sort_text = t("header.sort", mode=sort_label(state.sort_mode))
        left_header = f" sshlist  │  {count_text}  │  {sort_text} "
        right_header = f" {cfg.config_path} "
        rem = max_x - display_width(left_header)
        if rem > display_width(right_header):
            header_line = left_header + (" " * (rem - display_width(right_header))) + right_header
        else:
            header_line = pad_to_width(left_header, max_x)
        safe_addstr(stdscr, 0, 0, header_line, styles["header"])

        search_prefix = t("search.prefix")
        if search_mode:
            search_avail = max(4, max_x - display_width(search_prefix) - 2)
            vis_q, q_col = visible_slice_for_input(search_query, len(search_query), search_avail)
            safe_addstr(stdscr, 1, 0, search_prefix, styles["accent"])
            safe_addstr(stdscr, 1, display_width(search_prefix), vis_q, curses.A_BOLD)
        else:
            safe_addstr(stdscr, 1, 0, search_prefix, styles["muted"])
            if search_query:
                safe_addstr(
                    stdscr,
                    1,
                    display_width(search_prefix),
                    t("search.clear_hint", query=search_query),
                    styles["accent"],
                )
            else:
                safe_addstr(
                    stdscr,
                    1,
                    display_width(search_prefix),
                    t("search.placeholder"),
                    styles["muted"],
                )

        prefix_w = 2
        usable_w = max(20, max_x - prefix_w - 6)
        alias_w = max(12, min(22, int(usable_w * 0.24)))
        target_w = max(18, min(36, int(usable_w * 0.36)))
        last_w = 10
        desc_w = max(8, usable_w - alias_w - target_w - last_w)

        col_line = (
            "  "
            + pad_to_width(t("col.alias"), alias_w)
            + "  "
            + pad_to_width(t("col.target"), target_w)
            + "  "
            + pad_to_width(t("col.last_used"), last_w)
            + "  "
            + pad_to_width(t("col.desc"), desc_w)
        )
        safe_addstr(stdscr, 2, 0, pad_to_width(col_line, max_x), styles["col_header"])

        list_top = 3
        list_height = max(1, max_y - 5)
        if selected_idx < scroll_offset:
            scroll_offset = selected_idx
        elif selected_idx >= scroll_offset + list_height:
            scroll_offset = selected_idx - list_height + 1
        scroll_offset = max(0, min(scroll_offset, max(0, len(visible) - list_height)))

        now = time.time()
        if not visible:
            empty_msg = t("empty.none") if total_count == 0 else t("empty.no_match")
            mid_y = list_top + list_height // 2
            mid_x = max(0, (max_x - display_width(empty_msg)) // 2)
            safe_addstr(stdscr, mid_y, mid_x, empty_msg, styles["muted"])
        else:
            for row_offset in range(list_height):
                idx = scroll_offset + row_offset
                if idx >= len(visible):
                    break
                host = visible[idx]
                is_sel = idx == selected_idx
                marker = "> " if is_sel else "  "
                last_str = format_last_used(state.last_used.get(host.alias), now)
                row_text = (
                    marker
                    + pad_to_width(host.alias, alias_w)
                    + "  "
                    + pad_to_width(host.target_display(), target_w)
                    + "  "
                    + pad_to_width(last_str, last_w)
                    + "  "
                    + pad_to_width(host.desc or "-", desc_w)
                )
                row_attr = styles["selected"] if is_sel else 0
                safe_addstr(stdscr, list_top + row_offset, 0, pad_to_width(row_text, max_x), row_attr)

        status_row = max_y - 2
        if status_row > 2:
            if status_msg:
                s_attr = styles["error"] if status_is_error else styles["ok"]
                safe_addstr(stdscr, status_row, 1, status_msg, s_attr)
            elif visible:
                cur_host = visible[selected_idx]
                info_parts = [f"ssh {cur_host.alias}"]
                if cur_host.identity_file:
                    info_parts.append(t("info.key", val=cur_host.identity_file))
                if cur_host.desc:
                    info_parts.append(t("info.desc", val=cur_host.desc))
                safe_addstr(stdscr, status_row, 1, "  |  ".join(info_parts), styles["muted"])

        footer_row = max_y - 1
        footer_text = t("footer.search") if search_mode else t("footer.normal")
        safe_addstr(stdscr, footer_row, 0, pad_to_width(footer_text, max_x - 1), styles["footer"])

        if search_mode:
            try:
                curses.curs_set(1)
                stdscr.move(1, min(display_width(search_prefix) + q_col, max_x - 1))
            except curses.error:
                pass
        else:
            try:
                curses.curs_set(0)
            except curses.error:
                pass

        stdscr.refresh()

        ch = read_key(stdscr)
        if ch is None or ch == curses.KEY_RESIZE:
            continue

        if search_mode:
            if is_esc(ch):
                search_query = ""
                search_mode = False
                selected_idx = 0
                continue
            if ch == "\t":
                search_mode = False
                continue
            if is_enter(ch):
                if visible:
                    return visible[selected_idx].alias
                search_mode = False
                continue
            if ch == curses.KEY_UP:
                if visible:
                    selected_idx = max(0, selected_idx - 1)
                continue
            if ch == curses.KEY_DOWN:
                if visible:
                    selected_idx = min(len(visible) - 1, selected_idx + 1)
                continue
            if ch == "\x15":
                search_query = ""
                selected_idx = 0
                continue
            if is_backspace(ch):
                if search_query:
                    search_query = search_query[:-1]
                    selected_idx = 0
                continue
            if isinstance(ch, str) and ch.isprintable():
                search_query += ch
                selected_idx = 0
            continue

        status_msg = ""
        status_is_error = False

        if ch in ("q", "Q", "\x03"):
            return None
        if is_esc(ch):
            if search_query:
                search_query = ""
                selected_idx = 0
            continue
        if ch == "/":
            search_mode = True
            continue
        if ch in (curses.KEY_UP, "k"):
            if visible:
                selected_idx = max(0, selected_idx - 1)
            continue
        if ch in (curses.KEY_DOWN, "j"):
            if visible:
                selected_idx = min(len(visible) - 1, selected_idx + 1)
            continue
        if ch == curses.KEY_PPAGE:
            if visible:
                selected_idx = max(0, selected_idx - list_height)
            continue
        if ch == curses.KEY_NPAGE:
            if visible:
                selected_idx = min(len(visible) - 1, selected_idx + list_height)
            continue
        if ch in (curses.KEY_HOME, "g"):
            selected_idx = 0
            continue
        if ch in (curses.KEY_END, "G"):
            if visible:
                selected_idx = len(visible) - 1
            continue
        if ch in ("s", "S"):
            current_alias = visible[selected_idx].alias if visible else None
            mode = state.cycle_sort_mode()
            if current_alias:
                select_alias(current_alias)
            status_msg = t("status.sort", mode=sort_label(mode))
            continue
        if is_enter(ch):
            if visible:
                return visible[selected_idx].alias
            continue
        if ch in ("a", "A"):
            res = open_host_form_modal(stdscr, styles, cfg, host=None, key_mgr=key_mgr)
            if res is not None:
                try:
                    new_alias = cfg.add_host(*res)
                    search_query = ""
                    select_alias(new_alias)
                    status_msg = t("status.added", alias=new_alias)
                except (OSError, ValueError) as exc:
                    status_msg = t("status.add_failed", err=exc)
                    status_is_error = True
            continue
        if ch in ("e", "E"):
            if not visible:
                continue
            target = visible[selected_idx]
            res = open_host_form_modal(stdscr, styles, cfg, host=target, key_mgr=key_mgr)
            if res is not None:
                try:
                    old_alias = target.alias
                    new_alias = cfg.update_host(target, *res)
                    state.rename_alias(old_alias, new_alias)
                    select_alias(new_alias)
                    status_msg = t("status.updated", alias=new_alias)
                except (OSError, ValueError) as exc:
                    status_msg = t("status.update_failed", err=exc)
                    status_is_error = True
            continue
        if ch == "K":
            open_keys_modal(stdscr, styles, cfg, key_mgr)
            continue
        if ch in ("d", "D"):
            if not visible:
                continue
            target = visible[selected_idx]
            if open_delete_modal(stdscr, styles, target):
                try:
                    alias = target.alias
                    cfg.delete_host(target)
                    state.remove_alias(alias)
                    status_msg = t("status.deleted", alias=alias)
                except OSError as exc:
                    status_msg = t("status.delete_failed", err=exc)
                    status_is_error = True
            continue


def default_config_path() -> str:
    return os.environ.get("SSHLIST_CONFIG") or os.path.expanduser("~/.ssh/config")


def default_state_path() -> str:
    env_state = os.environ.get("SSHLIST_STATE")
    if env_state:
        return os.path.expanduser(env_state)
    xdg = os.environ.get("XDG_CONFIG_HOME") or os.path.expanduser("~/.config")
    return os.path.join(xdg, "sshlist", "state.json")


def cmd_key_list(args, cfg: SSHConfigManager, key_mgr: SSHKeyManager) -> int:
    keys = key_mgr.list_keys(cfg.hosts)
    if not keys:
        print(t("key.list.empty"))
        return 0
    header = (
        pad_to_width(t("key.col.name"), 20)
        + "  "
        + pad_to_width(t("key.col.mode"), 6)
        + "  "
        + pad_to_width(t("key.col.type"), 10)
        + "  "
        + pad_to_width(t("key.col.used"), 22)
        + "  "
        + "Path"
    )
    print(header)
    print("-" * 80)
    for item in keys:
        mode_disp = item.mode if item.mode_ok else f"{item.mode}!"
        used_disp = ", ".join(item.used_by) if item.used_by else "-"
        line = (
            pad_to_width(item.name, 20)
            + "  "
            + pad_to_width(mode_disp, 6)
            + "  "
            + pad_to_width(item.key_type or "-", 10)
            + "  "
            + pad_to_width(used_disp, 22)
            + "  "
            + item.display_path
        )
        print(line)
    return 0


def cmd_key_gen(args, cfg: SSHConfigManager, key_mgr: SSHKeyManager) -> int:
    try:
        entry, pub_text = key_mgr.generate_key(
            args.name,
            cfg.hosts,
            comment=args.comment,
            force=args.force,
        )
    except (OSError, ValueError, RuntimeError) as exc:
        print(str(exc), file=sys.stderr)
        return 1
    print(t("key.msg.generated", path=entry.display_path))
    if entry.pub_path:
        print(t("key.msg.pub_saved", path=shorten_home(entry.pub_path)))
    if entry.fingerprint:
        print(t("key.msg.fingerprint", fp=entry.fingerprint))
    if pub_text:
        print(pub_text)
        if not args.no_copy and write_clipboard(pub_text):
            print(t("key.msg.copied"))
    return 0


def cmd_key_import(args, cfg: SSHConfigManager, key_mgr: SSHKeyManager) -> int:
    try:
        if args.source:
            entry, pub_text, pp = key_mgr.import_key_file(
                args.name,
                args.source,
                cfg.hosts,
                force=args.force,
            )
        else:
            raw_text = None
            if not sys.stdin.isatty():
                raw_text = sys.stdin.read()
            else:
                clip = read_clipboard()
                if clip and looks_like_private_key(clip):
                    raw_text = clip
                else:
                    print(t("key.prompt.paste"), file=sys.stderr)
                    try:
                        raw_text = sys.stdin.read()
                    except KeyboardInterrupt:
                        return 130
            if not raw_text or not raw_text.strip():
                raise ValueError(t("key.err.empty_input"))
            entry, pub_text, pp = key_mgr.import_key_text(
                args.name,
                raw_text,
                cfg.hosts,
                force=args.force,
            )
    except (OSError, ValueError, RuntimeError, UnicodeDecodeError) as exc:
        print(str(exc), file=sys.stderr)
        return 1

    if pp:
        print(t("key.msg.imported_passphrase", path=entry.display_path))
    else:
        print(t("key.msg.imported", path=entry.display_path))
    if entry.pub_path:
        print(t("key.msg.pub_saved", path=shorten_home(entry.pub_path)))
    if entry.fingerprint:
        print(t("key.msg.fingerprint", fp=entry.fingerprint))
    return 0


def cmd_key_delete(args, cfg: SSHConfigManager, key_mgr: SSHKeyManager) -> int:
    entry = key_mgr.find_key(args.name, cfg.hosts)
    if entry is None:
        print(t("key.err.not_found", name=args.name), file=sys.stderr)
        return 1
    try:
        removed = key_mgr.delete_key(entry, cfg.hosts, force=args.force)
    except (OSError, ValueError) as exc:
        print(str(exc), file=sys.stderr)
        return 1
    for p in removed:
        print(t("key.msg.deleted", path=shorten_home(p)))
    return 0


def build_arg_parser() -> argparse.ArgumentParser:
    sub_common = argparse.ArgumentParser(add_help=False)
    sub_common.add_argument("--config", default=argparse.SUPPRESS)

    parser = argparse.ArgumentParser(
        prog="sshlist",
        description=t("cli.desc"),
    )
    parser.add_argument("--config", default=default_config_path(), help=t("cli.config_help"))
    parser.add_argument("-v", "--version", action="version", version=f"%(prog)s {VERSION}")

    sub = parser.add_subparsers(dest="command")
    p_key = sub.add_parser("key", parents=[sub_common], help=t("cli.key_help"))
    key_sub = p_key.add_subparsers(dest="key_action", required=True)

    pk_list = key_sub.add_parser("list", parents=[sub_common])
    pk_list.set_defaults(func=cmd_key_list)

    pk_gen = key_sub.add_parser("gen", parents=[sub_common])
    pk_gen.add_argument("name")
    pk_gen.add_argument("-C", "--comment", default="")
    pk_gen.add_argument("--force", action="store_true")
    pk_gen.add_argument("--no-copy", action="store_true")
    pk_gen.set_defaults(func=cmd_key_gen)

    pk_imp = key_sub.add_parser("import", parents=[sub_common])
    pk_imp.add_argument("name")
    pk_imp.add_argument("--from", dest="source", default=None)
    pk_imp.add_argument("--force", action="store_true")
    pk_imp.set_defaults(func=cmd_key_import)

    pk_del = key_sub.add_parser("delete", aliases=["rm"], parents=[sub_common])
    pk_del.add_argument("name")
    pk_del.add_argument("--force", action="store_true")
    pk_del.set_defaults(func=cmd_key_delete)

    return parser


def main(argv: Optional[list[str]] = None) -> int:
    parser = build_arg_parser()
    args = parser.parse_args(argv)

    state = StateManager(default_state_path())
    backup_dir = os.path.join(state.state_dir(), "backups")
    cfg = SSHConfigManager(args.config, backup_dir)
    key_mgr = SSHKeyManager(default_keys_dir())

    if getattr(args, "command", None) == "key":
        return args.func(args, cfg, key_mgr)

    try:
        locale.setlocale(locale.LC_ALL, "")
    except locale.Error:
        pass
    os.environ.setdefault("ESCDELAY", "25")

    try:
        selected_alias = curses.wrapper(run_tui, cfg, state, key_mgr)
    except KeyboardInterrupt:
        return 0

    if not selected_alias:
        return 0

    state.record_use(selected_alias)
    print(t("cli.connecting", alias=selected_alias))
    sys.stdout.flush()

    ssh_cmd = ["ssh"]
    if os.path.abspath(os.path.expanduser(args.config)) != os.path.abspath(
        os.path.expanduser("~/.ssh/config")
    ):
        ssh_cmd.extend(["-F", os.path.expanduser(args.config)])
    ssh_cmd.append(selected_alias)

    try:
        os.execvp("ssh", ssh_cmd)
    except FileNotFoundError:
        print(t("cli.no_ssh"), file=sys.stderr)
        return 127
    return 0


if __name__ == "__main__":
    raise SystemExit(main())
