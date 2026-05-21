from __future__ import annotations

import argparse
import getpass
from pathlib import Path

from garminconnect import Garmin

from .garmin_client import default_token_dir


def main() -> None:
    parser = argparse.ArgumentParser(
        prog="garmin-workout-auth",
        description="Authenticate once with Garmin Connect and store reusable local tokens.",
    )
    parser.add_argument(
        "--token-dir",
        type=Path,
        default=default_token_dir(),
        help="Directory where Garmin tokens should be stored.",
    )
    parser.add_argument(
        "--cn",
        action="store_true",
        help="Use Garmin China endpoints.",
    )
    args = parser.parse_args()

    token_dir = args.token_dir.expanduser()
    token_dir.mkdir(parents=True, exist_ok=True)
    token_dir.chmod(0o700)

    email = input("Garmin email: ").strip()
    password = getpass.getpass("Garmin password: ")

    def prompt_mfa() -> str:
        return input("Garmin MFA code: ").strip()

    client = Garmin(email, password, is_cn=args.cn, prompt_mfa=prompt_mfa)
    client.login(str(token_dir))
    print(f"Garmin tokens saved in {token_dir}")
    print("Do not put your Garmin password in MCP client configuration.")


if __name__ == "__main__":
    main()
