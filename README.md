# Backup Doctor

Backup Doctor checks whether a gzip-compressed tar backup is recent, readable, and matches its SHA-256 checksum. It reads the archive without extracting files.

## Try it

Requires Python 3.11 or newer. From the repository root:

```sh
python3 -m backup_doctor demo
```

The demo creates temporary synthetic backups and reports these results:

| Sample | Freshness | Archive | Checksum |
| --- | --- | --- | --- |
| Healthy | PASS | PASS | PASS |
| Stale | FAIL | PASS | PASS |
| Corrupted | PASS | FAIL | FAIL |

## Check a backup

```sh
python3 -m backup_doctor check "nightly backup.tar.gz" --max-age-hours 48
```

Freshness uses the archive's modification time. By default the checker uses the sidecar next to the archive with a `.sha256` suffix. Pass `--checksum PATH` to use a different sidecar. It must contain a single GNU `sha256sum` record. The tool hashes the archive supplied on the command line and never opens the filename recorded in the sidecar.

Exit codes are `0` when all checks pass, `1` when a backup check fails, and `2` for invalid arguments. A successful check verifies the archive against the supplied digest. An application restore drill is a separate check.

## Run the tests

```sh
python3 -m unittest -v
```
