"""
Driving VICE through its remote text monitor, for every game's tools.

    import vicemon
    vice = vicemon.start("disk.d64", port=6560, extra=["-warp"])
    regs, ram = vicemon.stop_at(6560, 0x1158, "ram.bin")   # all 64 KB of RAM when the CPU gets there
    vicemon.monitor(6560, "m 0400 040f")                     # any monitor commands; the emulation goes on

Every command's answer must be read before the next one, and VICE refuses a new connection while
it is stopped in the monitor: always leave with "x" (monitor() does that).
"""
from __future__ import annotations

import os
import re
import signal
import socket
import subprocess
import time

import c64env

REG_RE = re.compile(r"\.;([0-9a-f]{4}) ([0-9a-f]{2}) ([0-9a-f]{2}) ([0-9a-f]{2}) ([0-9a-f]{2}) "
                    r"([0-9a-f]{2}) ([0-9a-f]{2})", re.I)


def recv_all(s: socket.socket, wait: float = 0.6) -> str:
    s.settimeout(wait)
    data = b""
    try:
        while True:
            chunk = s.recv(65536)
            if not chunk:
                break
            data += chunk
    except socket.timeout:
        pass
    return data.decode("latin-1")


def connect(port: int) -> socket.socket:
    for _ in range(20):
        try:
            return socket.create_connection(("127.0.0.1", port), timeout=5)
        except OSError:
            time.sleep(0.5)
    raise OSError(f"no VICE monitor on port {port}")


def monitor(port: int, *cmds: str, wait: float = 2.0) -> str:
    """Sends the commands, returns all answers; the emulation goes on afterwards."""
    with connect(port) as s:
        recv_all(s, 0.3)
        out = ""
        for cmd in cmds:
            s.sendall((cmd + "\n").encode())
            out += recv_all(s, wait)
        s.sendall(b"x\n")
        recv_all(s, 0.2)
    return out


_trap_args: list[str] | None = None


def virtual_drive_args() -> list[str]:
    """VICE's fast virtual drive 8: "-virtualdev8" up to VICE 3.8; VICE 3.9 and later call it a trap
    device ("-busdevice8 -trapdevice8"). Asks this VICE's -help once; when that says nothing, the old
    option."""
    global _trap_args
    if _trap_args is None:
        try:
            r = subprocess.run([c64env.vice("x64sc"), "-help"], capture_output=True, text=True, timeout=30,
                               errors="replace")
            text = r.stdout + r.stderr
        except (OSError, subprocess.TimeoutExpired):
            text = ""
        new = "-trapdevice8" in text and "-virtualdev8" not in text
        _trap_args = ["-busdevice8", "-trapdevice8"] if new else ["-virtualdev8"]
    return _trap_args


class Vice(subprocess.Popen):
    """A VICE started by start(). On macOS and Linux, x64sc may be a script that starts the emulator
    as a child: kill() stops the whole process group."""

    def kill(self) -> None:
        if os.name != "nt":
            try:
                os.killpg(self.pid, signal.SIGKILL)
            except (ProcessLookupError, PermissionError):
                pass
            return
        super().kill()


def start(disk: str, port: int, extra: list[str] | None = None, pal: bool = True) -> subprocess.Popen:
    """VICE with the remote monitor on port; "-virtualdev8" in extra becomes this VICE's option for it."""
    opts = []
    for a in extra or []:
        opts += virtual_drive_args() if a == "-virtualdev8" else [a]
    args = [c64env.vice("x64sc"), "-default", "-minimized", "-sounddev", "dummy", *(["-pal"] if pal else []),
            "-remotemonitor", "-remotemonitoraddress", f"ip4://127.0.0.1:{port}", *opts,
            "-autostart", disk]
    return Vice(args, stdout=subprocess.DEVNULL, stderr=subprocess.DEVNULL, start_new_session=os.name != "nt")


def parse_registers(out: str) -> dict[str, int] | None:
    m = REG_RE.search(out)
    if not m:
        return None
    pc, a, x, y, sp, p00, p01 = (int(v, 16) for v in m.groups())
    return {"pc": pc, "a": a, "x": x, "y": y, "sp": sp, "00": p00, "01": p01}


def registers(port: int) -> dict[str, int]:
    """PC, A, X, Y, SP and the CPU port ($00/$01) from the monitor's 'r'."""
    for _ in range(5):
        r = parse_registers(monitor(port, "r"))
        if r:
            return r
        time.sleep(0.5)
    raise RuntimeError("cannot read the registers")


def stop_at(port: int, pc: int, ram_path: str, timeout: float = 120,
            then: list[str] | None = None, io_path: str | None = None) -> tuple[dict[str, int], bytes]:
    """Sets an execution breakpoint at pc, waits until the CPU stops there and saves all 64 KB of RAM
    (bank ram: also under the ROMs and I/O) into ram_path. Returns the registers and the RAM.
    io_path: also save $D000-$DFFF as the CPU sees it with I/O banked in (VIC, SID and CIA registers;
    reading them has the usual side effects, e.g. on $DC0D/$DD0D).
    The connection stays open while waiting: VICE only reports a breakpoint to a connected client
    (otherwise it opens its own monitor window)."""
    if os.path.exists(ram_path):
        os.remove(ram_path)
    vpath = ram_path.replace("\\", "/")
    with connect(port) as s:
        recv_all(s, 0.3)
        for _ in range(10):  # until VICE confirms it ("BREAK: 1  C:$xxxx"): early on it may miss the command
            s.sendall(f"break {pc:04x}\n".encode())
            if "BREAK:" in recv_all(s, 1.0):
                break
        else:
            raise RuntimeError(f"VICE did not set the breakpoint at ${pc:04X}")
        for cmd in then or []:  # e.g. the key press that leads there
            s.sendall((cmd + "\n").encode())
            recv_all(s, 0.5)
        s.sendall(b"x\n")
        t0 = time.time()
        seen = ""
        stop = re.compile(r"stop on\s+exec\s+%04x" % pc, re.I)
        while time.time() - t0 < timeout:
            seen += recv_all(s, 1.0)
            # VICE's "#1 (Stop on  exec xxxx)"; not the "BREAK: 1  C:$xxxx" that confirms the
            # break command, which can arrive late under load while the C64 is still resetting
            if stop.search(seen):
                break
        else:
            raise TimeoutError(f"the CPU did not reach ${pc:04X}")
        s.sendall(b"r\n")
        r = parse_registers(recv_all(s, 2.0))
        if r is None or r["pc"] != pc:
            raise RuntimeError(f"stopped, but not at ${pc:04X}: {r}")
        s.sendall(b"bank ram\n")
        recv_all(s, 0.5)
        s.sendall(f'bsave "{vpath}" 0 0000 ffff\n'.encode())
        recv_all(s, 2.0)
        if io_path:
            if os.path.exists(io_path):
                os.remove(io_path)
            s.sendall(b"bank io\n")
            recv_all(s, 0.5)
            s.sendall(f'bsave "{io_path.replace(chr(92), "/")}" 0 d000 dfff\n'.encode())
            recv_all(s, 2.0)
        s.sendall(b"x\n")
        recv_all(s, 0.2)
    for _ in range(20):
        if os.path.exists(ram_path) and os.path.getsize(ram_path) == 0x10000:
            break
        time.sleep(0.25)
    with open(ram_path, "rb") as f:
        return r, f.read()
