import json
import os
from http.server import BaseHTTPRequestHandler, ThreadingHTTPServer
from pathlib import Path
import subprocess
import tempfile
import threading
import time
import unittest


ROOT = Path(__file__).resolve().parents[1]


class ProxmoxHealthTest(unittest.TestCase):
    def run_check(self, tasks, snapshots, guests=None):
        requests = []

        class Handler(BaseHTTPRequestHandler):
            def do_GET(self):
                requests.append(self.path)
                data = tasks if "/tasks?" in self.path else snapshots
                body = json.dumps({"data": data}).encode()
                self.send_response(200)
                self.send_header("Content-Type", "application/json")
                self.send_header("Content-Length", str(len(body)))
                self.end_headers()
                self.wfile.write(body)

            def log_message(self, *args):
                pass

        server = ThreadingHTTPServer(("127.0.0.1", 0), Handler)
        thread = threading.Thread(target=server.serve_forever)
        thread.start()
        try:
            inventory = {
                "all": {
                    "children": {
                        "proxmox_hosts": {
                            "hosts": {
                                "pve1": {
                                    "proxmox_api_url": f"http://127.0.0.1:{server.server_port}/api2/json",
                                    "proxmox_check_guests": guests if guests is not None else [{"type": "qemu", "vmid": 101}],
                                    "vault_proxmox_api_user": "test@pve",
                                    "vault_proxmox_api_token_id": "test",
                                    "vault_proxmox_api_token_secret": "test",
                                }
                            }
                        }
                    }
                }
            }
            with tempfile.TemporaryDirectory() as tmp:
                path = Path(tmp) / "inventory.json"
                path.write_text(json.dumps(inventory))
                result = subprocess.run(
                    ["ansible-playbook", "-i", str(path), "playbooks/proxmox_health.yml"],
                    cwd=ROOT / "ansible",
                    env={**os.environ, "ANSIBLE_NOCOLOR": "1"},
                    capture_output=True,
                    text=True,
                    timeout=60,
                )
            return result, requests
        finally:
            server.shutdown()
            thread.join()
            server.server_close()

    def test_recent_backup_and_snapshot(self):
        now = int(time.time())
        result, requests = self.run_check(
            [{"status": "OK", "endtime": now}],
            [{"name": "current"}, {"name": "snapshot1", "snaptime": now}],
        )
        self.assertEqual(result.returncode, 0, result.stdout + result.stderr)
        self.assertEqual(len(requests), 2)
        self.assertIn("/qemu/101/snapshot", requests[1])

    def test_missing_failed_or_stale_backup_fails(self):
        for tasks in ([], [{"status": "ERROR", "endtime": int(time.time())}], [{"status": "RUNNING"}], [{"status": "OK", "endtime": 1}]):
            with self.subTest(tasks=tasks):
                result, _ = self.run_check(tasks, [])
                self.assertNotEqual(result.returncode, 0)
                self.assertIn("Latest vzdump task", result.stdout)

    def test_old_or_undated_snapshot_fails(self):
        for snapshot in ({"name": "old", "snaptime": 1}, {"name": "unknown"}):
            with self.subTest(snapshot=snapshot):
                result, _ = self.run_check(
                    [{"status": "OK", "endtime": int(time.time())}], [snapshot],
                    [{"type": "lxc", "vmid": 102}],
                )
                self.assertNotEqual(result.returncode, 0)
                self.assertIn("too old or has no creation time", result.stdout)

    def test_guest_selection_is_required_and_validated_before_api_access(self):
        for guests in ([], [{"type": "invalid", "vmid": 101}], [{"type": "qemu", "vmid": "bad"}]):
            with self.subTest(guests=guests):
                result, requests = self.run_check([], [], guests)
                self.assertNotEqual(result.returncode, 0)
                self.assertEqual(requests, [])


if __name__ == "__main__":
    unittest.main()
