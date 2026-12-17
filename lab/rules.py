"""Conservative subset of the upstream position grammar."""

import hashlib
import re

METHODS = ("--split", "--disorder", "--oob", "--disoob")
RECORD = "--tlsrec"
FLAGS = (*METHODS, RECORD)
ALIASES = dict(zip(("-s", "-d", "-o", "-q", "-r"), FLAGS))
# Candidate commands, not measured results. Keep early positions diverse.
BASE = (
    "--split 1",
    "--disorder 1",
    "--tlsrec 1+s",
    "--split 2 --tlsrec 1+s",
    "--disorder 1+s",
    "--split 1+s",
    "--tlsrec 1",
    "--disorder 2 --tlsrec 1+s",
    "--split 2",
    "--disorder 2",
    "--split 3+s",
    "--disorder 3+s",
    "--tlsrec 2+s",
    "--split 1 --tlsrec 1",
    "--disorder 1 --tlsrec 1",
    "--split 1+s --tlsrec 1",
    "--disorder 1+s --tlsrec 1",
    "--split 5",
    "--disorder 5",
    "--tlsrec 5",
    "--oob 1",
    "--disoob 1",
    "--oob 1+s",
    "--disoob 1+s",
)
REQUIRED = ("--ip", "--port", "--no-domain", "--no-udp", "--max-conn")


def canonical(line, flags=FLAGS):
    parts = line.replace("=", " ").split()
    if len(parts) not in (2, 4):
        raise ValueError("Expected one method and/or --tlsrec")
    out = {}
    for key, value in zip(parts[::2], parts[1::2]):
        key = ALIASES.get(key, key)
        if key not in flags or key not in FLAGS or key in out:
            raise ValueError(f"Unsupported or duplicate option {key}")
        if (
            not re.fullmatch(r"[1-9][0-9]{0,2}(?:\+s)?", value)
            or int(value.split("+")[0]) > 128
        ):
            raise ValueError("Position must be 1..128 with optional +s")
        out[key] = value
    if len(out) == 2 and RECORD not in out:
        raise ValueError("Choose only one split method")
    return " ".join(f"{key} {out[key]}" for key in FLAGS if key in out)


def digest(line):
    return hashlib.sha256(canonical(line).encode()).hexdigest()


def catalog(flags):
    return [line for line in BASE if all(key in flags for key in line.split()[::2])]
