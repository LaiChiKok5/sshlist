# sshlist

English | [简体中文](./README.zh-CN.md)

A lightweight terminal TUI manager for `~/.ssh/config` and SSH keys, with a companion Agent Skill. Zero external dependencies, powered by the Python standard library. Supports Linux and macOS (Python >= 3.7).

![sshlist demo](./assets/demo-en.gif)

## Install

```bash
curl -fsSL https://raw.githubusercontent.com/LaiChiKok5/sshlist/main/install.sh | bash
```

## Usage

```bash
sshlist                          # Launch TUI (Shift+K for keys, Ctrl+O to pick key)
sshlist key list                 # List local SSH keys
sshlist key gen <name>           # Generate an ed25519 keypair in ~/.ssh/keys/
sshlist key import <name>        # Import private key from clipboard / stdin (--from <file>)
sshlist key delete <name>        # Delete a key
```

## Agent Skill

Import directly from this repository (`skills/sshlist/`).
