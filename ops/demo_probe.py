"""Verify API, TLS, and score visibility over HTTPS using isolated demo users."""
import argparse
import http.cookiejar
import json
import ssl
import time
import urllib.error
import urllib.parse
import urllib.request
from pathlib import Path

p = argparse.ArgumentParser()
p.add_argument("https_origin")
p.add_argument("http_origin")
p.add_argument("ca")
p.add_argument("credentials")
args = p.parse_args()
secrets = json.loads(Path(args.credentials).read_text())
ssl_context = ssl.create_default_context(cafile=args.ca)


class Browser:
    def __init__(self):
        self.cookies = http.cookiejar.CookieJar()
        self.opener = urllib.request.build_opener(
            urllib.request.HTTPSHandler(context=ssl_context),
            urllib.request.HTTPCookieProcessor(self.cookies),
        )
        self.request("GET", "/api/")

    def request(self, method, path, body=None):
        headers = {"Referer": args.https_origin + "/api/"}
        if method != "GET":
            csrf = next(cookie.value for cookie in self.cookies if cookie.name == "csrftoken")
            headers.update({"X-CSRFToken": csrf, "Content-Type": "application/json"})
        request = urllib.request.Request(args.https_origin + path, method=method,
                                         data=json.dumps(body or {}).encode() if method != "GET" else None,
                                         headers=headers)
        try:
            response = self.opener.open(request, timeout=8)
        except urllib.error.HTTPError as exc:
            response = exc
        with response:
            material = response.read().decode("utf8")
            return response.status, json.loads(material) if "application/json" in response.headers["content-type"] else material

    def login(self, account):
        status, _ = self.request("POST", "/api/auth/login/", {"username": account, "password": secrets[account]})
        assert status == 200
        assert all(cookie.secure for cookie in self.cookies if cookie.name in ("sessionid", "csrftoken"))
        print(f"POST /api/auth/login/ → 200 ({account}); sessionid и csrftoken имеют Secure")


class StopRedirect(urllib.request.HTTPRedirectHandler):
    def redirect_request(self, req, fp, code, msg, headers, newurl):
        return None


try:
    urllib.request.build_opener(StopRedirect).open(args.http_origin + "/accounts/login/", timeout=5)
    raise AssertionError("HTTP did not redirect.")
except urllib.error.HTTPError as exc:
    assert exc.code == 308 and exc.headers["Location"] == args.https_origin + "/accounts/login/"
    print("HTTP GET /accounts/login/ → 308 →", exc.headers["Location"])

public = Browser()
reader = Browser()
editor = Browser()
reader.login("ali_tablo")
editor.login("aida_kort")
status, data = public.request("GET", "/api/articles/?page_size=50")
assert status == 200
row = next(row for row in data["data"]["items"] if not row["slug"].isascii())
slug_path = "/api/articles/" + urllib.parse.quote(row["slug"]) + "/"
status, data = public.request("GET", slug_path)
assert status == 200
print("GET /api/articles/{slug}/ → 200", json.dumps({"ok": data["ok"], "title": data["data"]["title"], "slug": row["slug"]}, ensure_ascii=False))
status, data = reader.request("POST", "/api/articles/", {"title": "Запрещённая запись"})
assert status == 403 and data["error"]["code"] == "forbidden"
print("POST /api/articles/ → 403", json.dumps(data, ensure_ascii=False))
_, data = public.request("GET", "/api/match-results/")
result = data["data"]["items"][0]
mid = result["match"]
path = f"/api/matches/{mid}/result/"
status, _ = public.request("PUT", path, {"score_home": 87, "score_away": 42})
assert status == 401
status, data = editor.request("PUT", path, {"score_home": 87, "score_away": 42})
assert status == 200
print(f"PUT {path} → 200", json.dumps(data, ensure_ascii=False))
try:
    start = time.monotonic()
    status, html = public.request("GET", f"/matches/{mid}/")
    assert status == 200 and "87 : 42" in html
    _, data = public.request("GET", f"/api/match-results/{result['id']}/")
    assert (data["data"]["score_a"], data["data"]["score_b"]) == (87, 42)
    _, match = public.request("GET", f"/api/matches/{mid}/")
    assert (match["data"]["score_home"], match["data"]["score_away"]) == (87, 42)
    elapsed = (time.monotonic() - start) * 1000
    assert elapsed <= 5000
    print(f"HTML, Match и MatchResult показывают 87 : 42; три контрольных GET за {elapsed:.1f} мс.")
finally:
    editor.request("PUT", path, {"score_home": result["score_a"], "score_away": result["score_b"]})
