"""Local interactive configuration. Never use live keys or share secrets."""
from getpass import getpass, GetPassWarning
from pathlib import Path
import os
import re
import secrets
import shutil
import tempfile
import warnings

from dotenv import dotenv_values, set_key

ROOT = Path(__file__).resolve().parents[2]


def configure(path, key_id, key_secret, *, environ=None):
    environ = os.environ if environ is None else environ
    if not re.fullmatch(r"rzp_test_[A-Za-z0-9]+", key_id):
        raise ValueError("Enter a Razorpay Test Mode key ID starting with rzp_test_.")
    if not key_secret or "${" in key_secret or not key_secret.isprintable() or any(c.isspace() for c in key_secret):
        raise ValueError("Enter a valid, non-empty Test Mode key secret.")
    path = Path(path)
    if path.is_symlink():
        raise ValueError("The .env file is a symlink. Configure it manually.")
    values = dotenv_values(path, interpolate=False) if path.exists() else {}
    env = environ.get("PARKSHARE_ENV", values.get("PARKSHARE_ENV") or "development")
    if env != "development":
        raise ValueError("Test checkout is available only in a development environment.")
    webhook = values.get("RAZORPAY_WEBHOOK_SECRET") or ""
    if not webhook or webhook == key_secret:
        webhook = secrets.token_urlsafe(32)
    updates = {
        "PARKSHARE_PAYMENT_MODE": "razorpay_test",
        "RAZORPAY_KEY_ID": key_id,
        "RAZORPAY_KEY_SECRET": key_secret,
        "RAZORPAY_WEBHOOK_SECRET": webhook,
    }
    for key, expected in updates.items():
        if key in environ and environ[key] != expected:
            raise ValueError(f"{key} is overridden by your shell environment. Remove that override first.")
    # Work in a private temporary directory, then atomically replace the local
    # ignored file. If writing fails, preserve the original .env.
    with tempfile.TemporaryDirectory(prefix=".env.configure-", dir=path.parent) as temp:
        staged = Path(temp) / ".env"
        if path.exists():
            shutil.copyfile(path, staged)
        else:
            staged.touch()
        staged.chmod(0o600)
        for key, value in updates.items():
            set_key(staged, key, value, quote_mode="always")
        os.replace(staged, path)


def main():
    path = ROOT / ".env"
    print("Use a key from https://dashboard.razorpay.com/ in Test Mode.")
    print("No money is collected. Credentials stay in the local, Git-ignored .env file.")
    try:
        key_id = input("Test key ID: ").strip()
        # Refuse a terminal where secret entry would be echoed.
        with warnings.catch_warnings():
            warnings.simplefilter("error", GetPassWarning)
            key_secret = getpass("Test key secret (hidden): ")
        configure(path, key_id, key_secret)
    except (ValueError, OSError, EOFError, KeyboardInterrupt, GetPassWarning) as exc:
        print("Setup not saved. " + (str(exc) if isinstance(exc, ValueError) else "Check your terminal and .env permissions."))
        return 1
    print("Test Mode saved. Restart ParkShare to use hosted Razorpay checkout.")
    print("This verifies configuration format only. Try a test transaction to validate your keys.")
    return 0


if __name__ == "__main__":
    raise SystemExit(main())
