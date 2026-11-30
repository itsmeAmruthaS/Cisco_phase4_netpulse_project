import json
import os
import socket
import subprocess
import sys
import tempfile
import time
import unittest
from pathlib import Path
from urllib.error import HTTPError, URLError
from urllib.request import Request, urlopen

BACKEND_DIR = Path(__file__).resolve().parents[1]


class DeviceAPITest(unittest.TestCase):
    def setUp(self):
        self.directory = tempfile.TemporaryDirectory()
        with socket.socket() as sock:
            sock.bind(("127.0.0.1", 0))
            self.port = sock.getsockname()[1]
        self.process = None
        self.start_server()

    def tearDown(self):
        self.stop_server()
        self.directory.cleanup()

    def start_server(self):
        env = os.environ.copy()
        env["NETPULSE_DB_PATH"] = str(Path(self.directory.name) / "devices.sqlite3")
        self.process = subprocess.Popen(
            [sys.executable, "-m", "uvicorn", "app.main:app", "--host", "127.0.0.1", "--port", str(self.port)],
            cwd=BACKEND_DIR,
            env=env,
            stdout=subprocess.DEVNULL,
            stderr=subprocess.DEVNULL,
        )
        for _ in range(100):
            if self.process.poll() is not None:
                self.fail("Backend server exited during startup")
            try:
                self.request("/health")
                return
            except URLError:
                time.sleep(0.05)
        self.fail("Backend server did not start")

    def stop_server(self):
        if self.process is not None:
            self.process.terminate()
            self.process.wait(timeout=10)
            self.process = None

    def request(self, path, body=None):
        data = json.dumps(body).encode() if body is not None else None
        request = Request(
            f"http://127.0.0.1:{self.port}{path}",
            data=data,
            headers={"Content-Type": "application/json"},
        )
        try:
            with urlopen(request, timeout=5) as response:
                return response.status, json.load(response)
        except HTTPError as error:
            return error.code, json.load(error)

    def test_registration_validation_duplicates_and_persistence(self):
        self.assertEqual(self.request("/devices"), (200, []))
        code, device = self.request("/devices", {"name": " Router ", "ip_address": "192.168.1.1"})
        self.assertEqual(code, 201)
        self.assertEqual(device, {"id": 1, "name": "Router", "ip_address": "192.168.1.1"})
        self.assertEqual(self.request("/devices")[1], [device])
        self.assertEqual(self.request("/devices", {"name": "Other", "ip_address": "192.168.1.1"})[0], 409)
        self.assertEqual(self.request("/devices", {"name": "Bad", "ip_address": "invalid"})[0], 422)
        self.assertEqual(self.request("/devices", {"name": "  ", "ip_address": "192.168.1.2"})[0], 422)
        code, ipv6 = self.request("/devices", {"name": "IPv6", "ip_address": "2001:0db8::1"})
        self.assertEqual(code, 201)
        self.assertEqual(ipv6["ip_address"], "2001:db8::1")
        self.assertEqual(self.request("/devices", {"name": "Duplicate", "ip_address": "2001:db8::1"})[0], 409)
        self.stop_server()
        self.start_server()
        self.assertEqual(self.request("/devices")[1], [device, ipv6])


if __name__ == "__main__":
    unittest.main()
