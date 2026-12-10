import io
import os
from pathlib import Path
import subprocess
import sys
import tarfile
import tempfile
import time
import unittest

from backup_doctor import digest


class BackupDoctorTests(unittest.TestCase):
    def setUp(self):
        workspace = tempfile.TemporaryDirectory()
        self.addCleanup(workspace.cleanup)
        self.archive = Path(workspace.name) / "nightly backup.tar.gz"
        self.sidecar = self.archive.with_suffix(".gz.sha256")
        with tarfile.open(self.archive, "w:gz") as contents:
            payload = b"example"
            member = tarfile.TarInfo("example.txt")
            member.size = len(payload)
            contents.addfile(member, io.BytesIO(payload))
        self.write_checksum()

    def write_checksum(self, checksum=None):
        self.sidecar.write_text(
            f"{checksum or digest(self.archive)}  {self.archive}\n", encoding="ascii"
        )

    def cli(self, *arguments):
        return subprocess.run(
            [sys.executable, "-m", "backup_doctor", "check", str(self.archive), *arguments],
            capture_output=True, text=True,
        )

    def test_healthy_with_spaces_and_absolute_path(self):
        result = self.cli()
        self.assertEqual(result.returncode, 0, result.stdout + result.stderr)
        self.assertEqual(result.stdout.count("PASS"), 3)

    def test_stale(self):
        old = time.time() - 72 * 3600
        os.utime(self.archive, (old, old))
        result = self.cli()
        self.assertEqual(result.returncode, 1)
        self.assertIn("Freshness  FAIL", result.stdout)
        self.assertEqual(result.stdout.count("PASS"), 2)

    def test_truncated_gzip_trailer_with_matching_checksum(self):
        data = self.archive.read_bytes()
        self.archive.write_bytes(data[:-5])
        self.write_checksum()
        result = self.cli()
        self.assertEqual(result.returncode, 1)
        self.assertIn("Archive    FAIL", result.stdout)
        self.assertIn("Checksum   PASS", result.stdout)

    def test_mismatched_checksum_on_readable_archive(self):
        self.write_checksum("0" * 64)
        result = self.cli()
        self.assertEqual(result.returncode, 1)
        self.assertIn("Archive    PASS", result.stdout)
        self.assertIn("SHA-256 mismatch", result.stdout)

    def test_missing_and_malformed_sidecars(self):
        self.sidecar.unlink()
        self.assertEqual(self.cli().returncode, 1)
        self.sidecar.write_text("bad checksum\n", encoding="ascii")
        self.assertIn("expected one GNU sha256sum record", self.cli().stdout)

    def test_override_sidecar(self):
        override = self.sidecar.with_name("custom checksum.txt")
        self.sidecar.rename(override)
        self.assertEqual(self.cli("--checksum", str(override)).returncode, 0)

    def test_invalid_age(self):
        self.assertEqual(self.cli("--max-age-hours", "nan").returncode, 2)
