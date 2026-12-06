"""Sinh file .env với các khóa ngẫu nhiên (không ghi đè nếu đã tồn tại)."""
import pathlib
import secrets

ENV_PATH = pathlib.Path(__file__).resolve().parent.parent / ".env"

KEYS = [
    "POSTGRES_PASSWORD",
    "DB_PASSWORD_ACADEMIC",
    "DB_PASSWORD_FINANCE",
    "DB_PASSWORD_NOTIFICATION",
    "DB_PASSWORD_INTEGRATION",
    "RABBITMQ_ADMIN_PASSWORD",
    "AMQP_PASSWORD_ACADEMIC",
    "AMQP_PASSWORD_INTEGRATION",
    "AMQP_PASSWORD_FINANCE",
    "AMQP_PASSWORD_NOTIFICATION",
    "JWT_SECRET",
    "API_KEY_SERVICE",
]

if __name__ == "__main__":
    if ENV_PATH.exists():
        print(".env đã tồn tại")
    else:
        lines = [f"{k}={secrets.token_hex(16)}" for k in KEYS]
        ENV_PATH.write_text("\n".join(lines) + "\n", encoding="utf-8")
        print(f"Đã tạo {ENV_PATH}")
