import requests
import getpass
import importlib
from html.parser import HTMLParser

login = importlib.import_module("01_secure_login")

BASE = login.BASE_URL
CERT = login.CERT_PATH
TIMEOUT = (5, 30)


class BackupInspector(HTMLParser):
    def handle_starttag(self, tag, attrs):
        a = dict(attrs)

        if tag == "form":
            print("FORM:", a.get("method"), a.get("action"))

        elif tag in ("input", "select", "button"):
            print(
                tag.upper(),
                "name:", a.get("name"),
                "| type:", a.get("type"),
                "| checked:", "checked" in a
            )

        elif tag == "option":
            print("OPTION:", a.get("value"))


def main():
    print("=== BACKUP FORM AUDIT ===")
    password = getpass.getpass("Backup agent password: ")

    with requests.Session() as s:
        s.trust_env = False
        s.verify = str(CERT)

        print("[1] Retrieving login page...", flush=True)

        page = s.get(
            BASE + "/",
            timeout=TIMEOUT,
            allow_redirects=False
        )
        page.raise_for_status()

        parser = login.LoginParser()
        parser.feed(page.text)

        if (
            page.status_code != 200
            or not parser.csrf
            or "passwordfld" not in page.text
        ):
            raise RuntimeError("Login form unavailable")

        print("[2] Authenticating...", flush=True)

        result = s.post(
            BASE + "/",
            data={
                "__csrf_magic": parser.csrf,
                "usernamefld": login.USERNAME,
                "passwordfld": password,
                "login": parser.login_value
            },
            headers={
                "Referer": BASE + "/",
                "Origin": BASE
            },
            timeout=TIMEOUT,
            allow_redirects=False
        )

        print("Login HTTP Status:", result.status_code)

        if result.status_code != 302:
            raise RuntimeError("Unexpected login response")

        print("[3] Retrieving backup page...", flush=True)

        backup = s.get(
            BASE + "/diag_backup.php",
            timeout=TIMEOUT,
            allow_redirects=False
        )

        print("Backup HTTP Status:", backup.status_code)

        html = backup.text.lower()

        if (
            backup.status_code != 200
            or "passwordfld" in html
            or "backuparea" not in html
        ):
            raise RuntimeError("Backup page unavailable")

        print("[4] Inspecting backup form...", flush=True)
        print("=== BACKUP FORM FIELDS ===")

        BackupInspector().feed(backup.text)

        print("BACKUP FORM AUDIT: PASSED")


if __name__ == "__main__":
    try:
        main()
    except (requests.RequestException, RuntimeError) as e:
        print("BACKUP FORM AUDIT: FAILED")
        print("Error:", e)
        raise SystemExit(1)
