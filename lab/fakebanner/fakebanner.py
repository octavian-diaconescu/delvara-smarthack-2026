"""Fake banner listeners for the lab (plan 02 §3, L3).

Each listener only sends the greeting a real service would send, so nmap's version
detection names the service. There is never a shell, a file system, an account or a
password behind any of them: every connection is closed after a few seconds.

    2323  telnet  BusyBox telnetd negotiation + "login:"  -> TELNET_OPEN
    2121  ftp     "220 (vsFTPd 2.3.4)"                    -> FTP_CLEARTEXT + OUTDATED_SERVICE
    5900  vnc     "RFB 003.008"                           -> VNC_EXPOSED

Standard library only, runs as a non-root user (all ports are above 1024).
"""

from __future__ import annotations

import asyncio
import logging
import os

HOLD_SECONDS = 5  # every connection is closed after this many seconds
READ_LIMIT = 1024

# Telnet option negotiation that BusyBox telnetd sends first:
# IAC DO TERMINAL-TYPE, IAC DO TERMINAL-SPEED, IAC DO X-DISPLAY, IAC DO NEW-ENVIRON.
TELNET_IAC = b"\xff\xfd\x18\xff\xfd\x20\xff\xfd\x23\xff\xfd\x27"
TELNET_PROMPT = b"BusyBox v1.36 telnetd\r\nlogin: "
FTP_BANNER = b"220 (vsFTPd 2.3.4)\r\n"
FTP_REFUSE = b"530 Please login with USER and PASS.\r\n"
VNC_BANNER = b"RFB 003.008\n"

log = logging.getLogger("fakebanner")


async def _drain_until_timeout(
    reader: asyncio.StreamReader, reply: bytes | None, writer: asyncio.StreamWriter
) -> None:
    """Read whatever the client sends until HOLD_SECONDS pass; never interpret it."""
    loop = asyncio.get_running_loop()
    deadline = loop.time() + HOLD_SECONDS
    while (remaining := deadline - loop.time()) > 0:
        try:
            data = await asyncio.wait_for(reader.read(READ_LIMIT), timeout=remaining)
        except TimeoutError:
            return
        if not data:
            return
        if reply is not None:
            writer.write(reply)
            await writer.drain()


async def _close(writer: asyncio.StreamWriter) -> None:
    writer.close()
    try:
        await writer.wait_closed()
    except (ConnectionError, OSError):
        pass


async def handle_telnet(reader: asyncio.StreamReader, writer: asyncio.StreamWriter) -> None:
    try:
        writer.write(TELNET_IAC)
        await writer.drain()
        await asyncio.sleep(1)  # nmap matches the negotiation bytes on their own first
        writer.write(TELNET_PROMPT)
        await writer.drain()
        await _drain_until_timeout(reader, None, writer)  # whatever is typed: no shell
    except (ConnectionError, OSError):
        pass
    finally:
        await _close(writer)


async def handle_ftp(reader: asyncio.StreamReader, writer: asyncio.StreamWriter) -> None:
    try:
        writer.write(FTP_BANNER)
        await writer.drain()
        await _drain_until_timeout(reader, FTP_REFUSE, writer)  # every command refused
    except (ConnectionError, OSError):
        pass
    finally:
        await _close(writer)


async def handle_vnc(reader: asyncio.StreamReader, writer: asyncio.StreamWriter) -> None:
    try:
        writer.write(VNC_BANNER)
        await writer.drain()
        await _drain_until_timeout(reader, None, writer)  # no handshake beyond the version
    except (ConnectionError, OSError):
        pass
    finally:
        await _close(writer)


LISTENERS = {
    "telnet": (2323, handle_telnet),
    "ftp": (2121, handle_ftp),
    "vnc": (5900, handle_vnc),
}


async def main(host: str = "0.0.0.0", names: list[str] | None = None) -> None:
    """Start the listeners named in ``names`` (default: env FAKEBANNER_LISTENERS, else all).

    Telnet runs in its own container so the "after" scan can stop it alone (plan 02 L5).
    """
    if names is None:
        names = os.environ.get("FAKEBANNER_LISTENERS", ",".join(LISTENERS)).split(",")
    chosen = {n.strip(): LISTENERS[n.strip()] for n in names if n.strip()}
    servers = [await asyncio.start_server(handler, host, port) for port, handler in chosen.values()]
    log.info(
        "fake banners listening: %s", ", ".join(f"{n}/{port}" for n, (port, _) in chosen.items())
    )
    await asyncio.gather(*(s.serve_forever() for s in servers))


if __name__ == "__main__":
    logging.basicConfig(level=logging.INFO, format="%(asctime)s %(message)s")
    asyncio.run(main())
