import os
import stat
from pathlib import Path

print("=== FIREWALLDR CREDENTIAL ACCESS TEST ===")

directory = os.environ.get("CREDENTIALS_DIRECTORY")

if not directory:
    raise RuntimeError(
        "Systemd credentials directory unavailable"
    )

root = Path(directory)

account_path = root / "pfsense_password"
backup_path = root / "backup_password"

account = account_path.read_bytes()
backup = backup_path.read_bytes()

checks = {
    "Non-root execution":
        os.geteuid() != 0,

    "Credentials directory available":
        root.is_dir(),

    "Account credential available":
        bool(account),

    "Backup credential available":
        bool(backup),

    "Backup password policy":
        len(backup.decode("utf-8")) >= 16,

    "Credentials are different":
        account != backup,

    "Account credential read-only":
        not bool(
            account_path.stat().st_mode
            & (stat.S_IWUSR | stat.S_IWGRP | stat.S_IWOTH)
        ),

    "Backup credential read-only":
        not bool(
            backup_path.stat().st_mode
            & (stat.S_IWUSR | stat.S_IWGRP | stat.S_IWOTH)
        )
}

for name, passed in checks.items():
    print(name + ":", "PASSED" if passed else "FAILED")

status = all(checks.values())

print("\nTotal Checks:", len(checks))
print("Passed:", sum(checks.values()))
print("Failed:", len(checks) - sum(checks.values()))

print(
    "CREDENTIAL ACCESS:",
    "PASSED" if status else "FAILED"
)

raise SystemExit(0 if status else 1)
