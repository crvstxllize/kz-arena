"""Safari WebDriver checks and genuine screenshots for an isolated local portal."""
import base64
import json
import os
import sys
import time
from pathlib import Path
from urllib.request import Request, urlopen

origin, output, credentials = sys.argv[1:]
target = Path(output)
target.mkdir(parents=True, exist_ok=True)
passwords = json.loads(Path(credentials).read_text())
driver = os.environ.get("SAFARI_DRIVER", "http://127.0.0.1:17555")


def call(path, body=None, method=None):
    req = Request(driver + path, json.dumps(body).encode() if body is not None else None,
                  {"Content-Type": "application/json"}, method=method)
    with urlopen(req, timeout=15) as response:
        return json.load(response)["value"]


session = call("/session", {"capabilities": {"alwaysMatch": {"browserName": "Safari", "pageLoadStrategy": "none"}}})
prefix = "/session/" + session["sessionId"]


def wd(path, body=None, method=None):
    return call(prefix + path, body, method)


def js(script, *args):
    return wd("/execute/sync", {"script": script, "args": list(args)})


def go(path):
    wd("/url", {"url": origin + path})
    for _ in range(50):
        if js("return document.readyState !== 'loading' && location.pathname") == path:
            return
        time.sleep(.12)
    raise AssertionError(path)


def shot(name):
    image = wd("/screenshot")
    (target / f"{name}.png").write_bytes(base64.b64decode(image))


def login(username):
    wd("/cookie", method="DELETE")
    go("/accounts/login/")
    js("""
        let f=document.querySelector('form:has([name=password])');
        f.username.value=arguments[0]; f.password.value=arguments[1]; f.requestSubmit();
        """, username, passwords[username])
    time.sleep(0.7)
    assert js("return location.pathname") == "/accounts/profile/"


pages = {
    "home": "/", "news": "/news/", "article": "/news/arena-archive-singapore/",
    "profile": "/accounts/profile/", "teams": "/teams/", "tournaments": "/tournaments/",
    "matches": "/matches/", "dashboard": "/dashboard/",
}
try:
    wd("/window/rect", {"width": 1440, "height": 1030})
    login("aida_kort")
    print("Safari", session["capabilities"]["browserVersion"], flush=True)
    for theme in ("light", "dark"):
        js("localStorage.setItem('theme', arguments[0])", theme)
        for name, path in pages.items():
            go(path)
            time.sleep(1.1)
            info = js("return [document.documentElement.dataset.theme, document.visibilityState, document.querySelector('main').innerText.length]")
            assert info[0] == theme and info[2] > 10
            shot(f"{theme}-{name}")
            print(theme, name, info, flush=True)
    go("/news/")
    js("window.scrollTo({top:400,behavior:'instant'})")
    time.sleep(0.15)
    for theme in ("light", "dark"):
        before = js("return scrollY")
        info = wd("/execute/async", {"args": [], "script": """
            const done=arguments[arguments.length-1];
            document.getElementById('theme-toggle').click();
            let frameSeen=false, activeAnimations=[];
            const start=performance.now();
            const inspect=()=>{
              frameSeen ||= !!document.querySelector('iframe.theme-snapshot');
              activeAnimations.push(...document.getAnimations().map(animation=>animation.id));
              if (performance.now()-start>=720)
                done([document.documentElement.dataset.theme,scrollY,frameSeen,activeAnimations.length,document.hidden]);
              else setTimeout(inspect,30);
            }; inspect();
        """})
        assert info[0] == theme and abs(info[1]-before) <= 2, info
        print("theme-switch", info, flush=True)
    for name in ("teams", "tournaments", "matches"):
        go(pages[name])
        info = wd("/execute/async", {"args": [], "script": """
            const done=arguments[arguments.length-1];
            const cards=[...document.querySelectorAll('main [data-card-reveal]')];
            (async()=>{
              for (const card of cards) {
                card.scrollIntoView({block:'center',behavior:'instant'});
                await new Promise(resolve=>setTimeout(resolve,55));
              }
              await new Promise(resolve=>setTimeout(resolve,1150));
              done([cards.length,cards.filter(card=>getComputedStyle(card).opacity==='1').length,document.hidden]);
            })();
        """})
        print("card-scroll", name, info, flush=True)
    login("ali_tablo")
    go("/teams/Kairat/")
    js("document.querySelector('button[name=subscribed]').click()")
    time.sleep(.5)
    go("/accounts/feed/")
    assert js("return document.querySelectorAll('main .news-card').length") >= 1
    shot("reader-feed")
    login("saule_desk")
    go("/dashboard/users/")
    shot("admin-users")
finally:
    try:
        wd("", method="DELETE")
    except OSError:
        pass
