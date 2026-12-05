import argparse
import collections
import concurrent.futures
import datetime
import itertools
import json
import math
import ssl
import time
import urllib.error
import urllib.request

parser = argparse.ArgumentParser()
parser.add_argument("origin")
parser.add_argument("profile", choices=("read", "search"))
parser.add_argument("rps", type=float)
parser.add_argument("seconds", type=int)
parser.add_argument("--ca", required=True)
parser.add_argument("--match", type=int, default=9)
parser.add_argument("--output", required=True)
args = parser.parse_args()
tls = ssl.create_default_context(cafile=args.ca)
article = "/news/arena-archive-singapore/"
read_urls = ["/news/", "/news/?kind=sport", "/teams/Astana/", f"/matches/{args.match}/",
             "/api/search/?q=needle005", article, article, article, article, article]
search_urls = [f"/api/search/?q=needle{i % 100:03d}&page={1 + i // 100}" for i in range(1000)]
paths = itertools.cycle(read_urls if args.profile == "read" else search_urls)


def hit(url, deadline):
    start = time.monotonic()
    try:
        with urllib.request.urlopen(args.origin + url, context=tls, timeout=15) as response:
            status = response.status
            headers = time.monotonic()
            response.read()
    except (OSError, urllib.error.URLError) as error:
        status = getattr(error, "code", type(error).__name__)
        headers = time.monotonic()
    end = time.monotonic()
    return url, status, (headers - start) * 1000, (end - start) * 1000, (end - deadline) * 1000


def percentiles(observations):
    ordered = sorted(observations)
    return {str(p): round(ordered[math.ceil(p * len(ordered) / 100) - 1], 2) for p in (50, 95, 99)}


stamp = datetime.datetime.now(datetime.timezone.utc).isoformat()
start = time.monotonic()
with concurrent.futures.ThreadPoolExecutor(max_workers=96) as pool:
    scheduled = []
    for index in range(round(args.rps * args.seconds)):
        deadline = start + index / args.rps
        time.sleep(max(0, deadline - time.monotonic()))
        scheduled.append(pool.submit(hit, next(paths), deadline))
    results = [future.result() for future in scheduled]
elapsed = time.monotonic() - start
codes = collections.Counter(str(row[1]) for row in results)
report = {
    "utc": stamp, "profile": args.profile, "requested_rps": args.rps, "scheduled_seconds": args.seconds,
    "elapsed_seconds": round(elapsed, 3), "completed_rps": round(len(results) / elapsed, 3),
    "requests": len(results), "codes": dict(codes),
    "5xx_pct": round(100 * sum(count for code, count in codes.items() if code.isdecimal() and code.startswith("5")) / len(results), 3),
    "headers_ms": percentiles(row[2] for row in results), "response_ms": percentiles(row[3] for row in results),
    "from_scheduled_ms": percentiles(row[4] for row in results),
    "mix": dict(collections.Counter(row[0].split("?")[0] for row in results)),
    "by_route_ms": {url: percentiles([row[3] for row in results if row[0] == url]) for url in sorted({row[0] for row in results})} if args.profile == "read" else {},
}
with open(args.output, "w", encoding="utf8") as output:
    json.dump(report, output, indent=2)
    output.write("\n")
print(json.dumps(report, ensure_ascii=False))
