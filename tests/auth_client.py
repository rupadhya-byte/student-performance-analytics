"""Real credentials and cookie sessions for disposable test servers only."""
from contextlib import contextmanager
from http.cookiejar import CookieJar
import json
from pathlib import Path
import secrets
import subprocess
import tempfile
import time
from urllib.request import build_opener, HTTPCookieProcessor, Request

from backend import faculty, main


def credentials():
    path = main.auth_path()
    if path.resolve() == faculty.PRIVATE.resolve() or path.exists():
        raise RuntimeError("Tests require a fresh isolated faculty database.")
    account = {"username": "Test Faculty", "password": secrets.token_urlsafe(32)}
    faculty.configure(path, account["username"], account["password"])
    return account


def login(base, account):
    opener = build_opener(HTTPCookieProcessor(CookieJar()))
    request = Request(base+"/auth/login", json.dumps(account).encode(),
                      {"Origin":base, "Content-Type":"application/json"})
    with opener.open(request, timeout=10) as response:
        assert response.status == 200
    with opener.open(base+"/auth/session", timeout=10) as response:
        csrf = json.load(response)["csrf"]
    opener.addheaders = [("Origin", base), ("X-CSRF-Token", csrf)]
    return opener


@contextmanager
def private_profile():
    profile = tempfile.TemporaryDirectory(dir=main.DATABASE.parent)
    try:
        yield profile.name
    finally:
        # Windows can briefly retain locks while the browser helpers exit.
        for attempt in range(11):
            try:
                profile.cleanup()
                break
            except OSError as error:
                if getattr(error, "winerror", None) not in (5, 32, 145) or attempt == 10:
                    raise
                time.sleep(.5)


@contextmanager
def browser_session(base, account, browser="C:/Program Files/Google/Chrome/Application/chrome.exe"):
    with private_profile() as profile:
        chrome = subprocess.Popen([
            browser, "--headless", "--no-default-browser-check", "--disable-background-networking",
            "--no-first-run", "--remote-debugging-port=0", "--user-data-dir="+profile, "about:blank"
        ], stderr=subprocess.DEVNULL)
        try:
            port_file = Path(profile)/"DevToolsActivePort"
            for _ in range(300):
                if port_file.exists() and port_file.stat().st_size:
                    break
                time.sleep(.05)
            port = port_file.read_text().splitlines()[0]

            def run(mode, *args, capture=False):
                return subprocess.run(["node","tests/workspace.mjs",base,port,mode,*args],
                                      input=json.dumps(account).encode(), check=True,
                                      stdout=subprocess.PIPE if capture else None, timeout=240).stdout
            yield run, Path(profile).resolve()
            chrome.wait(timeout=20)
        finally:
            if chrome.poll() is None:
                chrome.terminate()
            chrome.wait(timeout=10)


def page(base, account, path):
    with browser_session(base, account) as (run, _):
        return run("page", path, capture=True)
