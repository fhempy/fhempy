"""Root shell of a SoundTouch speaker (telnet, port 23).

Only available while a USB stick with an empty file `remote_services` was
plugged in at boot. Other cloud replacements (soundcork, Ueberboese...) use it
to write /mnt/nv/OverrideSdkPrivateCfg.xml, which wins over the addresses
fhempy sets via the console. fhempy only moves that file aside.
"""

import asyncio

SHELL_PORT = 23
ANSWER_SECONDS = 5
OVERRIDE = "/mnt/nv/OverrideSdkPrivateCfg.xml"
BACKUP = OVERRIDE + ".fhempy-backup"
MARK = "__FHEMPY_DONE__"
# the shell echoes the command, the marker only appears in the output
MARK_CMD = 'echo "__FHEMPY_""DONE__"'

IAC, DONT, DO, WONT, WILL, SB, SE = 255, 254, 253, 252, 251, 250, 240


class ShellError(Exception):
    pass


class _Telnet:
    def __init__(self, reader, writer):
        self.reader = reader
        self.writer = writer
        self.text = ""

    def _command(self, data, i):
        """answers the telnet command at data[i] (IAC), index after it"""
        command = data[i + 1] if i + 1 < len(data) else None
        if command in (DO, DONT, WILL, WONT):
            if i + 2 < len(data):
                answer = {DO: WONT, WILL: DONT}.get(command)
                if answer:
                    self.writer.write(bytes([IAC, answer, data[i + 2]]))
            return i + 3
        if command == SB:
            end = data.find(bytes([IAC, SE]), i)
            return len(data) if end < 0 else end + 2
        return i + 2

    def _feed(self, data):
        """adds the text of data, refuses all telnet options"""
        out = bytearray()
        i = 0
        while i < len(data):
            if data[i] == IAC:
                i = self._command(data, i)
            else:
                out.append(data[i])
                i += 1
        self.text += out.decode("utf-8", "replace")

    async def read_until(self, *needles):
        try:
            async with asyncio.timeout(ANSWER_SECONDS):
                while not any(n in self.text for n in needles):
                    data = await self.reader.read(4096)
                    if not data:
                        raise ShellError("connection closed")
                    self._feed(data)
        except TimeoutError as exc:
            raise ShellError("no answer") from exc
        text, self.text = self.text, ""
        return text

    async def run(self, command):
        self.writer.write(f"{command}; {MARK_CMD}\n".encode())
        await self.writer.drain()
        text = await self.read_until(MARK)
        return text.split(MARK)[0]


async def _open(host):
    try:
        async with asyncio.timeout(ANSWER_SECONDS):
            reader, writer = await asyncio.open_connection(host, SHELL_PORT)
    except (OSError, TimeoutError) as exc:
        raise ShellError(f"no shell on {host}") from exc
    shell = _Telnet(reader, writer)
    try:
        prompt = await shell.read_until("login:", "# ")
        if "login:" in prompt:
            writer.write(b"root\n")
            await writer.drain()
            prompt = await shell.read_until("# ", "assword:")
            if "assword:" in prompt:
                raise ShellError("root needs a password")
    except ShellError:
        writer.close()
        raise
    return shell


async def move_override(host, keep_text=""):
    """Moves OverrideSdkPrivateCfg.xml of another cloud aside.

    True if it was moved, False if there is none (or it contains keep_text,
    e.g. the own cloud). ShellError if the speaker has no root shell."""
    shell = await _open(host)
    try:
        content = await shell.run(f"cat {OVERRIDE} 2>/dev/null")
        if "SoundTouchSdkPrivateCfg" not in content:
            return False
        if keep_text and keep_text in content:
            return False
        await shell.run(f"mv -f {OVERRIDE} {BACKUP}")
        check = await shell.run(f"ls {OVERRIDE} 2>/dev/null")
        if OVERRIDE in check.replace(f"ls {OVERRIDE}", ""):
            raise ShellError("could not move the file")
        return True
    finally:
        shell.writer.close()
