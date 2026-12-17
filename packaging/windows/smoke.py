"""Run the actual release binary outside the source tree on a disposable Windows runner."""

import os
import subprocess
import tempfile
import time
from pathlib import Path
import httpx

URL = "http://127.0.0.1:8765"


def smoke(folder):
    exe = Path("dist/ByeDPI-Lab.exe").resolve()
    env = dict(
        os.environ,
        LOCALAPPDATA=str(folder),
        BYEDPI_PATH="missing.exe",
        LAB_CHROMIUM="missing.exe",
    )
    env.pop("PLAYWRIGHT_BROWSERS_PATH", None)
    subprocess.run([exe, "--self-test"], cwd=folder, env=env, check=True, timeout=120)
    print("Bundled SOCKS5 handshake and Chromium startup passed")
    app = subprocess.Popen([exe, "--no-browser"], cwd=folder, env=env)
    try:
        with httpx.Client(
            base_url=URL, headers={"Origin": URL, "X-Lab": "1"}, trust_env=False
        ) as client:
            deadline = time.monotonic() + 90
            while time.monotonic() < deadline:
                if app.poll() is not None:
                    raise RuntimeError(f"Exited early: {app.returncode}")
                try:
                    state = client.get("/api/state").raise_for_status().json()
                    if state["session"]:
                        break
                except httpx.TransportError:
                    pass
                time.sleep(0.25)
            else:
                raise TimeoutError("EXE did not start a session")
            assert (
                state["engine"]["bundled"] and "17.3" in state["engine"]["version"]
            ), state["engine"]
            assert state["session"]["options"]["mode"] == "Quick"
            assert (
                len(state["hosts"]) == 6 and state["session"]["status"] == "running"
            ), state["session"].get("reason")
            assert "ByeDPI Lab" in client.get("/").raise_for_status().text
            print("Automatic Quick session started with targets:", state["hosts"])
            assert len(state["profiles"]) == 24 and state["session"]["pending"]
            profile = {"args": state["profiles"][0], "dns": "System", "ipv6": False}
            assert (
                client.post("/api/apply", json=profile, timeout=45)
                .raise_for_status()
                .json()
                == profile
            )
            assert client.get("/api/state").json()["active"] == profile
            client.post("/api/disconnect", json={}, timeout=30).raise_for_status()
            assert client.get("/api/state").json()["active"] is None
            print("24 presets, interactive Chromium, apply and disconnect passed")
            client.post("/api/exit", json={}).raise_for_status()
            assert app.wait(timeout=45) == 0
            assert (folder / "ByeDPI Lab" / "lab.sqlite").is_file()
    finally:
        if app.poll() is None:
            app.terminate()


if __name__ == "__main__":
    with tempfile.TemporaryDirectory() as temp:
        folder = Path(temp)
        try:
            smoke(folder)
        finally:
            log = folder / "ByeDPI Lab" / "startup.log"
            if log.exists():
                print(log.read_text(encoding="utf-8")[-5000:])
