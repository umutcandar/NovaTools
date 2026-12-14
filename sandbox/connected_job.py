"""Run one existing conversion inside a network-disabled container."""

import http.client
from http.server import HTTPServer
import json
import os
import re
import sys
from threading import Thread


MAX_INPUT = 36 * 1024 * 1024
MAX_OUTPUT = 50 * 1024 * 1024
ROUTE = re.compile(r"/(?:convert(?:\?[^\s#]{1,2048})?|(?:v11|pdf-local|document-studio)/[a-z0-9-]{1,80})")
OPTIONS = re.compile(r"[A-Za-z0-9+/=]{0,4096}")


def convert(route, options, data):
    from server import Handler

    class JobHandler(Handler):
        def log_message(self, *args):
            pass

    # Reuse the existing request validation inside the container's own loopback.
    with HTTPServer(("127.0.0.1", 0), JobHandler) as local:
        worker = Thread(target=local.handle_request, daemon=True)
        worker.start()
        client = http.client.HTTPConnection("127.0.0.1", local.server_port, timeout=123)
        try:
            client.request("POST", route, body=data, headers={"X-Nova-Options": options or "e30="})
            response = client.getresponse()
            info = {"status": response.status}
            output = b""
            if response.status == 200:
                for key in ("Content-Type", "Content-Disposition"):
                    info[key] = response.getheader(key)
                output = response.read(MAX_OUTPUT + 1)
                if len(output) > MAX_OUTPUT:
                    return {"status": 413}, b""
            return info, output
        finally:
            client.close()
            worker.join(timeout=1)


def main():
    source = sys.stdin.buffer
    route, options = json.loads(source.readline(8193))
    if not ROUTE.fullmatch(route) or not OPTIONS.fullmatch(options):
        raise ValueError("Invalid conversion request")
    data = source.read(MAX_INPUT + 1)
    if not 0 < len(data) <= MAX_INPUT:
        raise ValueError("Invalid conversion size")
    # Keep engine diagnostics separate from the response protocol, including native-library output.
    with os.fdopen(os.dup(sys.stdout.fileno()), "wb") as response, open(os.devnull, "wb") as discard:
        os.dup2(discard.fileno(), sys.stdout.fileno())
        info, output = convert(route, options, data)
        response.write(json.dumps(info).encode("ascii") + b"\n")
        response.write(output)


if __name__ == "__main__":
    main()
