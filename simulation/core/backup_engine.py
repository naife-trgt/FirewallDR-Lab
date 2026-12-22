import hashlib
import hmac
import json
import os
import re
import stat
from datetime import datetime, timezone
from pathlib import Path
from tempfile import TemporaryDirectory
from threading import Lock
from time import perf_counter
from uuid import uuid4

from simulation.core.config_serializer import serialize_configuration
from simulation.core.encryption_engine import (
    ITERATIONS, MAGIC, MAX_PAYLOAD, NONCE_SIZE, SALT_SIZE, decrypt_data, encrypt_data,
)
from simulation.core.network_config import DEFAULT_RULES


DEFAULT_ARCHIVE = Path(__file__).resolve().parents[1] / "runtime" / "backups"
BACKUP_ID = re.compile(r"[0-9]{8}_[0-9]{6}_[0-9]{6}_[a-f0-9]{12}")
ENVELOPE_SIZE = len(MAGIC) + SALT_SIZE + NONCE_SIZE + 16
MAX_BACKUPS = 200
_ARCHIVE_WRITE_LOCK = Lock()
METADATA_FIELDS = {
    "schema_version", "environment", "backup_id", "created_at", "filename", "encryption",
    "key_derivation", "kdf_iterations", "sha256", "size_bytes", "original_size_bytes",
    "rule_count", "restore_tested",
}


def _unique_fields(pairs):
    values = dict(pairs)
    if len(values) != len(pairs):
        raise ValueError("Duplicate archive metadata field")
    return values


def reject_link(path):
    for part in (path, *path.parents):
        if part.is_symlink() or part.is_junction():
            raise ValueError("Archive links are not allowed")


def read_regular(path, limit):
    reject_link(path)
    before = path.lstat()
    if not stat.S_ISREG(before.st_mode) or before.st_nlink != 1:
        raise ValueError("Invalid archive file")
    flags = os.O_RDONLY | getattr(os, "O_BINARY", 0) | getattr(os, "O_NOFOLLOW", 0)
    with os.fdopen(os.open(path, flags), "rb") as file:
        if not os.path.samestat(before, os.fstat(file.fileno())):
            raise ValueError("Archive file changed during opening")
        data = file.read(limit + 1)
    if len(data) > limit:
        raise ValueError("Archive file is too large")
    return data


class BackupEngine:
    def __init__(self, archive_dir=None):
        self.archive_dir = Path(archive_dir or DEFAULT_ARCHIVE).absolute()
        reject_link(self.archive_dir)
        self.archive_dir.mkdir(parents=True, exist_ok=True, mode=0o700)

    @staticmethod
    def calculate_sha256(data):
        return hashlib.sha256(data).hexdigest()

    @staticmethod
    def write_exclusive(path, data):
        with os.fdopen(os.open(path, os.O_WRONLY | os.O_CREAT | os.O_EXCL
                               | getattr(os, "O_BINARY", 0), 0o600), "wb") as file:
            file.write(data)
            file.flush()
            os.fsync(file.fileno())

    def create_backup(self, firewall, password):
        if not firewall.online or tuple(firewall.rules) != DEFAULT_RULES or not all(
            firewall.interfaces.values()
        ):
            raise RuntimeError("Healthy baseline required for backup")
        with _ARCHIVE_WRITE_LOCK:
            return self._create_backup(firewall, password)

    def _create_backup(self, firewall, password):
        reject_link(self.archive_dir)
        if sum(1 for _ in self._entries()) >= MAX_BACKUPS:
            raise RuntimeError("Archive capacity reached")

        start = perf_counter()
        created_at = datetime.now(timezone.utc)
        backup_id = created_at.strftime("%Y%m%d_%H%M%S_%f_") + uuid4().hex[:12]
        xml_data = serialize_configuration(firewall, created_at=created_at)
        encrypted = encrypt_data(xml_data, password)
        metadata = {
            "schema_version": 1,
            "environment": "simulation",
            "backup_id": backup_id,
            "created_at": created_at.isoformat(),
            "filename": "backup.enc",
            "encryption": "AES-256-GCM",
            "key_derivation": "PBKDF2-HMAC-SHA256",
            "kdf_iterations": ITERATIONS,
            "sha256": self.calculate_sha256(encrypted),
            "size_bytes": len(encrypted),
            "original_size_bytes": len(xml_data),
            "rule_count": len(firewall.rules),
            "restore_tested": False,
        }
        with TemporaryDirectory(dir=self.archive_dir, prefix=".staging-") as staging:
            directory = Path(staging) / backup_id
            directory.mkdir(mode=0o700)
            self.write_exclusive(directory / "backup.enc", encrypted)
            self.write_exclusive(
                directory / "metadata.json", json.dumps(metadata, indent=4).encode("utf-8")
            )
            checks, _, _ = self._inspect(directory)
            if not all(checks.values()):
                raise RuntimeError("Backup verification failed")
            directory.rename(self.get_backup_directory(backup_id))

        return {**metadata, "status": "PASSED",
                "duration_seconds": round(perf_counter() - start, 6)}

    def get_backup_directory(self, backup_id):
        if not isinstance(backup_id, str) or not BACKUP_ID.fullmatch(backup_id):
            raise ValueError("Invalid backup ID")
        directory = self.archive_dir / backup_id
        reject_link(directory)
        return directory

    @staticmethod
    def _valid_metadata(metadata):
        if not isinstance(metadata, dict) or metadata.keys() != METADATA_FIELDS:
            return False
        if any(type(metadata.get(key)) is not int for key in (
            "schema_version", "size_bytes", "original_size_bytes", "rule_count",
            "kdf_iterations",
        )):
            return False
        try:
            created = datetime.fromisoformat(metadata["created_at"])
        except (KeyError, TypeError, ValueError):
            return False
        digest = metadata.get("sha256")
        return (
            created.utcoffset() == timezone.utc.utcoffset(None)
            and metadata["backup_id"].startswith(created.strftime("%Y%m%d_%H%M%S_%f_"))
            and metadata["schema_version"] == 1
            and metadata.get("environment") == "simulation"
            and metadata.get("encryption") == "AES-256-GCM"
            and metadata.get("key_derivation") == "PBKDF2-HMAC-SHA256"
            and metadata["kdf_iterations"] == ITERATIONS
            and metadata["size_bytes"] == metadata["original_size_bytes"] + ENVELOPE_SIZE
            and 0 < metadata["original_size_bytes"] <= MAX_PAYLOAD
            and 0 <= metadata["rule_count"] <= len(DEFAULT_RULES)
            and type(metadata.get("restore_tested")) is bool
            and isinstance(digest, str) and re.fullmatch(r"[a-f0-9]{64}", digest) is not None
        )

    def _inspect(self, directory):
        metadata = json.loads(read_regular(directory / "metadata.json", 65536),
                              object_pairs_hook=_unique_fields)
        encrypted = read_regular(directory / "backup.enc", MAX_PAYLOAD + ENVELOPE_SIZE)
        if not isinstance(metadata, dict) or metadata.get("backup_id") != directory.name:
            raise ValueError("Archive metadata does not match backup ID")
        schema = self._valid_metadata(metadata)
        checks = {
            "metadata_schema": schema,
            "filename_match": metadata.get("filename") == "backup.enc",
            "size_match": metadata.get("size_bytes") == len(encrypted),
            "sha256_match": schema and hmac.compare_digest(
                metadata["sha256"], self.calculate_sha256(encrypted)
            ),
            "encrypted_format": encrypted.startswith(MAGIC) and len(encrypted) > ENVELOPE_SIZE,
        }
        return checks, metadata, encrypted

    def _entries(self):
        reject_link(self.archive_dir)
        return (entry.name for entry in self.archive_dir.iterdir() if BACKUP_ID.fullmatch(entry.name))

    def discover(self):
        valid, invalid = [], []
        for backup_id in self._entries():
            result = self.verify_backup(backup_id)
            if result["valid"]:
                valid.append(result["metadata"])
            else:
                invalid.append(backup_id)
        valid.sort(key=lambda item: item["backup_id"], reverse=True)
        return valid, sorted(invalid, reverse=True)

    def verify_backup(self, backup_id):
        try:
            checks, metadata, _ = self._inspect(self.get_backup_directory(backup_id))
            return {"backup_id": backup_id, "valid": all(checks.values()),
                    "checks": checks, "metadata": metadata}
        except (OSError, ValueError, RecursionError) as error:
            return {"backup_id": backup_id, "valid": False,
                    "checks": {"readable_archive": False}, "error": type(error).__name__}

    def read_verified(self, backup_id):
        checks, metadata, encrypted = self._inspect(self.get_backup_directory(backup_id))
        if not all(checks.values()):
            raise ValueError("Backup integrity check failed")
        return metadata, encrypted

    def read_backup(self, backup_id, password):
        _, encrypted = self.read_verified(backup_id)
        return decrypt_data(encrypted, password)

