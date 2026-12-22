import requests
import getpass
import time
from pathlib import Path
from html.parser import HTMLParser

BASE_URL = "https://pfSense-6b243bf996b40"
CERT_PATH = Path.home() / "FirewallDR_Agent/certs/pfsense.crt"
USERNAME = "backupagent"


class LoginParser(HTMLParser):
    def __init__(self):
        super().__init__()
        self.csrf = None
        self.login_value = "Sign In"

    def handle_starttag(self, tag, attrs):
        attrs = dict(attrs)

        if tag == "input":
            if attrs.get("name") == "__csrf_magic":
                self.csrf = attrs.get("value")

            if attrs.get("name") == "login":
                self.login_value = attrs.get("value") or "Sign In"


def main():
    print("=== FIREWALLDR SECURE LOGIN ===")

    password = getpass.getpass("Backup agent password: ")
    start = time.perf_counter()

    try:
        with requests.Session() as session:
            session.trust_env = False
            session.verify = str(CERT_PATH)

            response = session.get(
                BASE_URL + "/",
                timeout=15,
                allow_redirects=False
            )
            response.raise_for_status()

            parser = LoginParser()
            parser.feed(response.text)

            if response.status_code != 200 or not parser.csrf:
                raise RuntimeError("Login form unavailable")

            if "passwordfld" not in response.text:
                raise RuntimeError("Unexpected login page")

            print("TLS Verification: PASSED")
            print("CSRF Token Retrieval: PASSED")

            payload = {
                "__csrf_magic": parser.csrf,
                "usernamefld": USERNAME,
                "passwordfld": password,
                "login": parser.login_value
            }

            login_response = session.post(
                BASE_URL + "/",
                data=payload,
                headers={
                    "Referer": BASE_URL + "/",
                    "Origin": BASE_URL
                },
                timeout=15,
                allow_redirects=False
            )

            print("Login HTTP Status:", login_response.status_code)

            backup_response = session.get(
                BASE_URL + "/diag_backup.php",
                timeout=15,
                allow_redirects=False
            )

            print("Backup Page HTTP Status:",
                  backup_response.status_code)

            html = backup_response.text.lower()

            if (
                backup_response.status_code == 200
                and "passwordfld" not in html
                and "backuparea" in html
                and "download" in html
            ):
                print("Authentication: PASSED")
                print("Backup Page Access: PASSED")
                print("SECURE LOGIN: PASSED")
            else:
                print("SECURE LOGIN: CHECK REQUIRED")

            elapsed = time.perf_counter() - start
            print("Duration:", round(elapsed, 3), "seconds")

    except (requests.RequestException, RuntimeError) as exc:
        print("SECURE LOGIN: FAILED")
        print("Error:", exc)


if __name__ == "__main__":
    main()
