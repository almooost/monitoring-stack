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
3. **Inventory**: provide the customer inventory in Semaphore or via a securely accessible inventory repository. The example under `ansible/inventory/examples/` shows the required groups; customer inventory files are gitignored.
4. **Environment**: extra vars / secrets (`vault_proxmox_api_token_id`, `vault_proxmox_api_token_secret`, `vault_windows_password`, ...).
5. **Task templates** (playbook path relative to repo root):

| Template | Playbook | Survey variables |
|---|---|---|
| Deploy monitoring stack | `ansible/playbooks/deploy_monitoring_stack.yml` | – |
| Update targets / rules | `ansible/playbooks/update_prometheus_config.yml` | – |
| Health check (schedule it) | `ansible/playbooks/health_check.yml` | – |
| Proxmox health | `ansible/playbooks/proxmox_health.yml` | `proxmox_backup_max_age_hours`, `proxmox_snapshot_max_age_days` |
| Debian / Ubuntu health | `ansible/playbooks/linux_health.yml` | `linux_min_free_memory_percent`, `linux_min_free_disk_percent` |
| Windows health | `ansible/playbooks/windows_health.yml` | `windows_min_free_memory_percent`, `windows_min_free_disk_percent` |

The pinned Semaphore image includes Ansible and `pywinrm`; ensure its
execution environment also has the collections in `ansible/requirements.yml`.
Its runner must be able to reach the Proxmox API and the SSH/WinRM hosts. See
the main README for checks, permissions, thresholds and limitations.
