"""Fork server for worker processes which use the environment of the core.

A new Python process for each worker imports fhempy, aiohttp, websockets...
again and keeps its own copy of all of it: on a Raspberry Pi about 30 MB and
2-3 s CPU per worker. The zygote imports these modules once, without threads
or event loop, and forks a worker for each request. The workers share the
pages of the imported modules with the zygote (copy on write).

core  -- unix socket -->  zygote  -- fork -->  worker
                            (one connection per worker, the zygote sends
                             the pid after the fork and the exit code when
                             the worker exits)

The zygote stops with the core (PR_SET_PDEATHSIG), the workers stop with
the zygote. Workers with their own virtual environment are started as
before, they use another interpreter and other packages.
"""

import ctypes
import gc
import json
import os
import re
import selectors
import signal
import socket
import sys
import threading

PR_SET_PDEATHSIG = 1
# modules every worker needs, imported once by the zygote
PRELOAD = (
    "fhempy.lib.fhem_pythonbinding",
    "fhempy.lib.utils",
    "fhempy.lib.generic",
    "aiohttp",
    "websockets.asyncio.server",
    "websockets.asyncio.client",
)
CONNECT_TIMEOUT = 30
_GROUP = re.compile(r"[A-Za-z0-9_.-]{1,64}")


def supported():
    return sys.platform == "linux" and hasattr(os, "fork")


def _die_with_parent():
    try:
        libc = ctypes.CDLL(None, use_errno=True)
        libc.prctl(PR_SET_PDEATHSIG, signal.SIGTERM)
    except (OSError, AttributeError):
        pass


def _preload():
    import importlib

    for name in PRELOAD:
        try:
            importlib.import_module(name)
        except Exception as err:  # a missing optional package only costs memory
            print(f"fhempy zygote: import {name} failed: {err}", file=sys.stderr)
    # the imported objects stay where they are, the garbage collector of the
    # workers doesn't touch (and copy) their pages
    gc.collect()
    gc.freeze()


def _read_request(conn):
    data = b""
    while not data.endswith(b"\n"):
        chunk = conn.recv(65536)
        if not chunk:
            raise ConnectionError("no request")
        data += chunk
    return json.loads(data)


def _child(request, listener, selector, conns):
    """runs in the forked worker, never returns"""
    code = 1
    try:
        selector.close()
        listener.close()
        for other in conns:
            other.close()
        signal.set_wakeup_fd(-1)
        signal.signal(signal.SIGCHLD, signal.SIG_DFL)
        signal.signal(signal.SIGTERM, signal.SIG_DFL)
        os.setsid()
        _die_with_parent()
        if os.getppid() == 1:
            os._exit(1)
        group = request["group"]
        if not _GROUP.fullmatch(group):
            raise ValueError("invalid worker group")
        os.environ.clear()
        os.environ.update({str(k): str(v) for k, v in request["env"].items()})
        from fhempy.lib import worker_process
        from fhempy.lib.core.workers import socket_path

        args = ["--socket", socket_path(group), "--group", group]
        sys.argv = ["fhempy.lib.worker_process", *args]
        worker_process.main(args)
        code = 0
    except SystemExit as err:
        code = err.code if isinstance(err.code, int) else 1
    except BaseException:
        import traceback

        traceback.print_exc()
    finally:
        sys.stdout.flush()
        sys.stderr.flush()
        os._exit(code)


def serve():
    """main loop of the zygote process, in the working directory of fhempy"""
    _die_with_parent()
    _preload()
    from fhempy.lib.core.workers import socket_path

    path = socket_path("zygote")
    try:
        os.unlink(path)
    except FileNotFoundError:
        pass
    listener = socket.socket(socket.AF_UNIX, socket.SOCK_STREAM)
    listener.bind(path)
    os.chmod(path, 0o600)
    listener.listen(8)
    wakeup_r, wakeup_w = os.pipe()
    os.set_blocking(wakeup_w, False)
    os.set_blocking(wakeup_r, False)
    signal.set_wakeup_fd(wakeup_w)
    # SIGCHLD only wakes the selector up, the children are reaped below
    signal.signal(signal.SIGCHLD, lambda *_: None)
    selector = selectors.DefaultSelector()
    selector.register(listener, selectors.EVENT_READ)
    selector.register(wakeup_r, selectors.EVENT_READ)
    # pid -> connection of the core which waits for the exit code
    children = {}
    while True:
        for key, _ in selector.select():
            if key.fileobj is listener:
                conn, _ = listener.accept()
                try:
                    conn.settimeout(CONNECT_TIMEOUT)
                    request = _read_request(conn)
                except (OSError, ValueError):
                    conn.close()
                    continue
                pid = os.fork()
                if pid == 0:
                    _child(request, listener, selector, [*children.values(), conn])
                children[pid] = conn
                try:
                    conn.sendall(f"{pid}\n".encode())
                except OSError:
                    pass
            else:
                try:
                    os.read(wakeup_r, 4096)
                except BlockingIOError:
                    pass
        _reap(children)


def _reap(children):
    while children:
        try:
            pid, status = os.waitpid(-1, os.WNOHANG)
        except ChildProcessError:
            return
        if pid == 0:
            return
        conn = children.pop(pid, None)
        if conn is None:
            continue
        try:
            conn.sendall(f"{os.waitstatus_to_exitcode(status)}\n".encode())
        except OSError:
            pass
        conn.close()


class ForkedProcess:
    """The part of subprocess.Popen which core/workers.py and
    child_process.stop use, for a worker forked by the zygote"""

    def __init__(self, conn, pid):
        self.pid = pid
        self.returncode = None
        self._conn = conn
        self._done = threading.Event()
        threading.Thread(
            target=self._wait_exit, name="zygote-child", daemon=True
        ).start()

    def _wait_exit(self):
        data = b""
        try:
            self._conn.settimeout(None)
            while not data.endswith(b"\n"):
                chunk = self._conn.recv(64)
                if not chunk:
                    break
                data += chunk
        except OSError:
            pass
        finally:
            self._conn.close()
        try:
            self.returncode = int(data)
        except ValueError:
            # zygote gone: the worker died with it
            self.returncode = -signal.SIGTERM
        self._done.set()

    def poll(self):
        return self.returncode

    def wait(self, timeout=None):
        self._done.wait(timeout)
        return self.returncode

    def send_signal(self, sig):
        try:
            os.kill(self.pid, sig)
        except ProcessLookupError:
            pass

    def terminate(self):
        self.send_signal(signal.SIGTERM)

    def kill(self):
        self.send_signal(signal.SIGKILL)


def spawn(path, group, env):
    """blocking: ask the zygote at path for a worker -> ForkedProcess"""
    conn = socket.socket(socket.AF_UNIX, socket.SOCK_STREAM)
    try:
        conn.settimeout(CONNECT_TIMEOUT)
        conn.connect(path)
        request = {"group": group, "env": dict(env)}
        conn.sendall(json.dumps(request).encode() + b"\n")
        data = b""
        while not data.endswith(b"\n"):
            chunk = conn.recv(64)
            if not chunk:
                raise ConnectionError("zygote closed the connection")
            data += chunk
        return ForkedProcess(conn, int(data))
    except BaseException:
        conn.close()
        raise


def main():
    serve()


if __name__ == "__main__":
    main()
