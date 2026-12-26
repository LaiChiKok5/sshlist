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
        "key.err.name_empty": "密钥名称不能为空",
        "key.err.name_invalid": "密钥名称只能包含字母、数字、.、_、-，且不能以 . 开头或以 .pub 结尾",
        "key.err.exists": "密钥已存在: {path}（如需覆盖请加 --force）",
        "key.err.not_found": "未找到密钥: {name}",
        "key.err.in_use": "密钥仍被以下服务器引用: {hosts}（如需强制删除请加 --force）",
        "key.err.no_keygen": "未找到 ssh-keygen 命令",
        "key.err.file_missing": "源文件不存在: {path}",
        "key.err.file_too_large": "源文件过大，不像有效私钥: {path}",
        "key.err.invalid_format": "不是有效的私钥内容（缺少 BEGIN/END PRIVATE KEY 标记）",
        "key.err.validate_failed": "私钥格式校验失败: {detail}",
        "key.err.gen_failed": "生成密钥失败: {detail}",
        "key.list.empty": "暂无 SSH 密钥",
        "key.col.name": "名称",
        "key.col.mode": "权限",
        "key.col.type": "类型",
        "key.col.used": "关联主机",
        "key.msg.generated": "已生成密钥: {path}",
        "key.msg.imported": "已导入私钥: {path} (0600)",
        "key.msg.imported_passphrase": "已导入加密私钥: {path} (0600，含口令未自动生成 .pub)",
        "key.msg.pub_saved": "对应公钥: {path}",
        "key.msg.fingerprint": "指纹: {fp}",
        "key.msg.removed": "已删除密钥: {path}",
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
        "key.err.name_empty": "Key name cannot be empty",
        "key.err.name_invalid": "Key name may only contain letters, digits, '.', '_', '-', and cannot start with '.' or end with '.pub'",
        "key.err.exists": "Key already exists: {path} (pass --force to overwrite)",
        "key.err.not_found": "Key not found: {name}",
        "key.err.in_use": "Key is still referenced by hosts: {hosts} (pass --force to remove anyway)",
        "key.err.no_keygen": "ssh-keygen command not found",
        "key.err.file_missing": "Source file not found: {path}",
        "key.err.file_too_large": "Source file is too large to be an SSH private key: {path}",
        "key.err.invalid_format": "Invalid private key format (missing BEGIN/END PRIVATE KEY markers)",
        "key.err.validate_failed": "Private key validation failed: {detail}",
        "key.err.gen_failed": "Failed to generate key: {detail}",
        "key.list.empty": "No SSH keys found",
        "key.col.name": "Name",
        "key.col.mode": "Mode",
        "key.col.type": "Type",
        "key.col.used": "Used By",
        "key.msg.generated": "Generated key: {path}",
        "key.msg.imported": "Imported private key: {path} (0600)",
        "key.msg.imported_passphrase": "Imported encrypted private key: {path} (0600; passphrase set, .pub skipped)",
        "key.msg.pub_saved": "Public key: {path}",
        "key.msg.fingerprint": "Fingerprint: {fp}",
        "key.msg.removed": "Removed key: {path}",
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

    def to_dict(self) -> dict:
        return {
            "name": self.name,
            "path": self.path,
            "display_path": self.display_path,
            "pub_path": self.pub_path,
            "has_pub": bool(self.pub_path),
            "mode": self.mode,
            "mode_ok": self.mode_ok,
            "key_type": self.key_type,
            "fingerprint": self.fingerprint,
            "used_by": self.used_by,
            "managed": self.managed,
        }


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

    def import_key_file(
        self,
        name: str,
        src_path: str,
        hosts: list[HostEntry],
        force: bool = False,
    ) -> tuple[KeyEntry, str, bool]:
        name = self.validate_name(name)
        if not shutil.which("ssh-keygen"):
            raise RuntimeError(t("key.err.no_keygen"))
        expanded = os.path.expanduser(src_path.strip())
        if not os.path.isfile(expanded):
            raise ValueError(t("key.err.file_missing", path=src_path))
        if os.path.getsize(expanded) > MAX_PRIVATE_KEY_BYTES:
            raise ValueError(t("key.err.file_too_large", path=src_path))
        with open(expanded, "r", encoding="utf-8", errors="strict") as fh:
            raw_text = fh.read()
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


def cmd_keys(args, cfg: SSHConfigManager, state: StateManager) -> int:
    key_mgr = SSHKeyManager(args.keys_dir)
    keys = key_mgr.list_keys(cfg.all_hosts)
    if args.json:
        print(
            json.dumps(
                {
                    "ok": True,
                    "keys_dir": key_mgr.keys_dir,
                    "count": len(keys),
                    "keys": [k.to_dict() for k in keys],
                },
                ensure_ascii=False,
                indent=2,
            )
        )
        return 0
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


def cmd_keygen(args, cfg: SSHConfigManager, state: StateManager) -> int:
    key_mgr = SSHKeyManager(args.keys_dir)
    try:
        entry, pub_text = key_mgr.generate_key(
            args.name,
            cfg.all_hosts,
            comment=args.comment,
            force=args.force,
        )
    except (OSError, ValueError, RuntimeError) as exc:
        return emit_error(str(exc), args.json)
    if args.json:
        print(
            json.dumps(
                {
                    "ok": True,
                    "action": "keygen",
                    "key": entry.to_dict(),
                    "public_key": pub_text,
                },
                ensure_ascii=False,
                indent=2,
            )
        )
        return 0
    print(t("key.msg.generated", path=entry.display_path))
    if entry.pub_path:
        print(t("key.msg.pub_saved", path=shorten_home(entry.pub_path)))
    if entry.fingerprint:
        print(t("key.msg.fingerprint", fp=entry.fingerprint))
    if pub_text:
        print(pub_text)
    return 0


def cmd_key_import(args, cfg: SSHConfigManager, state: StateManager) -> int:
    key_mgr = SSHKeyManager(args.keys_dir)
    try:
        entry, pub_text, pp = key_mgr.import_key_file(
            args.name,
            args.source,
            cfg.all_hosts,
            force=args.force,
        )
    except (OSError, ValueError, RuntimeError, UnicodeDecodeError) as exc:
        return emit_error(str(exc), args.json)
    if args.json:
        print(
            json.dumps(
                {
                    "ok": True,
                    "action": "key-import",
                    "key": entry.to_dict(),
                    "public_key": pub_text,
                    "passphrase_protected": pp,
                },
                ensure_ascii=False,
                indent=2,
            )
        )
        return 0
    if pp:
        print(t("key.msg.imported_passphrase", path=entry.display_path))
    else:
        print(t("key.msg.imported", path=entry.display_path))
    if entry.pub_path:
        print(t("key.msg.pub_saved", path=shorten_home(entry.pub_path)))
    if entry.fingerprint:
        print(t("key.msg.fingerprint", fp=entry.fingerprint))
    return 0


def cmd_key_remove(args, cfg: SSHConfigManager, state: StateManager) -> int:
    key_mgr = SSHKeyManager(args.keys_dir)
    entry = key_mgr.find_key(args.name, cfg.all_hosts)
    if entry is None:
        return emit_error(t("key.err.not_found", name=args.name), args.json)
    try:
        removed = key_mgr.delete_key(entry, cfg.all_hosts, force=args.force)
    except (OSError, ValueError) as exc:
        return emit_error(str(exc), args.json)
    if args.json:
        print(
            json.dumps(
                {
                    "ok": True,
                    "action": "key-remove",
                    "name": entry.name,
                    "removed": removed,
                },
                ensure_ascii=False,
                indent=2,
            )
        )
        return 0
    for p in removed:
        print(t("key.msg.removed", path=shorten_home(p)))
    return 0


def build_parser() -> argparse.ArgumentParser:
    sub_common = argparse.ArgumentParser(add_help=False)
    sub_common.add_argument("--config", default=argparse.SUPPRESS)
    sub_common.add_argument("--state", default=argparse.SUPPRESS)
    sub_common.add_argument("--keys-dir", default=argparse.SUPPRESS)
    sub_common.add_argument("--json", action="store_true", default=argparse.SUPPRESS)

    parser = argparse.ArgumentParser(prog="sshlist_ctl.py")
    parser.add_argument("--config", default=default_config_path())
    parser.add_argument("--state", default=default_state_path())
    parser.add_argument("--keys-dir", default=default_keys_dir())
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

    p_keys = sub.add_parser("keys", parents=[sub_common])
    p_keys.set_defaults(func=cmd_keys)

    p_keygen = sub.add_parser("keygen", parents=[sub_common])
    p_keygen.add_argument("--name", required=True)
    p_keygen.add_argument("--comment", default="")
    p_keygen.add_argument("--force", action="store_true")
    p_keygen.set_defaults(func=cmd_keygen)

    p_keyimp = sub.add_parser("key-import", parents=[sub_common])
    p_keyimp.add_argument("--name", required=True)
    p_keyimp.add_argument("--from", dest="source", required=True)
    p_keyimp.add_argument("--force", action="store_true")
    p_keyimp.set_defaults(func=cmd_key_import)

    p_keyrm = sub.add_parser("key-remove", parents=[sub_common])
    p_keyrm.add_argument("name")
    p_keyrm.add_argument("--force", action="store_true")
    p_keyrm.set_defaults(func=cmd_key_remove)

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
