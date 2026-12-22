#!/usr/bin/env python3

import argparse
import json
import time
import uuid
from datetime import datetime, timezone
from http.server import BaseHTTPRequestHandler, ThreadingHTTPServer

VERSION = "1.0.0"
SERVICE = "FirewallDR-DMZ-HTTP"
INSTANCE_ID = str(uuid.uuid4())
START_TIME = time.monotonic()


def utc_now():
    return datetime.now(timezone.utc).isoformat()


class LabHTTPServer(ThreadingHTTPServer):

    daemon_threads = True

    def get_request(self):
        connection, address = super().get_request()
        connection.settimeout(5)
        return connection, address


class FirewallDRHandler(BaseHTTPRequestHandler):

    server_version = "FirewallDR/1.0"
    sys_version = ""

    def send_payload(self, status, payload, content_type):
        self.send_response(status)
        self.send_header("Content-Type", content_type)
        self.send_header("Content-Length", str(len(payload)))
        self.send_header("Cache-Control", "no-store")
        self.send_header("X-Content-Type-Options", "nosniff")
        self.end_headers()
        self.wfile.write(payload)

    def send_json(self, status, data):
        payload = json.dumps(data).encode("utf-8")
        self.send_payload(
            status,
            payload,
            "application/json; charset=utf-8"
        )

    def do_GET(self):
        started = time.perf_counter()

        try:
            if self.path == "/health":
                self.send_json(200, {
                    "status": "healthy",
                    "service": SERVICE,
                    "timestamp_utc": utc_now()
                })

            elif self.path == "/api/status":
                self.send_json(200, {
                    "status": "running",
                    "service": SERVICE,
                    "version": VERSION,
                    "instance_id": INSTANCE_ID,
                    "uptime_seconds": round(
                        time.monotonic() - START_TIME, 3
                    ),
                    "timestamp_utc": utc_now()
                })

            elif self.path == "/":
                page = """<!DOCTYPE html>
<html lang="en">
<head>
<meta charset="UTF-8">
<title>FirewallDR Lab</title>
<style>
body {
    background: #0f172a;
    color: #e2e8f0;
    font-family: Arial, sans-serif;
    margin: 60px auto;
    max-width: 750px;
    padding: 24px;
}
.card {
    background: #1e293b;
    padding: 32px;
    border-radius: 12px;
}
.status { color: #4ade80; }
a { color: #60a5fa; }
</style>
</head>
<body>
<div class="card">
<h1>FirewallDR Lab</h1>
<h2>DMZ HTTP Test Server</h2>
<p class="status">SERVICE ONLINE</p>
<p>Firewall Backup and Disaster Recovery Laboratory</p>
<p><a href="/health">Health Check</a></p>
<p><a href="/api/status">Service Status API</a></p>
</div>
</body>
</html>"""

                self.send_payload(
                    200,
                    page.encode("utf-8"),
                    "text/html; charset=utf-8"
                )

            else:
                self.send_json(404, {
                    "status": "error",
                    "message": "Endpoint not found"
                })

        finally:
            duration = (
                time.perf_counter() - started
            ) * 1000

            print(json.dumps({
                "event": "request_finished",
                "client_ip": self.client_address[0],
                "duration_ms": round(duration, 3),
                "timestamp_utc": utc_now()
            }), flush=True)

    def log_message(self, format, *args):
        print(json.dumps({
            "event": "http_log",
            "client_ip": self.client_address[0],
            "message": format % args,
            "timestamp_utc": utc_now()
        }), flush=True)


def main():
    parser = argparse.ArgumentParser()
    parser.add_argument("--bind", default="192.168.20.10")
    parser.add_argument("--port", type=int, default=80)
    args = parser.parse_args()

    with LabHTTPServer(
        (args.bind, args.port),
        FirewallDRHandler
    ) as server:

        print(json.dumps({
            "event": "server_started",
            "service": SERVICE,
            "version": VERSION,
            "instance_id": INSTANCE_ID,
            "bind": args.bind,
            "port": args.port,
            "timestamp_utc": utc_now()
        }), flush=True)

        server.serve_forever()


if __name__ == "__main__":
    main()
