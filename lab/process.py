import asyncio
import os
import re
import socket
from contextlib import asynccontextmanager
from pathlib import Path
from .rules import FLAGS, REQUIRED, canonical

ROOT = Path(__file__).resolve().parents[1]


def binary():
    return Path(
        os.environ.get(
            "BYEDPI_PATH",
            ROOT / "bin" / ("ciadpi.exe" if os.name == "nt" else "ciadpi"),
        )
    ).resolve()


async def stop(proc):
    if proc.returncode is None:
        try:
            proc.terminate()
            await asyncio.wait_for(proc.wait(), 2)
        except TimeoutError:
            proc.kill()
            await proc.wait()
        except ProcessLookupError:
            pass


async def run(*args, pipe=False):
    path = binary()
    if not path.is_file():
        raise FileNotFoundError("ciadpi missing")
    if os.name == "nt" and path.suffix.lower() != ".exe":
        raise ValueError("Expected .exe")
    return await asyncio.create_subprocess_exec(
        str(path),
        *args,
        cwd=path.parent,
        stdin=asyncio.subprocess.DEVNULL,
        stdout=asyncio.subprocess.PIPE if pipe else asyncio.subprocess.DEVNULL,
        stderr=asyncio.subprocess.STDOUT,
        creationflags=0x08000000 if os.name == "nt" else 0,
    )


async def inspect():
    async def output(flag):
        proc = await run(flag, pipe=True)
        try:
            data, _ = await asyncio.wait_for(proc.communicate(), 3)
            return data.decode(errors="replace").strip()
        finally:
            await stop(proc)

    try:
        version = await output("--version")
        help_text = await output("--help")
        options = set(re.findall(r"--[a-z-]+", help_text))
        enabled = [k for k in FLAGS if k in options]
        if (
            not re.search(r"\d+\.\d+", version)
            or not set(REQUIRED) <= options
            or not enabled
        ):
            raise ValueError("Unsupported ciadpi build")
        return {"version": version[:50], "flags": enabled, "error": None}
    except (OSError, ValueError, TimeoutError) as e:
        return {"version": None, "flags": [], "error": str(e) or type(e).__name__}


async def hello(port):
    r, w = await asyncio.open_connection("127.0.0.1", port)
    try:
        w.write(b"\x05\x01\x00")
        if await r.readexactly(2) != b"\x05\x00":
            raise ConnectionError("SOCKS5 handshake failed")
        return r, w
    except BaseException:
        w.close()
        raise


@asynccontextmanager
async def proxy(line, flags):
    if not line:
        yield None
        return
    with socket.socket() as sock:
        sock.bind(("127.0.0.1", 0))
        port = sock.getsockname()[1]
    proc = await run(
        "--ip",
        "127.0.0.1",
        "--port",
        str(port),
        "--no-domain",
        "--no-udp",
        "--max-conn",
        "64",
        *canonical(line, flags).split(),
    )
    try:
        for _ in range(40):
            await asyncio.sleep(0.05)
            if proc.returncode is not None:
                raise RuntimeError(f"ciadpi exited ({proc.returncode})")
            try:
                _, writer = await asyncio.wait_for(hello(port), 1)
                writer.close()
                break
            except ConnectionRefusedError:
                continue
        else:
            raise TimeoutError("SOCKS5 startup")
        yield port
        if proc.returncode is not None:
            raise RuntimeError("ciadpi stopped unexpectedly")
    finally:
        await stop(proc)
