import os
import stat
import getpass

from pathlib import Path


def read_credential(directory, name):
    path = directory / name

    if path.is_symlink() or not path.is_file():
        raise RuntimeError(
            f"Invalid credential file: {name}"
        )

    mode = path.stat().st_mode

    if mode & (
        stat.S_IWUSR |
        stat.S_IWGRP |
        stat.S_IWOTH
    ):
        raise RuntimeError(
            f"Credential is writable: {name}"
        )

    with path.open("rb") as f:
        data = f.read(4097)

    if not data or len(data) > 4096:
        raise RuntimeError(
            f"Invalid credential size: {name}"
        )

    return data.decode("utf-8")


def get_credentials(automated=False):
    if automated:
        location = os.environ.get(
            "CREDENTIALS_DIRECTORY"
        )

        if not location:
            raise RuntimeError(
                "Systemd credentials unavailable"
            )

        directory = Path(location)

        account = read_credential(
            directory,
            "pfsense_password"
        )

        backup = read_credential(
            directory,
            "backup_password"
        )

        mode = "systemd_automated"

    else:
        account = getpass.getpass(
            "pfSense backupagent password: "
        )

        backup = getpass.getpass(
            "XML backup encryption password: "
        )

        confirmation = getpass.getpass(
            "Confirm XML backup password: "
        )

        if backup != confirmation:
            raise RuntimeError(
                "Backup password confirmation failed"
            )

        mode = "scripted_interactive"

    if not account:
        raise RuntimeError(
            "Account credential is empty"
        )

    if len(backup) < 16:
        raise RuntimeError(
            "Backup password must contain "
            "at least 16 characters"
        )

    if account == backup:
        raise RuntimeError(
            "Credentials must be different"
        )

    return account, backup, mode
