# Semaphore UI for Ansible

[Semaphore](https://semaphoreui.com) provides a web UI, scheduling, RBAC and run history on top of the playbooks in `ansible/`.

## Deploy

```bash
cd ansible
ansible-galaxy collection install -r requirements.yml
# secrets: vault_semaphore_db_password, vault_semaphore_admin_password,
#          vault_semaphore_access_key_encryption (head -c32 /dev/urandom | base64)
ansible-playbook -i inventory/customers/<name>.yml playbooks/deploy_semaphore.yml --ask-vault-pass
```

UI: `http://<host>:3001` (put it behind a TLS reverse proxy for production).

## Project setup in Semaphore

1. **Key Store**: SSH key for Linux hosts, login/password for Windows (WinRM), and a Vault password.
2. **Repository**: this repository (`https://github.com/almooost/monitoring-stack`), branch `main`.
3. **Inventory**: file inventory pointing at `ansible/inventory/customers/<name>.yml`, or a static one built in the UI.
4. **Environment**: extra vars / secrets (`vault_proxmox_api_token_id`, `vault_proxmox_api_token_secret`, `vault_windows_password`, ...).
5. **Task templates** (playbook path relative to repo root):

| Template | Playbook | Survey variables |
|---|---|---|
| Deploy monitoring stack | `ansible/playbooks/deploy_monitoring_stack.yml` | – |
| Update targets / rules | `ansible/playbooks/update_prometheus_config.yml` | – |
| Health check (schedule it) | `ansible/playbooks/health_check.yml` | – |
| Proxmox snapshot | `ansible/playbooks/proxmox_snapshot.yml` | `snapshot_action` (create/rollback/remove), `snapshot_name`, `snapshot_vmids` |
| Debian setup | `ansible/playbooks/debian_setup.yml` | – |
| Windows updates | `ansible/playbooks/windows_updates.yml` | `win_update_reboot`, `win_update_serial` |

Semaphore installs the collections listed in `ansible/requirements.yml` automatically when the file is at `requirements.yml` in the playbook directory or repo root; if your version does not, add a copy at the repo root.
