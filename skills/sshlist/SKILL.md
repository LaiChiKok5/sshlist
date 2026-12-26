---
name: sshlist
description: >-
  Manage local SSH host configs (~/.ssh/config, sshlist descriptions, SSH keys in ~/.ssh/keys, and recent connection state) and run remote server inspection, command execution, file transfer, and routine operations over OpenSSH. Use when the user asks to list, add, update, or remove SSH hosts, descriptions, or SSH keys, or to inspect, troubleshoot, or operate on a remote server by alias, IP, or description.
---

# sshlist Server Management Skill

Use the bundled helper script [sshlist_ctl.py](./scripts/sshlist_ctl.py) (`python3 <skill_dir>/scripts/sshlist_ctl.py <subcommand> ...`) to manage `~/.ssh/config` and perform remote operations. It shares the same `~/.ssh/config`, `# desc:` description format, automatic backup directory, and `~/.config/sshlist/state.json` recent-connection state with the `sshlist` terminal TUI.

## 1. Locate and Confirm Target Hosts

Before modifying configs or running remote commands, resolve the target alias:

- List all hosts: `python3 <skill_dir>/scripts/sshlist_ctl.py list --json`
- Filter by alias, IP, user, or description: `python3 <skill_dir>/scripts/sshlist_ctl.py list -q "<keyword>" --json`
- Check effective SSH parameters (`HostName`, `User`, `Port`, `ProxyJump`, `IdentityFile`): `python3 <skill_dir>/scripts/sshlist_ctl.py get "<alias_or_keyword>" --json`

If multiple hosts match a description or keyword, list the candidates and ask the user to confirm the exact alias before proceeding.

## 2. Manage Host Inventory (Add / Update / Remove)

Prefer `sshlist_ctl.py` for editing `~/.ssh/config` so existing `Include`, `Host *`, `Match`, and `ProxyJump` directives are preserved. Every write automatically creates a backup under `~/.config/sshlist/backups/` and preserves `0600` permissions.

- **Add a host**:
  ```bash
  python3 <skill_dir>/scripts/sshlist_ctl.py add \
    --alias "<alias>" \
    --hostname "<ip_or_domain>" \
    --user "<user>" \
    --port "<port>" \
    --identity-file "<key_path>" \
    --desc "<description>" \
    --json
  ```
  `--user`, `--port` (default `22`), `--identity-file`, and `--desc` are optional.

- **Update a host** (pass only changed fields; other fields and unmanaged directives are preserved):
  ```bash
  python3 <skill_dir>/scripts/sshlist_ctl.py update "<alias>" \
    [--new-alias "<new_alias>"] \
    [--hostname "<host>"] \
    [--user "<user>" | --clear-user] \
    [--port "<port>"] \
    [--identity-file "<path>" | --clear-identity-file] \
    [--desc "<description>" | --clear-desc] \
    --json
  ```
  If the entry comes from an `Include` file (`editable: false`), confirm with the user first and pass `--config "<source_path>"`.

- **Remove a host**:
  Always confirm the alias and target address with the user first, then run:
  ```bash
  python3 <skill_dir>/scripts/sshlist_ctl.py remove "<alias>" --json
  ```

## 3. Manage SSH Keys (List / Generate / Import / Remove)

Keys are stored by default under `~/.ssh/keys/` (`0700` directory, `0600` private key, `0644` `.pub`). Never ask the user to paste private key contents into chat, and never read or output private key files.

- **List local keys** (paths, permissions, key types, fingerprints, and referencing host aliases):
  ```bash
  python3 <skill_dir>/scripts/sshlist_ctl.py keys --json
  ```

- **Generate a new `ed25519` keypair** (returns path, fingerprint, and public key only):
  ```bash
  python3 <skill_dir>/scripts/sshlist_ctl.py keygen --name "<key_name>" [--comment "<comment>"] --json
  ```

- **Import a local private key file** (validates with `ssh-keygen`, writes `0600` copy to `~/.ssh/keys/<key_name>`, and derives `.pub` without printing private key contents):
  ```bash
  python3 <skill_dir>/scripts/sshlist_ctl.py key-import --name "<key_name>" --from "<local_file_path>" --json
  ```
  If the user only copied the private key to their clipboard, instruct them to run `sshlist key import <key_name>` in their local terminal (reads clipboard or stdin directly without exposing the key in chat), then bind `~/.ssh/keys/<key_name>` with `add` / `update --identity-file`.

- **Remove a key**:
  First confirm with the user and check `used_by` via `keys --json` to ensure no other host relies on it, then run:
  ```bash
  python3 <skill_dir>/scripts/sshlist_ctl.py key-remove "<key_name>" --json
  ```

## 4. Remote Inspection and Operations

- **Read-only health inspection** (collects hostname, OS, kernel, uptime/load, CPU/memory/disk, Docker containers, and failed systemd units, and records recent usage):
  ```bash
  python3 <skill_dir>/scripts/sshlist_ctl.py inspect "<alias>"
  ```
  Add `--json` for structured output.

- **Non-interactive remote command execution** (uses `-T -o BatchMode=yes -o ConnectTimeout=10`):
  ```bash
  python3 <skill_dir>/scripts/sshlist_ctl.py exec [--timeout 30] [--json] "<alias>" -- "<remote_command>"
  ```

- **File transfer and port checks**:
  Use the confirmed `<alias>` with `scp` or `rsync -e ssh`, confirming the remote target path before writing; for port forwarding checks, inspect `get "<alias>" --json` and active local/remote listeners first.

## 5. Safety Boundaries and Error Handling

- **Never read or output private key contents**: Do not inspect `~/.ssh/id_*`, `*.pem`, or other private key files. Only pass or configure `IdentityFile` paths and let OpenSSH load credentials directly.
- **Require confirmation for high-risk actions**: Before deleting host configs or SSH keys, removing remote files, rebooting hosts or core services, or modifying firewall rules / `sshd_config`, explain the target host and impact and wait for user confirmation.
- **Auth and host-key verification failures**: If `exec` or `inspect` exits with code `255` (e.g., unknown host fingerprint, interactive password, or key passphrase required), never disable `StrictHostKeyChecking`; ask the user to run `sshlist` in their terminal to complete interactive login first.
- **Sandbox network restrictions**: If the local sandbox blocks outbound connections, elevate only the single SSH/SCP command that requires network access; keep local config lookups and preparation inside the sandbox.
