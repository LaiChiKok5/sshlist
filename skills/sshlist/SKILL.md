---
name: sshlist
description: >-
  管理本机 SSH 服务器清单（~/.ssh/config 与 sshlist 备注、最近连接状态）并通过 OpenSSH 执行远程服务器巡检、命令执行、文件传输与日常运维。当用户要求查看、添加、修改、删除 SSH 服务器配置或备注，或根据服务器别名、IP、用途备注连接远程服务器做状态巡检、日志排查与部署运维时使用。
---

# sshlist 服务器管理技能

使用本技能目录下的辅助脚本 [sshlist_ctl.py](./scripts/sshlist_ctl.py)（调用方式：`python3 <skill_dir>/scripts/sshlist_ctl.py <子命令> ...`）统一管理 `~/.ssh/config` 与远程运维操作。该脚本与终端 `sshlist` TUI 共享同一份 `~/.ssh/config`、`# desc:` 备注格式、自动备份目录和 `~/.config/sshlist/state.json` 最近连接记录。

## 1. 查找与确认目标服务器

执行任何配置修改或远程操作前，先定位目标别名：

- 列出全部服务器：`python3 <skill_dir>/scripts/sshlist_ctl.py list --json`
- 按别名、IP、用户或备注筛选：`python3 <skill_dir>/scripts/sshlist_ctl.py list -q "<关键词>" --json`
- 核对生效连接参数（含 `HostName`、`User`、`Port`、`ProxyJump`、`IdentityFile`）：`python3 <skill_dir>/scripts/sshlist_ctl.py get "<别名或关键词>" --json`

若根据用途或备注匹配到多台服务器，先列出候选项请用户确认具体别名，再继续执行。

## 2. 管理服务器清单（增 / 改 / 删）

优先通过 `sshlist_ctl.py` 维护 `~/.ssh/config`，避免手改破坏 `Include`、`Host *`、`Match`、`ProxyJump` 等已有配置。所有写操作会自动备份至 `~/.config/sshlist/backups/` 并保持 `0600` 权限。

- **添加服务器**：
  ```bash
  python3 <skill_dir>/scripts/sshlist_ctl.py add \
    --alias "<别名>" \
    --hostname "<IP或域名>" \
    --user "<用户>" \
    --port "<端口>" \
    --identity-file "<密钥路径>" \
    --desc "<备注说明>" \
    --json
  ```
  `--user`、`--port`（默认 `22`）、`--identity-file`、`--desc` 均为可选。

- **修改服务器**（仅传需变更的字段，其余字段与未托管指令自动保留）：
  ```bash
  python3 <skill_dir>/scripts/sshlist_ctl.py update "<原别名>" \
    [--new-alias "<新别名>"] \
    [--hostname "<地址>"] \
    [--user "<用户>" | --clear-user] \
    [--port "<端口>"] \
    [--identity-file "<路径>" | --clear-identity-file] \
    [--desc "<备注>" | --clear-desc] \
    --json
  ```
  若目标条目来自 `Include` 子文件（`editable: false`），先向用户确认，再附加 `--config "<source路径>"` 针对该子文件修改。

- **删除服务器**：
  必须先向用户确认要删除的别名与目标地址，确认后执行：
  ```bash
  python3 <skill_dir>/scripts/sshlist_ctl.py remove "<别名>" --json
  ```

## 3. 远程巡检与运维

- **一键只读巡检**（采集主机名、系统内核、负载、CPU/内存/磁盘、Docker 容器及异常 systemd 服务，并自动记录最近连接时间）：
  ```bash
  python3 <skill_dir>/scripts/sshlist_ctl.py inspect "<别名>"
  ```
  需要结构化解析时可加 `--json`。

- **非交互执行远程命令**（默认启用 `-T -o BatchMode=yes -o ConnectTimeout=10`）：
  ```bash
  python3 <skill_dir>/scripts/sshlist_ctl.py exec [--timeout 30] [--json] "<别名>" -- "<远程命令>"
  ```

- **文件传输与端口检查**：
  沿用已确认的 `<别名>` 执行 `scp` / `rsync -e ssh`，传输或改动前先确认远端目标路径；检查端口转发时优先核对 `get "<别名>" --json` 与远端/本地端口监听状态。

## 4. 安全边界与异常处理

- **严禁读取或输出私钥内容**：禁止查看 `~/.ssh/id_*`、`*.pem` 等私钥文件，仅允许传递或配置 `IdentityFile` 路径，由 OpenSSH 自动加载凭据。
- **高危操作二次确认**：执行删除服务器配置、远程删文件、重启主机/核心服务、修改防火墙或 `sshd_config` 前，必须先说明目标主机与影响范围并获得用户确认。
- **认证与主机校验失败**：若 `exec` / `inspect` 返回退出码 `255`（如首次主机指纹未确认、需交互输入密码或密钥口令），禁止关闭 `StrictHostKeyChecking`，应直接提示用户在终端运行 `sshlist` 选择该机器完成首次交互登录。
- **沙箱网络限制**：若本地沙箱阻止外连，仅对实际发起 SSH/SCP 连接的单条命令请求脱离沙箱执行，本地配置查询与文件准备仍在沙箱内完成。
