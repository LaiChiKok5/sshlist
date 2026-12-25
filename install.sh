#!/usr/bin/env bash
set -euo pipefail

detect_lang() {
    local val="${SSHLIST_LANG:-}"
    if [ -z "$val" ]; then
        val="${LC_ALL:-${LC_MESSAGES:-${LANG:-${LANGUAGE:-}}}}"
    fi
    case "$val" in
        zh*|ZH*) printf 'zh' ;;
        *) printf 'en' ;;
    esac
}

LANG_CODE="$(detect_lang)"

msg() {
    local zh_fmt="$1"
    local en_fmt="$2"
    shift 2
    if [ "$LANG_CODE" = "zh" ]; then
        printf "$zh_fmt" "$@"
    else
        printf "$en_fmt" "$@"
    fi
}

INSTALL_DIR="${SSHLIST_INSTALL_DIR:-$HOME/.local/bin}"
INSTALL_DIR="${INSTALL_DIR%/}"
BIN_NAME="sshlist"
SRC_NAME="sshlist.py"
REPO="${SSHLIST_REPO:-LaiChiKok5/sshlist}"
REF="${SSHLIST_REF:-main}"
RAW_URL="${SSHLIST_RAW_URL:-https://raw.githubusercontent.com/${REPO}/${REF}/${SRC_NAME}}"
TARGET_PATH="${INSTALL_DIR}/${BIN_NAME}"

if [ "${1:-}" = "--uninstall" ]; then
    if [ -f "$TARGET_PATH" ]; then
        rm -f "$TARGET_PATH"
        msg '已卸载 %s\n' 'Uninstalled %s\n' "$TARGET_PATH"
    else
        msg '未找到已安装的 %s\n' '%s is not installed\n' "$TARGET_PATH"
    fi
    exit 0
fi

OS_NAME="$(uname -s 2>/dev/null || echo unknown)"
case "$OS_NAME" in
    Linux|Darwin)
        ;;
    *)
        msg '错误: 仅支持 Linux 和 macOS (当前系统: %s)\n' 'Error: only Linux and macOS are supported (detected: %s)\n' "$OS_NAME" >&2
        exit 1
        ;;
esac

if ! command -v python3 >/dev/null 2>&1; then
    msg '错误: 需要安装 python3 (>= 3.7)\n' 'Error: python3 (>= 3.7) is required\n' >&2
    exit 1
fi

if ! python3 -c 'import sys; sys.exit(0 if sys.version_info >= (3, 7) else 1)' >/dev/null 2>&1; then
    msg '错误: 需要 python3 >= 3.7\n' 'Error: python3 >= 3.7 is required\n' >&2
    exit 1
fi

if ! command -v ssh >/dev/null 2>&1; then
    msg '错误: 需要安装 ssh (OpenSSH 客户端)\n' 'Error: ssh (OpenSSH client) is required\n' >&2
    exit 1
fi

TMP_FILE=""
cleanup() {
    if [ -n "$TMP_FILE" ] && [ -f "$TMP_FILE" ]; then
        rm -f "$TMP_FILE"
    fi
}
trap cleanup EXIT

LOCAL_SRC=""
SCRIPT_PATH="${BASH_SOURCE:-}"
if [ -n "$SCRIPT_PATH" ] && [ -f "$SCRIPT_PATH" ]; then
    SCRIPT_DIR="$(cd "$(dirname "$SCRIPT_PATH")" && pwd)"
    if [ -f "${SCRIPT_DIR}/${SRC_NAME}" ]; then
        LOCAL_SRC="${SCRIPT_DIR}/${SRC_NAME}"
    elif [ -f "${SCRIPT_DIR}/${BIN_NAME}" ]; then
        LOCAL_SRC="${SCRIPT_DIR}/${BIN_NAME}"
    fi
fi

mkdir -p "$INSTALL_DIR"
TMP_FILE="$(mktemp "${INSTALL_DIR}/.${BIN_NAME}.XXXXXX")"

if [ -n "$LOCAL_SRC" ]; then
    cp "$LOCAL_SRC" "$TMP_FILE"
else
    if command -v curl >/dev/null 2>&1; then
        curl -fsSL "$RAW_URL" -o "$TMP_FILE"
    elif command -v wget >/dev/null 2>&1; then
        wget -qO "$TMP_FILE" "$RAW_URL"
    else
        msg '错误: 需要 curl 或 wget 来下载 %s\n' 'Error: curl or wget is required to download %s\n' "$SRC_NAME" >&2
        exit 1
    fi
fi

FIRST_LINE="$(head -n 1 "$TMP_FILE" | tr -d '\r' || true)"
if [ "$FIRST_LINE" != "#!/usr/bin/env python3" ]; then
    msg '错误: 源文件格式不正确，请检查 SSHLIST_RAW_URL (%s)\n' 'Error: invalid source file format, check SSHLIST_RAW_URL (%s)\n' "$RAW_URL" >&2
    exit 1
fi

chmod 755 "$TMP_FILE"
mv -f "$TMP_FILE" "$TARGET_PATH"
TMP_FILE=""

IN_PATH=0
PATH_UPDATED=""
EXPORT_LINE="export PATH=\"${INSTALL_DIR}:\$PATH\""
case ":${PATH}:" in
    *":${INSTALL_DIR}:"*)
        IN_PATH=1
        ;;
    *)
        RC_FILE=""
        SHELL_NAME="$(basename "${SHELL:-}")"
        if [ "$SHELL_NAME" = "fish" ]; then
            RC_FILE="${XDG_CONFIG_HOME:-$HOME/.config}/fish/config.fish"
            EXPORT_LINE="fish_add_path -g \"${INSTALL_DIR}\""
        elif [ "$SHELL_NAME" = "zsh" ] || { [ "$OS_NAME" = "Darwin" ] && [ -z "$SHELL_NAME" ]; }; then
            RC_FILE="$HOME/.zshrc"
        elif [ "$SHELL_NAME" = "bash" ]; then
            if [ "$OS_NAME" = "Darwin" ]; then
                RC_FILE="$HOME/.bash_profile"
            else
                RC_FILE="$HOME/.bashrc"
            fi
        elif [ -f "$HOME/.zshrc" ]; then
            RC_FILE="$HOME/.zshrc"
        elif [ -f "$HOME/.bashrc" ]; then
            RC_FILE="$HOME/.bashrc"
        else
            RC_FILE="$HOME/.profile"
        fi
        mkdir -p "$(dirname "$RC_FILE")" 2>/dev/null || true
        if [ ! -f "$RC_FILE" ] || ! grep -Fq "$EXPORT_LINE" "$RC_FILE"; then
            if { printf '\n%s\n' "$EXPORT_LINE" >> "$RC_FILE"; } 2>/dev/null; then
                PATH_UPDATED="$RC_FILE"
            fi
        fi
        ;;
esac

msg 'sshlist 已安装至 %s\n' 'Installed sshlist to %s\n' "$TARGET_PATH"
if [ -n "$PATH_UPDATED" ]; then
    msg '已将 %s 添加到 %s，请执行: source %s\n' 'Added %s to %s. Run: source %s\n' "$INSTALL_DIR" "$PATH_UPDATED" "$PATH_UPDATED"
elif [ "$IN_PATH" -eq 0 ]; then
    msg '请将以下内容添加到你的 shell 配置文件中:\n  %s\n' 'Add the following line to your shell config:\n  %s\n' "$EXPORT_LINE"
else
    msg '直接输入 sshlist 即可启动\n' 'Run sshlist to launch\n'
fi
