#!/usr/bin/env python3
from __future__ import annotations

import argparse
import datetime
import glob
import json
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

SECTION_RE = re.compile(r"^\s*(Host|Match)(?:\s+|=)\s*(.+?)\s*$", re.IGNORECASE)
COMMENT_RE = re.compile(r"^\s*#\s*(.*?)\s*$")
DIVIDER_RE = re.compile(r"^\s*#\s*[-=*#]{3,}\s*$")
DESC_RE = re.compile(r"^\s*#\s*desc:\s*(.*?)\s*$", re.IGNORECASE)
DIRECTIVE_RE = re.compile(r"^\s*([A-Za-z][A-Za-z0-9]*)(?:\s*=\s*|\s+)(.+?)\s*$")

SORT_MODES = ("recent", "config", "name")

I18N = {
    "zh": {
        "time.just_now": "刚刚",
        "time.min_ago": "{n}m前",
        "time.hour_ago": "{n}h前",
        "time.day_ago": "{n}d前",
        "err.prefix": "错误: {message}",
        "err.alias_empty": "别名不能为空",
        "err.alias_invalid": "别名不能包含空格或通配符 (* ? !)",
        "err.alias_exists": "别名已存在: {alias}",
        "err.host_empty": "主机地址不能为空",
        "err.host_space": "主机地址不能包含空格",
        "err.port_nan": "端口必须是 1-65535 的数字",
        "err.port_range": "端口范围必须是 1-65535",
        "err.not_found_after_add": "添加后未找到服务器: {alias}",
        "err.not_found_after_update": "更新后未找到服务器: {alias}",
        "err.no_match": "未找到匹配的服务器: {query}",
        "err.not_found": "未找到服务器: {alias}",
        "err.include_update": "服务器 {alias} 来自 Include 文件 {source}，请使用 --config {source} 修改",
        "err.include_remove": "服务器 {alias} 来自 Include 文件 {source}，请使用 --config {source} 删除",
        "err.unknown_alias": "未知服务器别名: {alias}（请先通过 list 确认别名）",
        "err.missing_cmd": "缺少要执行的远程命令",
        "err.no_ssh": "未找到 ssh 命令",
        "err.exec_timeout": "远程命令执行超时 ({timeout}s)",
        "err.inspect_timeout": "服务器巡检超时 ({timeout}s)",
        "err.ssh_exit": "ssh 退出码 {code}",
        "err.inspect_failed": "巡检 {alias} 失败: {detail}",
        "list.empty": "暂无匹配的服务器配置",
        "col.alias": "别名",
        "col.target": "目标地址",
        "col.last_used": "最近连接",
        "col.desc": "备注",
        "get.summary": "别名: {alias}  目标: {target}  最近连接: {last_used}",
        "get.desc": "  备注: {val}",
        "get.key": "  密钥: {val}",
        "get.proxy": "  跳板: {val}",
        "get.source": "  来源: {source} ({mode})",
        "get.editable": "可编辑",
        "get.readonly": "Include 只读",
        "msg.added": "已添加服务器: {alias} ({target})",
        "msg.updated": "已更新服务器: {alias} ({target})",
        "msg.removed": "已删除服务器: {alias}",
        "inspect.title": "=== 巡检结果: {alias} ({target}) ===",
        "inspect.desc": "备注: {desc}",
        "inspect.host": "主机名",
        "inspect.os": "系统",
        "inspect.kernel": "内核",
        "inspect.uptime": "运行与负载",
        "inspect.cpu": "CPU 核数",
        "inspect.mem": "内存",
        "inspect.disk": "磁盘",
        "inspect.docker": "Docker 容器",
        "inspect.systemd_failed": "异常 Systemd 服务",
    },
    "en": {
        "time.just_now": "just now",
        "time.min_ago": "{n}m ago",
        "time.hour_ago": "{n}h ago",
        "time.day_ago": "{n}d ago",
        "err.prefix": "Error: {message}",
        "err.alias_empty": "Alias cannot be empty",
        "err.alias_invalid": "Alias cannot contain spaces or wildcards (* ? !)",
        "err.alias_exists": "Alias already exists: {alias}",
        "err.host_empty": "HostName cannot be empty",
        "err.host_space": "HostName cannot contain spaces",
        "err.port_nan": "Port must be a number between 1 and 65535",
        "err.port_range": "Port must be between 1 and 65535",
        "err.not_found_after_add": "Host not found after add: {alias}",
        "err.not_found_after_update": "Host not found after update: {alias}",
        "err.no_match": "No matching host found: {query}",
        "err.not_found": "Host not found: {alias}",
        "err.include_update": "Host {alias} comes from Include file {source}; pass --config {source} to update",
        "err.include_remove": "Host {alias} comes from Include file {source}; pass --config {source} to remove",
        "err.unknown_alias": "Unknown host alias: {alias} (run list to verify available aliases)",
        "err.missing_cmd": "Missing remote command to execute",
        "err.no_ssh": "ssh command not found",
        "err.exec_timeout": "Remote command timed out ({timeout}s)",
        "err.inspect_timeout": "Host inspection timed out ({timeout}s)",
        "err.ssh_exit": "ssh exit code {code}",
        "err.inspect_failed": "Failed to inspect {alias}: {detail}",
        "list.empty": "No matching hosts found",
        "col.alias": "Alias",
        "col.target": "Target",
        "col.last_used": "Last Used",
        "col.desc": "Description",
        "get.summary": "Alias: {alias}  Target: {target}  Last Used: {last_used}",
        "get.desc": "  Description: {val}",
        "get.key": "  IdentityFile: {val}",
        "get.proxy": "  ProxyJump: {val}",
        "get.source": "  Source: {source} ({mode})",
        "get.editable": "editable",
        "get.readonly": "Include read-only",
        "msg.added": "Added host: {alias} ({target})",
        "msg.updated": "Updated host: {alias} ({target})",
        "msg.removed": "Removed host: {alias}",
        "inspect.title": "=== Inspect: {alias} ({target}) ===",
        "inspect.desc": "Description: {desc}",
        "inspect.host": "Hostname",
        "inspect.os": "OS",
        "inspect.kernel": "Kernel",
        "inspect.uptime": "Uptime & Load",
        "inspect.cpu": "CPU Cores",
        "inspect.mem": "Memory",
        "inspect.disk": "Disk",
        "inspect.docker": "Docker Containers",
        "inspect.systemd_failed": "Failed Systemd Units",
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

INSPECT_SCRIPT = (
    "printf '===HOST===\\n'; hostname 2>/dev/null || uname -n; "
    "printf '===KERNEL===\\n'; uname -srm 2>/dev/null; "
    "printf '===OS===\\n'; "
    "if [ -r /etc/os-release ]; then . /etc/os-release && printf '%s\\n' \"${PRETTY_NAME:-$NAME}\"; "
    "elif command -v sw_vers >/dev/null 2>&1; then sw_vers -productName; "
    "else uname -s; fi; "
    "printf '===UPTIME===\\n'; uptime 2>/dev/null; "
    "printf '===CPU===\\n'; nproc 2>/dev/null || sysctl -n hw.ncpu 2>/dev/null || echo unknown; "
    "printf '===MEM===\\n'; free -h 2>/dev/null || vm_stat 2>/dev/null; "
    "printf '===DISK===\\n'; df -hP 2>/dev/null || df -h 2>/dev/null; "
    "printf '===DOCKER===\\n'; "
    "if command -v docker >/dev/null 2>&1; then docker ps --format '{{.Names}}\\t{{.Status}}\\t{{.Ports}}' 2>/dev/null || true; fi; "
    "printf '===SYSTEMD_FAILED===\\n'; "
    "if command -v systemctl >/dev/null 2>&1; then systemctl --failed --no-legend --plain 2>/dev/null || true; fi"
)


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


def default_config_path() -> str:
    return os.environ.get("SSHLIST_CONFIG") or os.path.expanduser("~/.ssh/config")


def default_state_path() -> str:
    env_state = os.environ.get("SSHLIST_STATE")
    if env_state:
        return os.path.expanduser(env_state)
    xdg = os.environ.get("XDG_CONFIG_HOME") or os.path.expanduser("~/.config")
    return os.path.join(xdg, "sshlist", "state.json")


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
    editable: bool = True
    source: str = ""

    def target_display(self) -> str:
        host = self.hostname or self.alias
        prefix = f"{self.user}@" if self.user else ""
        suffix = f":{self.port}" if self.port and self.port != "22" else ""
        return f"{prefix}{host}{suffix}"

    def to_dict(self, last_used: Optional[float], now: Optional[float] = None) -> dict:
        return {
            "alias": self.alias,
            "hostname": self.hostname,
            "user": self.user,
            "port": self.port or "22",
            "identity_file": self.identity_file,
            "desc": self.desc,
            "target": self.target_display(),
            "last_used": last_used,
            "last_used_human": format_last_used(last_used, now),
            "editable": self.editable,
            "source": self.source,
        }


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

    def sort_hosts(self, hosts: list[HostEntry], mode: Optional[str] = None) -> list[HostEntry]:
        active_mode = mode if mode in SORT_MODES else self.sort_mode
        if active_mode == "config":
            return sorted(hosts, key=lambda h: h.config_order)
        if active_mode == "name":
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
        self.all_hosts: list[HostEntry] = []
        self.load()

    def load(self) -> list[HostEntry]:
        if not os.path.exists(self.config_path):
            self.sections = []
            self.hosts = []
            self.all_hosts = []
            return self.all_hosts
        lines = self._read_normalized_lines(self.config_path)
        self.sections = self._split_sections(lines)
        self.hosts = self._extract_hosts(self.sections, self.config_path, True, 0)
        self.all_hosts = list(self.hosts)
        seen_aliases = {h.alias for h in self.hosts}
        visited = {os.path.realpath(self.config_path)}
        self._load_includes(self.config_path, self.sections, seen_aliases, visited)
        return self.all_hosts

    def _read_normalized_lines(self, path: str) -> list[str]:
        with open(path, "r", encoding="utf-8", errors="replace") as fh:
            raw = fh.read()
        lines = raw.splitlines(keepends=True)
        return [ln if ln.endswith("\n") else ln + "\n" for ln in lines]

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

    def _extract_hosts(
        self,
        sections: list[ConfigSection],
        source_path: str,
        editable: bool,
        start_order: int,
    ) -> list[HostEntry]:
        hosts: list[HostEntry] = []
        order = start_order
        for sec_idx, sec in enumerate(sections):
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
                    editable=editable,
                    source=source_path,
                )
            )
            order += 1
        return hosts

    def _load_includes(
        self,
        current_path: str,
        sections: list[ConfigSection],
        seen_aliases: set[str],
        visited: set[str],
    ) -> None:
        base_dir = os.path.dirname(os.path.abspath(current_path))
        ssh_dir = os.path.expanduser("~/.ssh")
        include_patterns: list[str] = []
        for sec in sections:
            if sec.kind != "preamble":
                continue
            for line in sec.raw_lines:
                if COMMENT_RE.match(line):
                    continue
                kv = DIRECTIVE_RE.match(line)
                if kv and kv.group(1).lower() == "include":
                    include_patterns.extend(parse_tokens(kv.group(2)))

        for pattern in include_patterns:
            expanded = os.path.expanduser(pattern)
            if os.path.isabs(expanded):
                candidates = [expanded]
            else:
                candidates = [os.path.join(base_dir, expanded)]
                if os.path.realpath(base_dir) != os.path.realpath(ssh_dir):
                    candidates.append(os.path.join(ssh_dir, expanded))
            matched_files: list[str] = []
            for cand in candidates:
                matched_files = sorted(glob.glob(cand))
                if matched_files:
                    break
            for inc_file in matched_files:
                if not os.path.isfile(inc_file):
                    continue
                real = os.path.realpath(inc_file)
                if real in visited:
                    continue
                visited.add(real)
                try:
                    inc_lines = self._read_normalized_lines(inc_file)
                except OSError:
                    continue
                inc_sections = self._split_sections(inc_lines)
                inc_hosts = self._extract_hosts(
                    inc_sections,
                    inc_file,
                    False,
                    len(self.all_hosts),
                )
                for h in inc_hosts:
                    if h.alias not in seen_aliases:
                        seen_aliases.add(h.alias)
                        self.all_hosts.append(h)
                self._load_includes(inc_file, inc_sections, seen_aliases, visited)

    def find_by_alias(self, alias: str) -> Optional[HostEntry]:
        for h in self.all_hosts:
            if h.alias == alias:
                return h
        return None

    def find_editable_by_alias(self, alias: str) -> Optional[HostEntry]:
        for h in self.hosts:
            if h.alias == alias:
                return h
        return None

    def validate(
        self,
        alias: str,
        hostname: str,
        user: str,
        port: str,
        identity_file: str,
        desc: str,
        exclude_alias: Optional[str] = None,
    ) -> tuple[str, str, str, str, str, str]:
        alias = alias.strip()
        hostname = hostname.strip()
        user = user.strip()
        port = port.strip() or "22"
        identity_file = identity_file.strip()
        desc = desc.replace("\r", "").replace("\n", "").strip()

        if not alias:
            raise ValueError(t("err.alias_empty"))
        if any(ch.isspace() for ch in alias) or any(ch in alias for ch in "*?!"):
            raise ValueError(t("err.alias_invalid"))
        for host in self.all_hosts:
            if host.alias != exclude_alias and host.alias == alias:
                raise ValueError(t("err.alias_exists", alias=alias))
        if not hostname:
            raise ValueError(t("err.host_empty"))
        if any(ch.isspace() for ch in hostname):
            raise ValueError(t("err.host_space"))
        if not port.isdigit():
            raise ValueError(t("err.port_nan"))
        port_num = int(port)
        if port_num < 1 or port_num > 65535:
            raise ValueError(t("err.port_range"))

        return alias, hostname, user, str(port_num), identity_file, desc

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

    def _write_sections(self) -> Optional[str]:
        backup_path = self._backup_config()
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
        return backup_path

    def add_host(
        self,
        alias: str,
        hostname: str,
        user: str,
        port: str,
        identity_file: str,
        desc: str,
    ) -> tuple[HostEntry, Optional[str]]:
        alias, hostname, user, port, identity_file, desc = self.validate(
            alias, hostname, user, port, identity_file, desc
        )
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
        backup_path = self._write_sections()
        self.load()
        entry = self.find_editable_by_alias(alias)
        if entry is None:
            raise RuntimeError(t("err.not_found_after_add", alias=alias))
        return entry, backup_path

    def update_host(
        self,
        host: HostEntry,
        alias: str,
        hostname: str,
        user: str,
        port: str,
        identity_file: str,
        desc: str,
    ) -> tuple[HostEntry, Optional[str]]:
        alias, hostname, user, port, identity_file, desc = self.validate(
            alias,
            hostname,
            user,
            port,
            identity_file,
            desc,
            exclude_alias=host.alias,
        )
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
        backup_path = self._write_sections()
        self.load()
        entry = self.find_editable_by_alias(alias)
        if entry is None:
            raise RuntimeError(t("err.not_found_after_update", alias=alias))
        return entry, backup_path

    def delete_host(self, host: HostEntry) -> Optional[str]:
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
        backup_path = self._write_sections()
        self.load()
        return backup_path


def ssh_base_args(config_path: str) -> list[str]:
    cmd = ["ssh"]
    if os.path.abspath(os.path.expanduser(config_path)) != os.path.abspath(
        os.path.expanduser("~/.ssh/config")
    ):
        cmd.extend(["-F", os.path.expanduser(config_path)])
    return cmd


def resolve_effective_ssh(config_path: str, alias: str) -> dict:
    cmd = ssh_base_args(config_path) + ["-G", "--", alias]
    try:
        proc = subprocess.run(
            cmd,
            capture_output=True,
            text=True,
            timeout=5,
            check=False,
        )
    except (OSError, subprocess.TimeoutExpired):
        return {}
    if proc.returncode != 0:
        return {}
    effective: dict = {}
    identities: list[str] = []
    for line in proc.stdout.splitlines():
        parts = line.split(None, 1)
        if len(parts) != 2:
            continue
        k, v = parts[0].lower(), parts[1].strip()
        if k in ("hostname", "user", "port", "proxyjump"):
            effective[k] = v
        elif k == "identityfile":
            identities.append(v)
    if identities:
        effective["identityfile"] = identities
    return effective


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


def parse_inspect_output(text: str) -> dict:
    sections: dict[str, list[str]] = {}
    current_key: Optional[str] = None
    for line in text.splitlines():
        if line.startswith("===") and line.endswith("===") and len(line) > 6:
            current_key = line[3:-3].lower()
            sections[current_key] = []
        elif current_key is not None:
            sections[current_key].append(line)
    return {k: "\n".join(v).strip() for k, v in sections.items()}


def emit_error(message: str, as_json: bool, code: int = 1) -> int:
    if as_json:
        print(json.dumps({"ok": False, "error": message}, ensure_ascii=False, indent=2))
    else:
        print(t("err.prefix", message=message), file=sys.stderr)
    return code


def cmd_list(args, cfg: SSHConfigManager, state: StateManager) -> int:
    hosts = filter_hosts(state.sort_hosts(cfg.all_hosts, args.sort), args.query)
    now = time.time()
    if args.json:
        payload = {
            "ok": True,
            "config": cfg.config_path,
            "sort_mode": args.sort or state.sort_mode,
            "count": len(hosts),
            "hosts": [h.to_dict(state.last_used.get(h.alias), now) for h in hosts],
        }
        print(json.dumps(payload, ensure_ascii=False, indent=2))
        return 0
    if not hosts:
        print(t("list.empty"))
        return 0
    header = (
        pad_to_width(t("col.alias"), 18)
        + "  "
        + pad_to_width(t("col.target"), 28)
        + "  "
        + pad_to_width(t("col.last_used"), 10)
        + "  "
        + t("col.desc")
    )
    print(header)
    print("-" * 78)
    for h in hosts:
        last_str = format_last_used(state.last_used.get(h.alias), now)
        desc = h.desc or "-"
        if not h.editable:
            desc = f"{desc} [Include: {h.source}]"
        line = (
            pad_to_width(h.alias, 18)
            + "  "
            + pad_to_width(h.target_display(), 28)
            + "  "
            + pad_to_width(last_str, 10)
            + "  "
            + desc
        )
        print(line)
    return 0


def cmd_get(args, cfg: SSHConfigManager, state: StateManager) -> int:
    exact = cfg.find_by_alias(args.query)
    matches = [exact] if exact else filter_hosts(state.sort_hosts(cfg.all_hosts), args.query)
    if not matches:
        return emit_error(t("err.no_match", query=args.query), args.json)
    now = time.time()
    enriched = []
    for h in matches[:10]:
        item = h.to_dict(state.last_used.get(h.alias), now)
        eff = resolve_effective_ssh(cfg.config_path, h.alias)
        if eff:
            item["effective"] = eff
        enriched.append(item)
    if args.json:
        print(
            json.dumps(
                {"ok": True, "count": len(enriched), "hosts": enriched},
                ensure_ascii=False,
                indent=2,
            )
        )
        return 0
    for item in enriched:
        print(
            t(
                "get.summary",
                alias=item["alias"],
                target=item["target"],
                last_used=item["last_used_human"],
            )
        )
        if item["desc"]:
            print(t("get.desc", val=item["desc"]))
        if item["identity_file"]:
            print(t("get.key", val=item["identity_file"]))
        eff = item.get("effective", {})
        if eff.get("proxyjump") and eff["proxyjump"] != "none":
            print(t("get.proxy", val=eff["proxyjump"]))
        mode = t("get.editable") if item["editable"] else t("get.readonly")
        print(t("get.source", source=item["source"], mode=mode))
    return 0


def cmd_add(args, cfg: SSHConfigManager, state: StateManager) -> int:
    try:
        entry, backup = cfg.add_host(
            args.alias,
            args.hostname,
            args.user,
            args.port,
            args.identity_file,
            args.desc,
        )
    except (ValueError, OSError, RuntimeError) as exc:
        return emit_error(str(exc), args.json)
    now = time.time()
    if args.json:
        print(
            json.dumps(
                {
                    "ok": True,
                    "action": "add",
                    "backup": backup,
                    "host": entry.to_dict(state.last_used.get(entry.alias), now),
                },
                ensure_ascii=False,
                indent=2,
            )
        )
    else:
        print(t("msg.added", alias=entry.alias, target=entry.target_display()))
    return 0


def cmd_update(args, cfg: SSHConfigManager, state: StateManager) -> int:
    target = cfg.find_editable_by_alias(args.alias)
    if target is None:
        other = cfg.find_by_alias(args.alias)
        if other is not None and not other.editable:
            return emit_error(
                t("err.include_update", alias=args.alias, source=other.source),
                args.json,
            )
        return emit_error(t("err.not_found", alias=args.alias), args.json)

    new_alias = args.new_alias if args.new_alias is not None else target.alias
    new_hostname = args.hostname if args.hostname is not None else target.hostname
    if args.clear_user:
        new_user = ""
    elif args.user is not None:
        new_user = args.user
    else:
        new_user = target.user
    new_port = args.port if args.port is not None else target.port
    if args.clear_identity_file:
        new_identity = ""
    elif args.identity_file is not None:
        new_identity = args.identity_file
    else:
        new_identity = target.identity_file
    if args.clear_desc:
        new_desc = ""
    elif args.desc is not None:
        new_desc = args.desc
    else:
        new_desc = target.desc

    try:
        old_alias = target.alias
        updated, backup = cfg.update_host(
            target,
            new_alias,
            new_hostname,
            new_user,
            new_port,
            new_identity,
            new_desc,
        )
        state.rename_alias(old_alias, updated.alias)
    except (ValueError, OSError, RuntimeError) as exc:
        return emit_error(str(exc), args.json)

    now = time.time()
    if args.json:
        print(
            json.dumps(
                {
                    "ok": True,
                    "action": "update",
                    "old_alias": old_alias,
                    "backup": backup,
                    "host": updated.to_dict(state.last_used.get(updated.alias), now),
                },
                ensure_ascii=False,
                indent=2,
            )
        )
    else:
        print(t("msg.updated", alias=updated.alias, target=updated.target_display()))
    return 0


def cmd_remove(args, cfg: SSHConfigManager, state: StateManager) -> int:
    target = cfg.find_editable_by_alias(args.alias)
    if target is None:
        other = cfg.find_by_alias(args.alias)
        if other is not None and not other.editable:
            return emit_error(
                t("err.include_remove", alias=args.alias, source=other.source),
                args.json,
            )
        return emit_error(t("err.not_found", alias=args.alias), args.json)
    try:
        backup = cfg.delete_host(target)
        state.remove_alias(target.alias)
    except OSError as exc:
        return emit_error(str(exc), args.json)
    if args.json:
        print(
            json.dumps(
                {
                    "ok": True,
                    "action": "remove",
                    "alias": target.alias,
                    "backup": backup,
                },
                ensure_ascii=False,
                indent=2,
            )
        )
    else:
        print(t("msg.removed", alias=target.alias))
    return 0


def run_remote_ssh(
    config_path: str,
    alias: str,
    remote_args: list[str],
    timeout: int,
) -> subprocess.CompletedProcess:
    cmd = ssh_base_args(config_path) + [
        "-T",
        "-o",
        "BatchMode=yes",
        "-o",
        "ConnectTimeout=10",
        "--",
        alias,
        *remote_args,
    ]
    eff_timeout = None if timeout <= 0 else timeout
    return subprocess.run(
        cmd,
        capture_output=True,
        text=True,
        timeout=eff_timeout,
        check=False,
    )


def cmd_exec(args, cfg: SSHConfigManager, state: StateManager) -> int:
    target = cfg.find_by_alias(args.alias)
    if target is None:
        return emit_error(t("err.unknown_alias", alias=args.alias), args.json)
    remote_cmd = list(args.command)
    if remote_cmd and remote_cmd[0] == "--":
        remote_cmd = remote_cmd[1:]
    if not remote_cmd:
        return emit_error(t("err.missing_cmd"), args.json)
    try:
        proc = run_remote_ssh(cfg.config_path, target.alias, remote_cmd, args.timeout)
    except FileNotFoundError:
        return emit_error(t("err.no_ssh"), args.json, code=127)
    except subprocess.TimeoutExpired:
        return emit_error(t("err.exec_timeout", timeout=args.timeout), args.json, code=124)

    if proc.returncode != 255 and not args.no_record:
        state.record_use(target.alias)

    if args.json:
        print(
            json.dumps(
                {
                    "ok": proc.returncode == 0,
                    "alias": target.alias,
                    "target": target.target_display(),
                    "exit_code": proc.returncode,
                    "stdout": proc.stdout,
                    "stderr": proc.stderr,
                },
                ensure_ascii=False,
                indent=2,
            )
        )
    else:
        if proc.stdout:
            sys.stdout.write(proc.stdout)
        if proc.stderr:
            sys.stderr.write(proc.stderr)
    return proc.returncode


def cmd_inspect(args, cfg: SSHConfigManager, state: StateManager) -> int:
    target = cfg.find_by_alias(args.alias)
    if target is None:
        return emit_error(t("err.unknown_alias", alias=args.alias), args.json)
    try:
        proc = run_remote_ssh(cfg.config_path, target.alias, [INSPECT_SCRIPT], args.timeout)
    except FileNotFoundError:
        return emit_error(t("err.no_ssh"), args.json, code=127)
    except subprocess.TimeoutExpired:
        return emit_error(t("err.inspect_timeout", timeout=args.timeout), args.json, code=124)

    if proc.returncode != 255:
        state.record_use(target.alias)

    if proc.returncode != 0:
        err_detail = (proc.stderr or proc.stdout).strip() or t("err.ssh_exit", code=proc.returncode)
        return emit_error(
            t("err.inspect_failed", alias=target.alias, detail=err_detail),
            args.json,
            code=proc.returncode,
        )

    sections = parse_inspect_output(proc.stdout)
    if args.json:
        print(
            json.dumps(
                {
                    "ok": True,
                    "alias": target.alias,
                    "target": target.target_display(),
                    "desc": target.desc,
                    "inspect": sections,
                },
                ensure_ascii=False,
                indent=2,
            )
        )
        return 0

    print(t("inspect.title", alias=target.alias, target=target.target_display()))
    if target.desc:
        print(t("inspect.desc", desc=target.desc))
    labels = [
        ("host", t("inspect.host")),
        ("os", t("inspect.os")),
        ("kernel", t("inspect.kernel")),
        ("uptime", t("inspect.uptime")),
        ("cpu", t("inspect.cpu")),
        ("mem", t("inspect.mem")),
        ("disk", t("inspect.disk")),
        ("docker", t("inspect.docker")),
        ("systemd_failed", t("inspect.systemd_failed")),
    ]
    for key, title in labels:
        val = sections.get(key, "")
        if not val:
            continue
        if "\n" in val:
            print(f"\n[{title}]\n{val}")
        else:
            print(f"[{title}] {val}")
    return 0


def build_parser() -> argparse.ArgumentParser:
    sub_common = argparse.ArgumentParser(add_help=False)
    sub_common.add_argument("--config", default=argparse.SUPPRESS)
    sub_common.add_argument("--state", default=argparse.SUPPRESS)
    sub_common.add_argument("--json", action="store_true", default=argparse.SUPPRESS)

    parser = argparse.ArgumentParser(prog="sshlist_ctl.py")
    parser.add_argument("--config", default=default_config_path())
    parser.add_argument("--state", default=default_state_path())
    parser.add_argument("--json", action="store_true", default=False)

    sub = parser.add_subparsers(dest="subcommand", required=True)

    p_list = sub.add_parser("list", parents=[sub_common])
    p_list.add_argument("-q", "--query", default="")
    p_list.add_argument("--sort", choices=SORT_MODES, default=None)
    p_list.set_defaults(func=cmd_list)

    p_get = sub.add_parser("get", parents=[sub_common])
    p_get.add_argument("query")
    p_get.set_defaults(func=cmd_get)

    p_add = sub.add_parser("add", parents=[sub_common])
    p_add.add_argument("--alias", required=True)
    p_add.add_argument("--hostname", required=True)
    p_add.add_argument("--user", default="")
    p_add.add_argument("--port", default="22")
    p_add.add_argument("--identity-file", default="")
    p_add.add_argument("--desc", default="")
    p_add.set_defaults(func=cmd_add)

    p_upd = sub.add_parser("update", parents=[sub_common])
    p_upd.add_argument("alias")
    p_upd.add_argument("--new-alias", default=None)
    p_upd.add_argument("--hostname", default=None)
    p_upd.add_argument("--user", default=None)
    p_upd.add_argument("--clear-user", action="store_true")
    p_upd.add_argument("--port", default=None)
    p_upd.add_argument("--identity-file", default=None)
    p_upd.add_argument("--clear-identity-file", action="store_true")
    p_upd.add_argument("--desc", default=None)
    p_upd.add_argument("--clear-desc", action="store_true")
    p_upd.set_defaults(func=cmd_update)

    p_rm = sub.add_parser("remove", parents=[sub_common])
    p_rm.add_argument("alias")
    p_rm.set_defaults(func=cmd_remove)

    p_exec = sub.add_parser("exec", parents=[sub_common])
    p_exec.add_argument("--timeout", type=int, default=30)
    p_exec.add_argument("--no-record", action="store_true")
    p_exec.add_argument("alias")
    p_exec.add_argument("command", nargs=argparse.REMAINDER)
    p_exec.set_defaults(func=cmd_exec)

    p_insp = sub.add_parser("inspect", parents=[sub_common])
    p_insp.add_argument("--timeout", type=int, default=20)
    p_insp.add_argument("alias")
    p_insp.set_defaults(func=cmd_inspect)

    return parser


def main(argv: Optional[list[str]] = None) -> int:
    parser = build_parser()
    args = parser.parse_args(argv)
    state = StateManager(args.state)
    backup_dir = os.path.join(state.state_dir(), "backups")
    cfg = SSHConfigManager(args.config, backup_dir)
    return args.func(args, cfg, state)


if __name__ == "__main__":
    raise SystemExit(main())
