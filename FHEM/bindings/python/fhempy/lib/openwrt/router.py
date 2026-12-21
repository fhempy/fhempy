"""SSH connection to the OpenWrt router.

The password is only used once (set setup): fhempy logs in with it and adds
its own SSH key to the router (dropbear or OpenSSH). From then on it logs in
with the key, the password is neither stored nor logged. The host key of the
router is trusted on first use (same known_hosts as the peer installer)."""

import asyncio
import os
import shlex
import socket

from ..core.peer_installer import peer_installer
from ..wireguard import remote

CONNECT_TIMEOUT = 15
COMMAND_TIMEOUT = 60
# opkg update + install on a slow router
INSTALL_TIMEOUT = 600
KEY_COMMENT = "fhempy"
# adds the key once, works with dropbear (/etc/dropbear/authorized_keys) and
# OpenSSH (~/.ssh/authorized_keys)
ADD_KEY_SCRIPT = r"""set -e
key="$(cat)"
if [ -d /etc/dropbear ] && [ "$(id -u)" = 0 ]; then
  file=/etc/dropbear/authorized_keys
else
  mkdir -p "$HOME/.ssh"; chmod 700 "$HOME/.ssh"
  file="$HOME/.ssh/authorized_keys"
fi
touch "$file"; chmod 600 "$file"
grep -qxF "$key" "$file" || echo "$key" >> "$file"
[ -f /etc/openwrt_release ] && echo OPENWRT || echo OTHER
"""


# removes the key again (the FHEM device was deleted)
REMOVE_KEY_SCRIPT = r"""key="$(cat)"
for file in /etc/dropbear/authorized_keys "$HOME/.ssh/authorized_keys"; do
  [ -f "$file" ] || continue
  grep -vxF "$key" "$file" > "$file.fhempy"
  cat "$file.fhempy" > "$file"
  rm -f "$file.fhempy"
done
"""


class RouterError(Exception):
    pass


def key_path(name):
    return os.path.join(".fhempy", "openwrt", f"{name}_ssh_key")


def load_or_create_key(path):
    """private SSH key of fhempy for this router (ed25519, only readable for
    the fhempy user)"""
    import asyncssh

    if os.path.exists(path):
        return asyncssh.read_private_key(path)
    key = asyncssh.generate_private_key("ssh-ed25519", comment=KEY_COMMENT)
    os.makedirs(os.path.dirname(path), mode=0o700, exist_ok=True)
    fd = os.open(path, os.O_WRONLY | os.O_CREAT | os.O_TRUNC, 0o600)
    with os.fdopen(fd, "wb") as f:
        f.write(key.export_private_key())
    return key


def public_line(key):
    return key.export_public_key("openssh").decode().strip()


class Router:
    """one SSH connection, reused for all commands"""

    def __init__(self, logger, name):
        self.logger = logger
        self.name = name
        self.host = None
        self.port = remote.DEFAULT_SSH_PORT
        self.user = "root"
        self.conn = None
        self._lock = asyncio.Lock()

    def configure(self, host, port=remote.DEFAULT_SSH_PORT, user="root"):
        if (host, port, user) != (self.host, self.port, self.user):
            self.host, self.port, self.user = host, port, user
            self.drop()

    def drop(self):
        if self.conn is not None:
            self.conn.close()
            self.conn = None

    async def close(self):
        conn, self.conn = self.conn, None
        if conn is not None:
            conn.close()
            try:
                await asyncio.wait_for(conn.wait_closed(), 5)
            except (asyncio.TimeoutError, OSError):
                pass

    async def install_key(self, password, log=remote.nolog):
        """first login with the password, adds fhempy's key. Returns True for
        OpenWrt."""
        key = await asyncio.to_thread(load_or_create_key, key_path(self.name))
        conn = await remote.connect(self.host, self.user, password, self.port, log)
        async with conn:
            log("# adding the SSH key of fhempy to the router")
            result = await conn.run(
                "sh -c " + shlex.quote(ADD_KEY_SCRIPT),
                input=public_line(key) + "\n",
            )
            if result.exit_status != 0:
                raise RouterError(
                    "could not add the SSH key: "
                    + (str(result.stderr or result.stdout).strip() or "error")
                )
        self.drop()
        return "OPENWRT" in str(result.stdout)

    async def remove_key(self):
        """takes fhempy's key off the router, it can't log in afterwards"""
        key = await asyncio.to_thread(load_or_create_key, key_path(self.name))
        await self.check(
            "sh -c " + shlex.quote(REMOVE_KEY_SCRIPT), stdin=public_line(key) + "\n"
        )

    def has_key(self):
        return os.path.exists(key_path(self.name))

    async def connection(self):
        import asyncssh

        async with self._lock:
            if self.conn is not None:
                return self.conn
            if not self.host:
                raise RouterError("no address of the router")
            if not self.has_key():
                raise RouterError("setup needed")
            key = await asyncio.to_thread(load_or_create_key, key_path(self.name))
            try:
                await remote.trust_host_key(asyncssh, self.host, self.port)
                self.conn = await asyncio.wait_for(
                    asyncssh.connect(
                        self.host,
                        port=self.port,
                        username=self.user,
                        client_keys=[key],
                        known_hosts=peer_installer.KNOWN_HOSTS,
                        family=socket.AF_INET,
                        keepalive_interval=30,
                    ),
                    CONNECT_TIMEOUT,
                )
            except asyncssh.PermissionDenied:
                raise RouterError(
                    "the router doesn't accept the key of fhempy anymore, run "
                    "the setup again"
                ) from None
            except asyncssh.HostKeyNotVerifiable:
                raise RouterError(
                    f"SSH host key of {self.host} changed, remove it from "
                    f"{peer_installer.KNOWN_HOSTS} if the router was reset"
                ) from None
            except (
                OSError,
                asyncio.TimeoutError,
                asyncssh.Error,
                remote.RemoteError,
            ) as err:
                raise RouterError(
                    f"SSH connection to {self.host}:{self.port} failed "
                    f"({err or type(err).__name__})"
                ) from None
            return self.conn

    async def run(self, command, stdin=None, limit=COMMAND_TIMEOUT):
        """(exit status, output) of a shell command on the router"""
        import asyncssh

        conn = await self.connection()
        try:
            result = await asyncio.wait_for(
                conn.run(command, input=stdin, stderr=asyncssh.STDOUT), limit
            )
        except asyncio.TimeoutError:
            raise RouterError(f"the router took too long for: {command[:60]}") from None
        except (OSError, asyncssh.Error) as err:
            self.drop()
            raise RouterError(f"connection to the router lost ({err})") from None
        return result.exit_status or 0, str(result.stdout or "")

    async def run_bytes(self, command, stdin=None, limit=COMMAND_TIMEOUT):
        """(exit status, stdout as bytes) of a command, stdin as bytes
        (files like backups)"""
        import asyncssh

        conn = await self.connection()
        try:
            result = await asyncio.wait_for(
                conn.run(command, input=stdin, encoding=None), limit
            )
        except asyncio.TimeoutError:
            raise RouterError(f"the router took too long for: {command[:60]}") from None
        except (OSError, asyncssh.Error) as err:
            self.drop()
            raise RouterError(f"connection to the router lost ({err})") from None
        return result.exit_status or 0, bytes(result.stdout or b"")

    async def check(self, command, stdin=None, limit=COMMAND_TIMEOUT):
        """output, RouterError with the last line if it fails"""
        status, out = await self.run(command, stdin, limit)
        if status != 0:
            lines = [x for x in out.splitlines() if x.strip()]
            raise RouterError(lines[-1] if lines else f"exit code {status}")
        return out

    async def follow(self, command, on_line):
        """runs a command which doesn't end (logread -f) and calls on_line
        for every line until the connection ends"""
        conn = await self.connection()
        process = await conn.create_process(command, errors="replace")
        try:
            async for line in process.stdout:
                if line:
                    on_line(line.rstrip("\n"))
        finally:
            process.close()
