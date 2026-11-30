import sys
from pathlib import Path
sys.path.insert(0, str(Path(__file__).resolve().parents[1]))
import fetch_archive


class Resp:
    def __init__(self, code, text="", headers=None):
        self.status_code, self.text, self.headers = code, text, headers or {}


def make(responses, monkeypatch):
    monkeypatch.setattr(fetch_archive.time, "sleep", lambda s: None)
    f = fetch_archive.Fetcher(0, "")
    it = iter(responses)
    f.s.get = lambda url, timeout: next(it)
    return f


def test_waits_out_rate_limit(monkeypatch):
    f = make([Resp(429, headers={"Retry-After": "7"}), Resp(200, "<p>Rate limit reached</p>"),
              Resp(200, "Catalogue Number")], monkeypatch)
    assert f.get("u").text == "Catalogue Number"


def test_gives_up_without_crashing(monkeypatch):
    f = make([Resp(429)] * 3, monkeypatch)
    assert f.get("u", tries=3) is None
