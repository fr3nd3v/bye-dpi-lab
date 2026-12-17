"""Fetch the upstream x64 release during build or source setup, never at app startup."""

from hashlib import sha256
from io import BytesIO
from pathlib import Path
from urllib.request import urlopen
from zipfile import ZipFile

ROOT = Path(__file__).resolve().parents[2]
URL = "https://github.com/hufrea/byedpi/releases/download/v0.17.3/byedpi-17.3-x86_64-w64.zip"
ARCHIVE = "70d2c94147193cb915f9c6eb5144b8d404dacbcfa90bda2383b6b211afafa456"
BINARY = "eb53ceeeb981cc6735ac24bb1e51e725280b86630e80fdf19ddc4ee4a5b54ef4"


def unpack(payload):
    if sha256(payload).hexdigest() != ARCHIVE:
        raise ValueError("ByeDPI archive SHA-256 mismatch")
    with ZipFile(BytesIO(payload)) as archive:
        exe = archive.read("ciadpi.exe")
    if sha256(exe).hexdigest() != BINARY:
        raise ValueError("ciadpi.exe SHA-256 mismatch")
    return exe


def prepare(target):
    if target.exists():
        if sha256(target.read_bytes()).hexdigest() != BINARY:
            raise FileExistsError(f"Refusing to overwrite {target}")
        return
    with urlopen(URL, timeout=60) as response:
        exe = unpack(response.read(1024 * 1024))
    target.parent.mkdir(exist_ok=True, parents=True)
    with target.open("xb") as output:
        output.write(exe)


if __name__ == "__main__":
    prepare(ROOT / "bin/ciadpi.exe")
    print("Verified ByeDPI 17.3 x64")
