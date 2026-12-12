# Changelog

All notable changes to this project will be documented in this file.

The format is based on [Keep a Changelog](https://keepachangelog.com/en/1.0.0/),
and this project adheres to [Semantic Versioning](https://semver.org/spec/v2.0.0.html).

## [Unreleased]

### Added
- Semaphore UI role and playbook (`deploy_semaphore.yml`)
- Read-only Proxmox backup/snapshot, Debian/Ubuntu and Windows health checks
- IF-MIB target profiles for Cisco, Aruba, MikroTik and Fortigate devices
- A provisioned Grafana dashboard for browsing local Prometheus metrics
- `requirements.yml` for required Ansible collections
- Missing Jinja2 templates for Prometheus, targets, alert rules, Alertmanager, Grafana, SNMP, Blackbox and vmagent

### Changed
- Container images pinned to specific versions instead of `:latest`
- Roles use fully qualified module names, dict-style `env` and `no_log` for secrets
- Prometheus reloads via the lifecycle API instead of a container restart
- Monitoring playbooks target the `monitoring_stack` group
- Health check now fails when a service is down

### Removed
- Unused docker-compose package and template task

## [1.0.0] - 2024-06-17

### Added
- Initial release
- Ansible playbooks for monitoring stack deployment
- Docker Compose configurations for customer sites
- Prometheus configuration templates
- SNMP, Blackbox, and Node exporter setups
- Alertmanager integration
- vmagent for centralized alert forwarding
- Grafana provisioning
- Documentation and examples
- Support for Proxmox, VMware ESXi, HP/Cisco switches, Fortigate/SonicWall firewalls
