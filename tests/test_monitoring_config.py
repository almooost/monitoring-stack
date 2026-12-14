import json
import os
from http.server import BaseHTTPRequestHandler, ThreadingHTTPServer
from pathlib import Path
import subprocess
import tempfile
import threading
import unittest

import yaml


ROOT = Path(__file__).resolve().parents[1]


class MonitoringConfigTest(unittest.TestCase):
    def test_hub_webhook_is_optional_and_preserves_local_notifications(self):
        for enabled in (False, True):
            with self.subTest(enabled=enabled), tempfile.TemporaryDirectory() as tmp:
                path = Path(tmp)
                variables = {
                    "alertmanager": {"resolve_timeout": "5m", "group_wait": "10s",
                                     "group_interval": "10s", "repeat_interval": "12h"},
                    "alertmanager_email_to": "ops@example.com",
                    "alertmanager_smtp_server": "smtp.example.com",
                }
                if enabled:
                    variables.update(hub_alert_webhook_url="https://hub.example.com/api/v1/alerts",
                                     hub_alert_webhook_username="alpha", hub_alert_webhook_password='a"password')
                (path / "vars.json").write_text(json.dumps(variables))
                (path / "render.yml").write_text(
                    "- hosts: all\n  gather_facts: false\n  tasks:\n"
                    "    - ansible.builtin.template:\n"
                    f"        src: {ROOT}/ansible/roles/alertmanager/templates/alertmanager.yml.j2\n"
                    f"        dest: {path}/alertmanager.yml\n"
                )
                result = subprocess.run(
                    ["ansible-playbook", "-i", "localhost,", "-c", "local", str(path / "render.yml"),
                     "-e", f"@{path / 'vars.json'}"],
                    capture_output=True, text=True, timeout=60,
                )
                self.assertEqual(result.returncode, 0, result.stdout + result.stderr)
                config = yaml.safe_load((path / "alertmanager.yml").read_text())
                receivers = {receiver["name"]: receiver for receiver in config["receivers"]}
                self.assertEqual(receivers["default"]["email_configs"][0]["to"], "ops@example.com")
                self.assertEqual("monitoring-hub" in receivers, enabled)
                if enabled:
                    webhook = receivers["monitoring-hub"]["webhook_configs"][0]
                    self.assertTrue(webhook["send_resolved"])
                    self.assertEqual(webhook["http_config"]["basic_auth"]["password"], 'a"password')
                    self.assertTrue(config["route"]["routes"][0]["continue"])
                    self.assertEqual(config["route"]["routes"][0]["repeat_interval"], "2m")

    def test_device_targets_render_and_match_scrape_jobs(self):
        with tempfile.TemporaryDirectory() as tmp:
            path = Path(tmp)
            for directory in ("targets", "rules"):
                (path / "prometheus" / directory).mkdir(parents=True)
            inventory = {
                "all": {
                    "hosts": {
                        "localhost": {
                            "ansible_connection": "local",
                            "volume_base_path": str(path),
                            "cisco_targets": [{"target": "192.0.2.1", "labels": {"site": 'rack "A"'}}],
                            "aruba_targets": [{"target": "192.0.2.2"}],
                            "mikrotik_targets": [{"target": "192.0.2.3"}],
                            "fortigate_targets": [{"target": "192.0.2.4"}],
                        }
                    }
                }
            }
            inventory_path = path / "inventory.json"
            inventory_path.write_text(json.dumps(inventory))
            playbook = path / "render.yml"
            playbook.write_text(
                "- hosts: all\n"
                "  gather_facts: false\n"
                f"  vars_files:\n    - {ROOT}/ansible/inventory/group_vars/all/monitoring_defaults.yml\n"
                f"    - {ROOT}/ansible/inventory/group_vars/all/network_config.yml\n"
                "  tasks:\n"
                f"    - ansible.builtin.include_role:\n        name: {ROOT}/ansible/roles/prometheus\n"
                "        tasks_from: config\n"
            )
            result = subprocess.run(
                ["ansible-playbook", "-i", str(inventory_path), str(playbook)],
                env={**os.environ, "ANSIBLE_NOCOLOR": "1"},
                capture_output=True,
                text=True,
                timeout=60,
            )
            self.assertEqual(result.returncode, 0, result.stdout + result.stderr)
            config = yaml.safe_load((path / "prometheus/prometheus.yml").read_text())
            jobs = {job["job_name"]: job for job in config["scrape_configs"]}
            for vendor in ("cisco", "aruba", "mikrotik", "fortigate"):
                with self.subTest(vendor=vendor):
                    target_file = path / f"prometheus/targets/{vendor}.yml"
                    self.assertEqual(len(yaml.safe_load(target_file.read_text())), 1)
                    job = jobs[f"snmp_{vendor}"]
                    self.assertIn(f"/etc/prometheus/targets/{vendor}.yml", job["file_sd_configs"][0]["files"])
                    self.assertEqual(job["params"]["module"], ["if_mib"])
            self.assertEqual(yaml.safe_load((path / "prometheus/targets/cisco.yml").read_text())[0]["labels"]["site"], 'rack "A"')

    def test_update_playbook_reloads_and_reports_reload_failure(self):
        for status in (200, 500):
            with self.subTest(status=status), tempfile.TemporaryDirectory() as tmp:
                calls = []

                class Handler(BaseHTTPRequestHandler):
                    def do_POST(self):
                        calls.append(self.path)
                        self.send_response(status)
                        self.end_headers()

                    def log_message(self, *args):
                        pass

                server = ThreadingHTTPServer(("127.0.0.1", 0), Handler)
                thread = threading.Thread(target=server.serve_forever)
                thread.start()
                try:
                    path = Path(tmp)
                    for directory in ("targets", "rules"):
                        (path / "prometheus" / directory).mkdir(parents=True)
                    inventory = {"all": {"children": {"monitoring_stack": {"hosts": {
                        "localhost": {
                            "ansible_connection": "local",
                            "volume_base_path": str(path),
                            "ports": {"prometheus": server.server_port},
                        }
                    }}}}}
                    inventory_path = path / "inventory.json"
                    inventory_path.write_text(json.dumps(inventory))
                    result = subprocess.run(
                        ["ansible-playbook", "-i", str(inventory_path),
                         "ansible/playbooks/update_prometheus_config.yml"],
                        cwd=ROOT, env={**os.environ, "ANSIBLE_NOCOLOR": "1"},
                        capture_output=True, text=True, timeout=60,
                    )
                    self.assertEqual(calls, ["/-/reload"], result.stdout + result.stderr)
                    if status == 200:
                        self.assertEqual(result.returncode, 0, result.stdout + result.stderr)
                    else:
                        self.assertNotEqual(result.returncode, 0)
                finally:
                    server.shutdown()
                    thread.join()
                    server.server_close()


if __name__ == "__main__":
    unittest.main()
