"""Sinh JWT vai trò cho demo (SR-02). Ví dụ: python scripts/make_token.py --role STUDENT --sub SV001"""
import argparse
import os
import pathlib
import time

import jwt


def load_secret() -> str:
    if os.environ.get("JWT_SECRET"):
        return os.environ["JWT_SECRET"]
    env = pathlib.Path(__file__).resolve().parent.parent / ".env"
    for line in env.read_text(encoding="utf-8").splitlines():
        if line.startswith("JWT_SECRET="):
            return line.split("=", 1)[1].strip()
    raise SystemExit("Không tìm thấy JWT_SECRET (chạy make init-env)")


if __name__ == "__main__":
    parser = argparse.ArgumentParser()
    parser.add_argument("--role", required=True,
                        choices=["STUDENT", "ACADEMIC_STAFF", "FINANCE_STAFF", "INTEGRATION_ADMIN"])
    parser.add_argument("--sub", required=True)
    parser.add_argument("--hours", type=int, default=8)
    args = parser.parse_args()
    now = int(time.time())
    print(jwt.encode({"sub": args.sub, "role": args.role, "iat": now, "exp": now + args.hours * 3600},
                     load_secret(), algorithm="HS256"))
