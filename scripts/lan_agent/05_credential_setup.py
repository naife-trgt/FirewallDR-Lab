import os
import getpass
import subprocess

from pathlib import Path

STORE = Path(
    "/etc/credstore.encrypted/firewalldr"
)


def encrypt_credential(name, secret):
    destination = STORE / f"{name}.cred"

    if destination.exists():
        raise RuntimeError(
            f"Credential already exists: {name}"
        )

    subprocess.run(
        [
            "systemd-creds",
            "encrypt",
            "--with-key=host",
            f"--name={name}",
            "-",
            str(destination)
        ],
        input=secret.encode("utf-8"),
        check=True
    )

    destination.chmod(0o600)

    ciphertext = destination.read_bytes()

    recovered = subprocess.run(
        [
            "systemd-creds",
            "decrypt",
            f"--name={name}",
            "--newline=no",
            str(destination),
            "-"
        ],
        capture_output=True,
        check=True
    ).stdout

    if recovered != secret.encode("utf-8"):
        raise RuntimeError(
            "Credential verification failed"
        )

    if not ciphertext:
        raise RuntimeError(
            "Encrypted credential is empty"
        )

    print(f"{name}: PASSED")
    print("Encrypted size:", len(ciphertext), "bytes")
    print("Permissions: 600")


def main():
    if os.geteuid() != 0:
        raise RuntimeError(
            "Run this script using sudo"
        )

    os.umask(0o077)

    print("=== FIREWALLDR CREDENTIAL SETUP ===")

    for name in (
        "pfsense_password",
        "backup_password"
    ):
        if (STORE / f"{name}.cred").exists():
            raise RuntimeError(
                "Existing credentials detected. "
                "Overwrite refused."
            )

    account = getpass.getpass(
        "pfSense backupagent password: "
    )

    account_confirm = getpass.getpass(
        "Confirm pfSense password: "
    )

    if not account or account != account_confirm:
        raise RuntimeError(
            "Account password confirmation failed"
        )

    backup = getpass.getpass(
        "XML backup encryption password: "
    )

    backup_confirm = getpass.getpass(
        "Confirm XML backup password: "
    )

    if backup != backup_confirm:
        raise RuntimeError(
            "Backup password confirmation failed"
        )

    if len(backup) < 16:
        raise RuntimeError(
            "Backup password must contain "
            "at least 16 characters"
        )

    if account == backup:
        raise RuntimeError(
            "Passwords must be different"
        )

    encrypt_credential(
        "pfsense_password",
        account
    )

    encrypt_credential(
        "backup_password",
        backup
    )

    print("\nCREDENTIAL SETUP: PASSED")


if __name__ == "__main__":
    try:
        main()

    except (
        OSError,
        RuntimeError,
        subprocess.SubprocessError
    ) as exc:
        print("CREDENTIAL SETUP: FAILED")
        print("Error:", exc)
        raise SystemExit(1)
