"""scripts/load_test.py: kiểm thử tải TC-10 (NFR-01, NFR-02) trên hệ thống thật chạy bằng docker compose.

Mỗi đợt gửi N đăng ký đồng thời (mỗi sinh viên một JWT riêng, vì sinh viên chỉ đăng ký cho chính mình),
rồi đọc TransactionLog qua GET /transactions/{id} để đo hai đại lượng:
  * HTTP: thời gian phản hồi POST /registrations của Academic (đo ở client).
  * Đầu cuối: từ chặng OUTBOX_WRITTEN tới NOTIFICATION_SENT của cùng transactionId (đồng hồ phía server).

Ví dụ:
    python scripts/load_test.py --loads 100 500 --start 101
Sinh viên dùng lần lượt SV101…SV200 cho đợt 100, SV201…SV700 cho đợt 500. Một sinh viên chỉ đăng ký được
một lần cho cùng học phần, nên chạy lại thì đổi --start hoặc dựng lại dữ liệu (docker compose down -v && up).
Cần: httpx, PyJWT; matplotlib nếu muốn vẽ biểu đồ.
"""
import argparse
import asyncio
import csv
import json
import pathlib
import statistics
import time
from datetime import datetime

import httpx
import jwt

ROOT = pathlib.Path(__file__).resolve().parent.parent


def load_secret() -> str:
    for line in (ROOT / ".env").read_text(encoding="utf-8").splitlines():
        if line.startswith("JWT_SECRET="):
            return line.split("=", 1)[1].strip()
    raise SystemExit("Không tìm thấy JWT_SECRET trong .env")


def token(secret: str, role: str, sub: str) -> str:
    now = int(time.time())
    return jwt.encode({"sub": sub, "role": role, "iat": now, "exp": now + 3600}, secret, algorithm="HS256")


def parse_ts(value: str) -> datetime:
    return datetime.fromisoformat(value.replace("Z", "+00:00"))


def stats(values: list[float]) -> dict:
    if not values:
        return {"count": 0}
    ordered = sorted(values)

    def pct(p: float) -> float:
        return ordered[min(len(ordered) - 1, max(0, round(p / 100 * len(ordered)) - 1))]

    return {"count": len(ordered), "min": ordered[0], "mean": statistics.fmean(ordered), "p50": pct(50),
            "p95": pct(95), "p99": pct(99), "max": ordered[-1],
            "under_1s_pct": 100 * sum(v < 1.0 for v in ordered) / len(ordered)}


async def register(client: httpx.AsyncClient, url: str, tok: str, student_id: str, args) -> dict:
    body = {"studentId": student_id, "semester": args.semester, "courseIds": args.courses}
    started = time.perf_counter()
    try:
        resp = await client.post(f"{url}/registrations", json=body, headers={"Authorization": f"Bearer {tok}"})
        elapsed = time.perf_counter() - started
        data = resp.json() if resp.headers.get("content-type", "").startswith("application/json") else {}
        return {"studentId": student_id, "httpStatus": resp.status_code, "httpSeconds": elapsed,
                "transactionId": data.get("transactionId"), "error": None if resp.is_success else str(data)[:200]}
    except httpx.HTTPError as exc:
        return {"studentId": student_id, "httpStatus": None, "httpSeconds": time.perf_counter() - started,
                "transactionId": None, "error": f"{type(exc).__name__}: {exc}"[:200]}


async def wait_notified(client: httpx.AsyncClient, url: str, admin: str, rows: list[dict], timeout_s: float) -> None:
    """Hỏi lại các giao dịch chưa xong cho tới khi có NOTIFICATION_SENT, vào DLQ hoặc hết thời gian chờ."""
    pending = {r["transactionId"]: r for r in rows if r["transactionId"]}
    deadline = time.monotonic() + timeout_s
    limit = asyncio.Semaphore(20)

    async def check(trx: str) -> None:
        try:
            async with limit:
                resp = await client.get(f"{url}/transactions/{trx}",
                                        headers={"Authorization": f"Bearer {admin}"})
        except httpx.HTTPError:  # server bận thì hỏi lại ở vòng sau, không làm hỏng cả lần đo
            return
        if resp.status_code != 200:
            return
        view = resp.json()
        first = {}
        for step in view["steps"]:
            first.setdefault(step["step"], parse_ts(step["loggedAt"]))
        row = pending[trx]
        row["finalStatus"] = view["status"]
        if "OUTBOX_WRITTEN" in first and "NOTIFICATION_SENT" in first:
            row["outboxAt"] = first["OUTBOX_WRITTEN"].isoformat()
            row["notifiedAt"] = first["NOTIFICATION_SENT"].isoformat()
            row["e2eSeconds"] = (first["NOTIFICATION_SENT"] - first["OUTBOX_WRITTEN"]).total_seconds()
        if view["status"] in ("NOTIFIED", "IN_DLQ", "NOTIFICATION_FAILED", "MANUAL_REVIEW"):
            pending.pop(trx, None)

    while pending and time.monotonic() < deadline:
        await asyncio.gather(*(check(t) for t in list(pending)))
        if pending:
            await asyncio.sleep(1.0)
    for row in pending.values():
        row.setdefault("finalStatus", "TIMEOUT")


async def run_load(n: int, first_student: int, secret: str, args) -> dict:
    students = [f"SV{i:03d}" for i in range(first_student, first_student + n)]
    tokens = {s: token(secret, "STUDENT", s) for s in students}
    admin = token(secret, "INTEGRATION_ADMIN", "load-test")
    limits = httpx.Limits(max_connections=n, max_keepalive_connections=n)
    async with httpx.AsyncClient(timeout=args.http_timeout, limits=limits) as client:
        print(f"[{n}] gửi {n} đăng ký đồng thời ({students[0]}…{students[-1]})", flush=True)
        started = time.perf_counter()
        rows = await asyncio.gather(*(register(client, args.academic, tokens[s], s, args) for s in students))
        burst = time.perf_counter() - started
        ok = [r for r in rows if r["httpStatus"] == 201]
        print(f"[{n}] HTTP xong sau {burst:.2f}s: {len(ok)}/{n} thành công; chờ luồng đầu cuối…", flush=True)
        await wait_notified(client, args.integration, admin, ok, args.e2e_timeout)

    notified = [r for r in ok if r.get("e2eSeconds") is not None]
    window = None
    if notified:
        window = (max(parse_ts(r["notifiedAt"]) for r in notified)
                  - min(parse_ts(r["outboxAt"]) for r in notified)).total_seconds()
    statuses: dict[str, int] = {}
    for r in rows:
        key = str(r.get("finalStatus") or f"HTTP_{r['httpStatus']}")
        statuses[key] = statuses.get(key, 0) + 1
    summary = {
        "load": n, "students": f"{students[0]}..{students[-1]}", "courses": args.courses,
        "http_ok": len(ok), "http_failed": n - len(ok), "notified": len(notified),
        "final_status_counts": statuses, "burst_wall_seconds": burst,
        "e2e_window_seconds": window,
        "throughput_per_s": (len(notified) / window) if window else None,
        "http_seconds": stats([r["httpSeconds"] for r in ok]),
        "e2e_seconds": stats([r["e2eSeconds"] for r in notified]),
    }
    return {"summary": summary, "rows": rows}


def write_outputs(results: list[dict], out: pathlib.Path, meta: dict) -> None:
    out.mkdir(parents=True, exist_ok=True)
    (out / "load_test_summary.json").write_text(
        json.dumps({"meta": meta, "results": [r["summary"] for r in results]}, ensure_ascii=False, indent=2),
        encoding="utf-8")
    fields = ["load", "studentId", "httpStatus", "httpSeconds", "transactionId", "finalStatus",
              "outboxAt", "notifiedAt", "e2eSeconds", "error"]
    with (out / "load_test_requests.csv").open("w", newline="", encoding="utf-8-sig") as handle:
        writer = csv.DictWriter(handle, fieldnames=fields, extrasaction="ignore")
        writer.writeheader()
        for result in results:
            for row in result["rows"]:
                writer.writerow({"load": result["summary"]["load"], **row})
    try:
        plot(results, out)
    except ImportError:
        print("Chưa cài matplotlib: bỏ qua biểu đồ")


def plot(results: list[dict], out: pathlib.Path) -> None:
    import matplotlib
    matplotlib.use("Agg")
    import matplotlib.pyplot as plt

    loads = [r["summary"]["load"] for r in results]
    http = [[x["httpSeconds"] for x in r["rows"] if x["httpStatus"] == 201] for r in results]
    e2e = [[x["e2eSeconds"] for x in r["rows"] if x.get("e2eSeconds") is not None] for r in results]
    colors = ["#2a6fdb", "#e07b39", "#3a9d5d", "#8e5bd0"]

    fig, axes = plt.subplots(1, 2, figsize=(12, 4.8))
    for ax, data, title in ((axes[0], http, "Thời gian phản hồi HTTP (POST /registrations)"),
                            (axes[1], e2e, "Thời gian đầu cuối (OUTBOX_WRITTEN → NOTIFICATION_SENT)")):
        parts = ax.boxplot(data, tick_labels=[f"{n} đồng thời" for n in loads], showfliers=True,
                           patch_artist=True, widths=0.5)
        for patch, color in zip(parts["boxes"], colors):
            patch.set_facecolor(color)
            patch.set_alpha(0.35)
        ax.axhline(1.0, color="#c0392b", linestyle="--", linewidth=1, label="Mục tiêu NFR-01: 1 giây")
        ax.set_title(title, fontsize=10)
        ax.set_ylabel("giây")
        ax.grid(axis="y", alpha=0.3)
        ax.legend(loc="upper left", fontsize=8)
    fig.suptitle("TC-10 – Kiểm thử tải đăng ký học phần đồng thời", fontsize=12)
    fig.tight_layout()
    fig.savefig(out / "load_test_boxplot.png", dpi=150)
    plt.close(fig)

    fig, ax = plt.subplots(figsize=(8, 4.8))
    width = 0.35
    xs = range(len(loads))
    for offset, key, label in ((-width / 2, "http_seconds", "HTTP"), (width / 2, "e2e_seconds", "Đầu cuối")):
        p50 = [r["summary"][key].get("p50", 0) for r in results]
        p95 = [r["summary"][key].get("p95", 0) for r in results]
        pos = [x + offset for x in xs]
        ax.bar(pos, p95, width, alpha=0.35, label=f"{label} p95")
        ax.bar(pos, p50, width, alpha=0.9, label=f"{label} p50")
        for x, a, b in zip(pos, p50, p95):
            ax.text(x, b, f"{b:.2f}", ha="center", va="bottom", fontsize=8)
            ax.text(x, a / 2, f"{a:.2f}", ha="center", va="center", fontsize=8, color="white")
    ax.axhline(1.0, color="#c0392b", linestyle="--", linewidth=1, label="Mục tiêu 1 giây")
    ax.set_xticks(list(xs), [f"{n} đồng thời" for n in loads])
    ax.set_ylabel("giây")
    ax.set_title("p50 / p95 theo mức tải")
    ax.grid(axis="y", alpha=0.3)
    ax.legend(fontsize=8)
    fig.tight_layout()
    fig.savefig(out / "load_test_percentiles.png", dpi=150)
    plt.close(fig)


def main() -> None:
    parser = argparse.ArgumentParser(description=__doc__, formatter_class=argparse.RawDescriptionHelpFormatter)
    parser.add_argument("--loads", type=int, nargs="+", default=[100, 500])
    parser.add_argument("--start", type=int, default=101, help="số thứ tự sinh viên đầu tiên (SVxxx)")
    parser.add_argument("--courses", nargs="+", default=["IT101", "IT102"])
    parser.add_argument("--semester", default="2026-1")
    parser.add_argument("--academic", default="http://localhost:8001")
    parser.add_argument("--integration", default="http://localhost:8004")
    parser.add_argument("--http-timeout", type=float, default=60)
    parser.add_argument("--e2e-timeout", type=float, default=300)
    parser.add_argument("--pause", type=float, default=10, help="nghỉ giữa các đợt (giây)")
    parser.add_argument("--out", default=str(ROOT / "docs" / "ket-qua"))
    args = parser.parse_args()

    secret = load_secret()
    results, next_student = [], args.start
    for i, n in enumerate(args.loads):
        if i:
            time.sleep(args.pause)
        results.append(asyncio.run(run_load(n, next_student, secret, args)))
        next_student += n
        s = results[-1]["summary"]
        print(json.dumps({k: s[k] for k in ("load", "http_ok", "notified", "final_status_counts",
                                            "e2e_window_seconds", "throughput_per_s")}, ensure_ascii=False))
        print("  HTTP  :", {k: round(v, 3) for k, v in s["http_seconds"].items()})
        print("  E2E   :", {k: round(v, 3) for k, v in s["e2e_seconds"].items()})
    meta = {"startedAt": datetime.now().astimezone().isoformat(timespec="seconds"),
            "courses": args.courses, "semester": args.semester, "loads": args.loads, "firstStudent": args.start}
    write_outputs(results, pathlib.Path(args.out), meta)
    print(f"Đã ghi kết quả vào {args.out}")


if __name__ == "__main__":
    main()
