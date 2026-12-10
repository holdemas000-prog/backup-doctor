"""Check a gzip-compressed tar backup without extracting it."""

import argparse
import gzip
import hashlib
import math
import os
from pathlib import Path
import re
import tarfile
import tempfile
import time
import zlib


def freshness(archive, max_age_hours):
    try:
        age = (time.time() - archive.stat().st_mtime) / 3600
    except OSError as error:
        return False, str(error)
    if age < 0:
        return False, "modification time is in the future"
    return age <= max_age_hours, f"{age:.1f} hours old (limit {max_age_hours:g})"


def readability(archive):
    try:
        with gzip.open(archive, "rb") as compressed:
            with tarfile.open(fileobj=compressed, mode="r|") as contents:
                while contents.next() is not None:
                    pass
            # Read through the gzip trailer even if tar has reached its end marker.
            while compressed.read(1024 * 1024):
                pass
    except (OSError, EOFError, tarfile.TarError, zlib.error) as error:
        return False, str(error)
    return True, "gzip stream and tar archive are readable"


def digest(archive):
    with archive.open("rb") as stream:
        return hashlib.file_digest(stream, "sha256").hexdigest()


def integrity(archive, sidecar):
    try:
        records = sidecar.read_bytes().splitlines()
        record = re.fullmatch(
            rb"\\?([0-9a-fA-F]{64}) [ *].+", records[0]
        ) if len(records) == 1 else None
        if record is None:
            return False, "expected one GNU sha256sum record"
        matches = digest(archive) == record[1].decode("ascii").lower()
    except OSError as error:
        return False, str(error)
    return matches, "SHA-256 matches" if matches else "SHA-256 mismatch"


def check(archive, max_age_hours, sidecar=None):
    if sidecar is None:
        sidecar = archive.with_name(archive.name + ".sha256")
    results = (
        ("Freshness", freshness(archive, max_age_hours)),
        ("Archive", readability(archive)),
        ("Checksum", integrity(archive, sidecar)),
    )
    for label, (passed, detail) in results:
        status = "PASS" if passed else "FAIL"
        print(f"{label:10} {status}  {detail}")
    return int(not all(passed for _, (passed, _) in results))


def demo():
    with tempfile.TemporaryDirectory() as directory:
        root = Path(directory)
        sample = root / "example.txt"
        sample.write_text("Synthetic backup payload\n", encoding="utf-8")
        results = []
        for scenario in ("healthy", "stale", "corrupted"):
            archive = root / f"{scenario}.tar.gz"
            with tarfile.open(archive, "w:gz") as contents:
                contents.add(sample, arcname=sample.name)
            archive.with_name(archive.name + ".sha256").write_text(
                f"{digest(archive)}  {archive.name}\n", encoding="ascii"
            )
            if scenario == "stale":
                old = time.time() - 72 * 3600
                os.utime(archive, (old, old))
            if scenario == "corrupted":
                with archive.open("r+b") as stream:
                    stream.truncate(10)
            print(f"\n{scenario.title()} backup")
            results.append(check(archive, 48))
    return int(results != [0, 1, 1])


def positive_hours(value):
    try:
        hours = float(value)
    except ValueError as error:
        raise argparse.ArgumentTypeError("expected a positive number of hours") from error
    if not math.isfinite(hours) or hours <= 0:
        raise argparse.ArgumentTypeError("expected a positive number of hours")
    return hours


def main():
    parser = argparse.ArgumentParser(description=__doc__)
    commands = parser.add_subparsers(dest="command", required=True)
    verify = commands.add_parser("check", help="check one backup archive")
    verify.add_argument("archive", type=Path)
    verify.add_argument("--max-age-hours", type=positive_hours, default=48)
    verify.add_argument("--checksum", type=Path)
    commands.add_parser("demo", help="run three checks using synthetic files")
    arguments = parser.parse_args()
    if arguments.command == "demo":
        return demo()
    return check(arguments.archive, arguments.max_age_hours, arguments.checksum)


if __name__ == "__main__":
    raise SystemExit(main())
