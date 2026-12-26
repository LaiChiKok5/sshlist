# sshlist

[English](./README.md) | 简体中文

轻量级 SSH 服务器与密钥终端管理小工具，附带配套 skill。基于 Python 标准库，读写 `~/.ssh/config` 与 `~/.ssh/keys/`，支持 Linux 和 macOS（Python >= 3.7）。

![sshlist demo](./assets/demo.gif)

## 安装

```bash
curl -fsSL https://raw.githubusercontent.com/LaiChiKok5/sshlist/main/install.sh | bash
```

## 使用

```bash
sshlist                          # 启动 TUI（Shift+K 管理密钥，Ctrl+O 弹窗选密钥）
sshlist key list                 # 列出本地 SSH 密钥
sshlist key gen <name>           # 在 ~/.ssh/keys/ 生成 ed25519 密钥
sshlist key import <name>        # 从剪贴板 / 粘贴导入私钥（支持 --from <文件>）
sshlist key delete <name>        # 删除密钥
```

## Agent Skill

直接导入即可
