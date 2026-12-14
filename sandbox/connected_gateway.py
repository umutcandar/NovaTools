"""Loopback gateway for a private NovaTools staging instance."""

import hmac
from http.server import BaseHTTPRequestHandler, ThreadingHTTPServer
import json
import os
import re
import selectors
import shutil
import subprocess
import tempfile
from threading import BoundedSemaphore
import time
import uuid

try:
    from .connected_job import MAX_INPUT, MAX_OUTPUT, OPTIONS, ROUTE
except ImportError:
    from connected_job import MAX_INPUT, MAX_OUTPUT, OPTIONS, ROUTE


TOKEN = re.compile(r"[A-Za-z0-9_-]{43,128}")
IMAGE_ID = re.compile(r"sha256:[0-9a-f]{64}")
MIME = re.compile(r"[A-Za-z0-9.+-]+/[A-Za-z0-9.+-]+(?:; ?charset=[A-Za-z0-9-]+)?")
ATTACHMENT = re.compile(r"attachment; filename\*=UTF-8''[A-Za-z0-9_.~%+-]+")
TIMEOUT = 125


def run_job(docker, image, source):
    name = f"nova-conversion-{uuid.uuid4().hex}"
    command = [
        docker, "run", "--rm", "--pull=never", "--name", name, "--network=none",
        "--read-only", "--cap-drop=ALL", "--security-opt=no-new-privileges:true",
        "--pids-limit=64", "--memory=2304m", "--memory-swap=2304m", "--cpus=2",
        "--user", "65532:65532", "--log-driver=none",
        "--tmpfs", "/tmp:rw,noexec,nosuid,nodev,size=512m,mode=1777",
        "--interactive", image,
    ]
    with subprocess.Popen(command, stdin=source, stdout=subprocess.PIPE, stderr=subprocess.DEVNULL) as process:
        deadline = time.monotonic() + TIMEOUT
        output = bytearray()
        try:
            with selectors.DefaultSelector() as selector:
                selector.register(process.stdout, selectors.EVENT_READ)
                while selector.select(max(0, deadline - time.monotonic())):
                    chunk = os.read(process.stdout.fileno(), 64 * 1024)
                    if not chunk:
                        break
                    output.extend(chunk)
                    if len(output) > MAX_OUTPUT + 4096:
                        raise ValueError("Worker response limit exceeded")
                    if time.monotonic() >= deadline:
                        raise TimeoutError
                else:
                    raise TimeoutError
            if process.wait(timeout=max(0, deadline - time.monotonic())) != 0:
                raise ValueError("Worker failed")
        except BaseException:
            process.kill()
            process.wait()
            subprocess.run([docker, "rm", "--force", name], stdout=subprocess.DEVNULL,
                           stderr=subprocess.DEVNULL, timeout=10, check=False)
            raise
    return output


class Gateway(BaseHTTPRequestHandler):
    def setup(self):
        super().setup()
        self.connection.settimeout(15)

    def log_request(self, code="-", size="-"):
        # Query strings can contain filenames. Never log request bodies or headers.
        self.log_message("%s %s", self.command, code)

    def end_headers(self):
        self.send_header("Cache-Control", "no-store")
        self.send_header("X-Content-Type-Options", "nosniff")
        super().end_headers()

    def do_GET(self):
        if self.path != "/health":
            return self.send_error(404)
        self.send_response(204)
        self.end_headers()

    def do_POST(self):
        auth = self.headers.get_all("Authorization", [])
        if len(auth) != 1 or not hmac.compare_digest(auth[0].encode(), self.server.authorization):
            return self.send_error(401)
        if not ROUTE.fullmatch(self.path):
            return self.send_error(404)
        lengths = self.headers.get_all("Content-Length", [])
        options = self.headers.get_all("X-Nova-Options", [])
        if (self.headers.get("Transfer-Encoding") is not None or len(lengths) != 1
                or not re.fullmatch(r"[0-9]{1,8}", lengths[0])
                or len(options) > 1 or not OPTIONS.fullmatch(options[0] if options else "")):
            return self.send_error(400)
        remaining = int(lengths[0])
        if not 0 < remaining <= MAX_INPUT:
            return self.send_error(413)
        if not self.server.slots.acquire(blocking=False):
            return self.send_error(429)
        try:
            with tempfile.TemporaryFile() as source:
                source.write(json.dumps([self.path, options[0] if options else ""]).encode("ascii") + b"\n")
                deadline = time.monotonic() + 30
                while remaining:
                    if time.monotonic() >= deadline:
                        return self.send_error(408)
                    chunk = self.rfile.read1(min(64 * 1024, remaining))
                    if not chunk:
                        return self.send_error(400)
                    source.write(chunk)
                    remaining -= len(chunk)
                source.seek(0)
                output = self.server.run_conversion(source)
            metadata_end = output.find(b"\n", 0, 4096)
            if metadata_end < 0:
                raise ValueError("Invalid worker response")
            info = json.loads(output[:metadata_end])
            status = info["status"]
            if status in (400, 404, 413, 422):
                return self.send_error(status)
            body = memoryview(output)[metadata_end + 1:]
            content_type = info.get("Content-Type") or ""
            disposition = info.get("Content-Disposition") or ""
            if (status != 200 or len(body) > MAX_OUTPUT or not MIME.fullmatch(content_type)
                    or not ATTACHMENT.fullmatch(disposition)):
                raise ValueError("Invalid worker response")
            self.send_response(200)
            self.send_header("Content-Type", content_type)
            self.send_header("Content-Disposition", disposition)
            self.send_header("Content-Length", str(len(body)))
            self.end_headers()
            self.wfile.write(body)
        except (BrokenPipeError, ConnectionResetError):
            return
        except (TimeoutError, subprocess.TimeoutExpired):
            self.send_error(504)
        except (OSError, ValueError, TypeError, KeyError):
            self.send_error(502)
        finally:
            self.server.slots.release()


def main():
    token = os.environ.get("NOVA_CONVERSION_TOKEN", "")
    image = os.environ.get("NOVA_CONVERSION_IMAGE", "")
    docker = shutil.which("docker")
    if not TOKEN.fullmatch(token) or not IMAGE_ID.fullmatch(image) or not docker:
        raise SystemExit("A private gateway token, immutable worker image ID and Docker are required")
    with ThreadingHTTPServer(("127.0.0.1", int(os.environ.get("NOVA_CONVERSION_PORT", "8766"))), Gateway) as gateway:
        gateway.authorization = f"Bearer {token}".encode("ascii")
        gateway.slots = BoundedSemaphore(1)
        gateway.run_conversion = lambda source: run_job(docker, image, source)
        gateway.serve_forever()


if __name__ == "__main__":
    main()
