"""Manage Atlas secrets in the operating-system keyring without printing them."""

from __future__ import annotations

import argparse
import getpass
import os
import sys

ALLOWED_SECRETS = (
    "ATLAS_EMAIL_PASSWORD",
    "ATLAS_IPINFO_TOKEN",
    "ATLAS_PORCUPINE_ACCESS_KEY",
    "ATLAS_WEATHER_API_KEY",
)


def _keyring():
    try:
        import keyring
    except ImportError as error:
        raise RuntimeError("Install Atlas with: pip install -e '.[keyring]'") from error
    return keyring


def main(argv: list[str] | None = None) -> int:
    parser = argparse.ArgumentParser(description="Store Atlas secrets in the system keyring")
    parser.add_argument("action", choices=("set", "delete", "status"))
    parser.add_argument("name", choices=ALLOWED_SECRETS, nargs="?")
    args = parser.parse_args(argv)
    if args.action != "status" and not args.name:
        parser.error("set and delete require a secret name")
    service = os.getenv("ATLAS_KEYRING_SERVICE", "atlas-local-assistant")
    try:
        keyring = _keyring()
        if args.action == "set":
            value = getpass.getpass(f"Value for {args.name}: ")
            if not value:
                raise ValueError("Secret cannot be empty")
            keyring.set_password(service, args.name, value)
            print(f"Stored {args.name}.")
        elif args.action == "delete":
            keyring.delete_password(service, args.name)
            print(f"Deleted {args.name}.")
        else:
            for name in ALLOWED_SECRETS:
                present = keyring.get_password(service, name) is not None
                print(f"{name}: {'stored' if present else 'missing'}")
    except Exception as error:
        print(f"Keyring operation failed: {error}", file=sys.stderr)
        return 1
    return 0


if __name__ == "__main__":
    raise SystemExit(main())
