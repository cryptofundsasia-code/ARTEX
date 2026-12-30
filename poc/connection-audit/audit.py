"""Single-use local broker for one read-only model catalog check. Linux only."""
import argparse
import fcntl
import http.client
import json
import os
from pathlib import Path
import secrets
import signal
import ssl
import stat
import subprocess
import time

HOST = "api.deepseek.com"
PROBE = """import os, resource
resource.setrlimit(resource.RLIMIT_CPU, (2, 2))
resource.setrlimit(resource.RLIMIT_AS, (96 << 20, 96 << 20))
if 'DEEPSEEK_API_KEY' in os.environ or os.access('/', os.W_OK):
    raise SystemExit(1)
print('catalog-v1')
"""


def isolated_request():
    # No shared network, home, credentials, project files or listening endpoint.
    args = [
        "/usr/bin/bwrap", "--unshare-all", "--unshare-user", "--disable-userns", "--die-with-parent",
        "--new-session", "--cap-drop", "ALL", "--clearenv",
        "--ro-bind", "/usr/lib", "/usr/lib", "--symlink", "usr/lib", "/lib",
        "--ro-bind", "/usr/bin/python3", "/usr/bin/python3",
    ]
    if Path("/usr/lib64").exists():
        args.extend(["--ro-bind", "/usr/lib64", "/usr/lib64", "--symlink", "usr/lib64", "/lib64"])
    args.extend(["--remount-ro", "/", "/usr/bin/python3", "-I", "-B", "-S", "-c", PROBE])
    result = subprocess.run(args, env={}, cwd="/", timeout=6, stdin=subprocess.DEVNULL,
                            stdout=subprocess.PIPE, stderr=subprocess.DEVNULL)
    return result.returncode == 0 and result.stdout == b"catalog-v1\n"


def catalog(key):
    conn = http.client.HTTPSConnection(HOST, 443, timeout=5, context=ssl.create_default_context())
    try:
        conn.request("GET", "/models", headers={"Authorization": "Bearer " + key})
        response = conn.getresponse()
        if response.status != 200:
            return "http_" + str(response.status)
        payload = response.read(65537)
        if len(payload) > 65536:
            return "oversize"
        data = json.loads(payload)
        models = data.get("data") if isinstance(data, dict) else None
        if not isinstance(models, list) or not any(
            isinstance(m, dict) and isinstance(m.get("id"), str) and m["id"].strip()
            for m in models
        ):
            return "invalid"
        return "available"
    finally:
        conn.close()


def record(fd, run, state, live):
    row = dict(time=int(time.time()), run=run, state=state, live=live,
               destination=HOST + ":443", method="GET", path="/models")
    line = (json.dumps(row) + "\n").encode()
    if os.write(fd, line) != len(line):
        raise OSError("short audit write")
    os.fsync(fd)


def check(fd, live, key):
    run = secrets.token_hex(12)
    try:
        fcntl.flock(fd, fcntl.LOCK_EX | fcntl.LOCK_NB)
    except BlockingIOError:
        record(fd, run, "busy", live)
        return "busy"
    record(fd, run, "start", live)
    state = "sandbox_failed"
    try:
        if isolated_request():
            if not live:
                state = "isolated_only"
            elif not key:
                state = "missing_key"
            else:
                record(fd, run, "connecting", live)
                state = "connection_failed"
                signal.alarm(12)
                try:
                    state = catalog(key)
                finally:
                    signal.alarm(0)
    except (OSError, subprocess.SubprocessError, http.client.HTTPException, ValueError, RecursionError):
        pass
    record(fd, run, state, live)
    return state


def expire(*_):
    raise TimeoutError()


def main():
    parser = argparse.ArgumentParser(description=__doc__)
    parser.add_argument("--live", action="store_true", help="check the DeepSeek catalog once")
    args = parser.parse_args()
    key = os.environ.pop("DEEPSEEK_API_KEY", "") if args.live else ""
    signal.signal(signal.SIGALRM, expire)
    folder = Path.home() / ".artex-connection-audit"
    try:
        folder.mkdir(mode=0o700, exist_ok=True)
        info = folder.lstat()
        if not stat.S_ISDIR(info.st_mode) or info.st_uid != os.getuid() or info.st_mode & 0o077:
            raise PermissionError()
        fd = os.open(folder / "events.jsonl", os.O_WRONLY | os.O_APPEND | os.O_CREAT |
                     os.O_NOFOLLOW | os.O_NONBLOCK, 0o600)
        try:
            info = os.fstat(fd)
            if (not stat.S_ISREG(info.st_mode) or info.st_uid != os.getuid()
                    or info.st_mode & 0o077 or info.st_nlink != 1):
                raise PermissionError()
            state = check(fd, args.live, key)
        finally:
            os.close(fd)
    except OSError:
        state = "audit_failed"
    if state in ("available", "isolated_only"):
        print(state)
        return 0
    print("blocked", state)
    return 1


if __name__ == "__main__":
    raise SystemExit(main())
