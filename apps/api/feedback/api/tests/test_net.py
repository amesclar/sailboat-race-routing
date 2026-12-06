from starlette.requests import Request

from feedback.api import config
from feedback.api.net import client_ip


def request(peer, forwarded=None):
    headers = [] if forwarded is None else [(b"x-forwarded-for", forwarded.encode())]
    return Request({"type": "http", "client": (peer, 1234), "headers": headers})


def test_the_peer_is_used_when_no_proxy_is_declared(monkeypatch):
    monkeypatch.delenv("TRUSTED_PROXY_HOPS", raising=False)
    monkeypatch.delenv("TRUSTED_PROXY_IPS", raising=False)
    assert client_ip(request("10.0.0.5", "1.2.3.4"), config.load()) == "10.0.0.5"


def test_one_declared_hop_reads_the_real_client(monkeypatch):
    monkeypatch.setenv("TRUSTED_PROXY_HOPS", "1")
    assert client_ip(request("10.0.0.5", "198.51.100.9, 10.0.0.5"), config.load()) == "10.0.0.5"


def test_a_forged_left_entry_is_ignored(monkeypatch):
    monkeypatch.setenv("TRUSTED_PROXY_HOPS", "1")
    assert client_ip(request("10.0.0.5", "6.6.6.6, 198.51.100.9"), config.load()) == "198.51.100.9"


def test_a_junk_entry_falls_back_to_the_peer(monkeypatch):
    monkeypatch.setenv("TRUSTED_PROXY_HOPS", "1")
    assert client_ip(request("10.0.0.5", "evil"), config.load()) == "10.0.0.5"
