"""Record sampled availability in UTC, or summarize a complete calendar month."""
import argparse
import calendar
import datetime as dt
import json
import ssl
import time
from pathlib import Path
from urllib.request import urlopen
from zoneinfo import ZoneInfo

UTC = dt.timezone.utc
PATHS = ("/", "/news/", "/api/articles/")


def observe(args):
    context = ssl.create_default_context(cafile=args.ca)
    args.file.parent.mkdir(parents=True, exist_ok=True)
    while True:
        start = time.monotonic()
        stamp = dt.datetime.now(UTC).isoformat()
        statuses = {}
        for path in PATHS:
            try:
                with urlopen(args.origin + path, context=context, timeout=5) as response:
                    statuses[path] = response.status
            except OSError as error:
                statuses[path] = getattr(error, "code", type(error).__name__)
        with args.file.open("a") as log:
            log.write(json.dumps({"utc": stamp, "statuses": statuses}) + "\n")
        time.sleep(max(0, args.interval - (time.monotonic() - start)))


def summarize(args):
    january = dt.date.fromisoformat(args.month + "-01")
    zone = ZoneInfo(args.timezone)
    start = dt.datetime(january.year, january.month, 1, tzinfo=zone)
    end = start + dt.timedelta(days=calendar.monthrange(january.year, january.month)[1])
    rows = [json.loads(line) for line in args.file.read_text().splitlines() if line]
    buckets = {}
    for row in rows:
        stamp = dt.datetime.fromisoformat(row["utc"])
        if start <= stamp < end:
            bucket = int((stamp - start).total_seconds() // args.interval)
            ok = all(row["statuses"].get(path) == 200 for path in PATHS)
            buckets[bucket] = buckets.get(bucket, True) and ok
    total = int((end - start).total_seconds() // args.interval)
    print(json.dumps({"month": args.month, "timezone": args.timezone, "samples_expected": total,
                      "samples_recorded": len(buckets), "ok": sum(buckets.values()),
                      "availability_pct": round(100 * sum(buckets.values()) / total, 5)
                      if len(buckets) == total else None, "complete": len(buckets) == total}))


def main():
    parser = argparse.ArgumentParser()
    parser.add_argument("--file", type=Path, required=True)
    parser.add_argument("--interval", type=int, default=60)
    commands = parser.add_subparsers(dest="command", required=True)
    watcher = commands.add_parser("watch")
    watcher.add_argument("--origin", required=True)
    watcher.add_argument("--ca")
    report = commands.add_parser("report")
    report.add_argument("month")
    report.add_argument("--timezone", default="Asia/Almaty")
    args = parser.parse_args()
    (observe if args.command == "watch" else summarize)(args)


if __name__ == "__main__":
    main()
