# Distributed Customer Monitoring Stack

Ansible deploys Prometheus, Alertmanager, exporters, Grafana and vmagent at a
customer site. Semaphore provides a web UI for running the playbooks. Metrics
are stored locally; vmagent is configured to federate alert series and a
Prometheus `up` heartbeat to a remote-write endpoint.

## Getting started

The control node needs Python, Ansible, the collections in
`ansible/requirements.yml`, and `pywinrm` for Windows checks. The monitoring
and Semaphore hosts need Debian and Docker-compatible access; the deployment
role installs Docker. Configure firewall rules and TLS for exposed services.

```bash
cd ansible
ansible-galaxy collection install -r requirements.yml
cp inventory/examples/customer_example.yml inventory/customers/customer_a.yml
# Edit the inventory and supply the vault_* variables with Ansible Vault.
ansible-playbook -i inventory/customers/customer_a.yml playbooks/deploy_monitoring_stack.yml --ask-vault-pass
ansible-playbook -i inventory/customers/customer_a.yml playbooks/deploy_semaphore.yml --ask-vault-pass
```

See [Semaphore setup](semaphore/README.md) for UI and credentials. Default
images and ports are in `ansible/inventory/group_vars/all/`; pin and upgrade
the images deliberately. Grafana's initial password must be overridden with
`vault_grafana_admin_password`. Configure an Alertmanager receiver before
relying on notifications; federation of alert metrics is not itself an alert
notification service.

### Forward alerts and annotations to the hub

After the hub has a distinct customer credential and username mapping, set
`hub_alert_webhook_url` to `https://<hub>/api/v1/alerts` and configure
`hub_alert_webhook_username` and `hub_alert_webhook_password` from Vault.
The inventory example shows the variables. Redeploy Alertmanager; the optional
webhook forwards firing and resolved alerts with annotations alongside the
existing local notification route. Customer Alertmanager silences and
inhibitions apply before forwarding. Use a certificate trusted by the
customer host and test delivery and resolution end-to-end.

The webhook retries failures but does not provide durable delivery during a
long outage. Treat alert annotations as potentially sensitive. The hub's
separate metrics receiver still accepts sender-controlled customer labels;
customer credentials do not provide full tenant isolation.

## Monitoring targets

The example inventory defines separate `cisco_targets`, `aruba_targets`,
`mikrotik_targets`, and `fortigate_targets` lists. Each entry has a `target`
(address, optionally with port) and optional `labels`. These profiles use the
SNMP exporter's bundled **if_mib** module and configured SNMPv3 credentials
for generic interface traffic, status and errors. Enable the appropriate
read-only SNMPv3 access on each device. Vendor-specific hardware, CPU or VPN
metrics are not included; use a compatible SNMP exporter module and configure
`snmp_exporter_modules` per job if those metrics are needed.

The `network_targets` profile remains available for other SNMP devices.
Install and expose node_exporter on Debian/Ubuntu targets in
`linux_vm_targets` and windows_exporter on Windows targets in
`windows_vm_targets`. The provided Linux and Windows alert rules require those
exporters and their relevant collectors. `blackbox_http_targets` supplies HTTP
probe targets.

Grafana provisions **Local monitoring**, backed by local Prometheus. Select a
job, instance and metric to browse any scraped metric; the dashboard also
shows target availability and interface traffic. It displays the selected
metric's raw values, not calculated rates; use Grafana Explore for custom
PromQL. Grafana is available at port 3000 by default.

## Read-only checks

| Playbook | Inventory group | Behavior |
|---|---|---|
| `health_check.yml` | `monitoring_stack` | Checks local monitoring containers and health endpoints. |
| `proxmox_health.yml` | `proxmox_hosts` | Checks the latest node `vzdump` task and lists/checks the age of explicitly configured guest snapshots. |
| `linux_health.yml` | `debian:ubuntu` | Checks available memory and mounted filesystem space, and reports uptime. |
| `windows_health.yml` | `windows` | Checks available memory and fixed disk space, and reports uptime via WinRM. |

These are on-demand Ansible checks, not Prometheus exporters. Schedule them in
Semaphore and monitor task failures if regular checks are required.

For Proxmox, set `proxmox_node_name` to the actual node name and define
`proxmox_check_guests` as a nonempty list of `{type: qemu|lxc, vmid: <id>}` on
each node. Provide `vault_proxmox_api_user` (including realm),
`vault_proxmox_api_token_id`, and `vault_proxmox_api_token_secret` for a
read-only API token with permission to view node tasks and each guest's
snapshots. Install a trusted API certificate; validation defaults to enabled.
The latest `vzdump` task must be `OK` and no older than
`proxmox_backup_max_age_hours` (default 48). This is a **node task** check,
not per-guest backup verification, backup restore verification, or a Proxmox
Backup Server datastore check. Missing, running, failed or stale latest tasks
fail the check. Snapshot lists may be empty; existing snapshots older than
`proxmox_snapshot_max_age_days` (default 7), or without a creation time, fail
the check. Thresholds can be overridden in inventory.

The Linux and Windows memory thresholds default to 5% available and disk
thresholds to 10% free. Override `linux_min_free_memory_percent`,
`linux_min_free_disk_percent`, `windows_min_free_memory_percent`, or
`windows_min_free_disk_percent` in inventory. Linux hosts use SSH; Windows
hosts require WinRM, a valid HTTPS certificate, and a user authorized to read
CIM information. Configure credentials through Vault or Semaphore's key
store. See `ansible/inventory/examples/customer_example.yml`.

## License

MIT; see [LICENSE](LICENSE). See [CHANGELOG.md](CHANGELOG.md) for changes.
