"""infra/broker-init/broker_init.py: tạo user, quyền, exchange, queue, binding từ topology.json."""
import base64
import json
import os
import time
import urllib.error
import urllib.parse
import urllib.request

API = os.environ["RABBITMQ_API"]
AUTH = base64.b64encode(
    f"{os.environ['RABBITMQ_ADMIN_USER']}:{os.environ['RABBITMQ_ADMIN_PASSWORD']}".encode()
).decode()
VHOST = urllib.parse.quote("/", safe="")


def call(method: str, path: str, body: dict | None = None) -> None:
    request = urllib.request.Request(
        f"{API}{path}",
        method=method,
        data=json.dumps(body).encode() if body is not None else None,
        headers={"Authorization": f"Basic {AUTH}", "Content-Type": "application/json"},
    )
    with urllib.request.urlopen(request, timeout=10) as response:
        response.read()


def wait_for_api(attempts: int = 60, delay_s: float = 2.0) -> None:
    """Healthcheck ping của RabbitMQ có thể báo healthy trước khi plugin management mở cổng HTTP."""
    for attempt in range(1, attempts + 1):
        try:
            call("GET", "/overview")
            return
        except (urllib.error.URLError, ConnectionError, TimeoutError) as exc:
            print(f"management API chưa sẵn sàng ({attempt}/{attempts}): {exc}", flush=True)
            time.sleep(delay_s)
    raise SystemExit("management API không phản hồi")


def main() -> None:
    wait_for_api()
    with open("/app/topology.json", encoding="utf-8") as handle:
        topology = json.load(handle)
    for user in topology["users"]:
        call("PUT", f"/users/{user['name']}",
             {"password": os.environ[user["password_env"]], "tags": ""})
        call("PUT", f"/permissions/{VHOST}/{user['name']}",
             {"configure": user["configure"], "write": user["write"], "read": user["read"]})
    for exchange in topology["exchanges"]:
        call("PUT", f"/exchanges/{VHOST}/{exchange['name']}",
             {"type": exchange["type"], "durable": exchange["durable"]})
    for queue in topology["queues"]:
        call("PUT", f"/queues/{VHOST}/{queue['name']}",
             {"durable": queue["durable"], "auto_delete": False, "arguments": queue["args"]})
    for binding in topology["bindings"]:
        call("POST", f"/bindings/{VHOST}/e/{binding['source']}/q/{binding['destination']}",
             {"routing_key": binding["routing_key"]})
    print("topology applied")


if __name__ == "__main__":
    main()
