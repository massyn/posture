import socket
from concurrent.futures import ThreadPoolExecutor

import pytest

from posture import cli
from posture._egress import HostRecorder


@pytest.fixture
def lookups(monkeypatch) -> list[tuple]:
    """Replace the real resolver so no test touches the network."""
    seen: list[tuple] = []

    def fake_getaddrinfo(host, port, *args, **kwargs):
        seen.append((host, port))
        return []

    monkeypatch.setattr(socket, "getaddrinfo", fake_getaddrinfo)
    return seen


def test_records_each_host_and_port_once_sorted(lookups) -> None:
    with HostRecorder() as recorder:
        for _ in range(1000):
            socket.getaddrinfo("API.Example.com", 443)
        socket.getaddrinfo("api.example.com", "443")
        socket.getaddrinfo("login.example.com", 8443)
        socket.getaddrinfo("api.example.com", 80)

    assert recorder.hosts == [
        "api.example.com:80",
        "api.example.com:443",
        "login.example.com:8443",
    ]
    assert len(lookups) == 1003


def test_keeps_host_only_when_no_port_is_given(lookups) -> None:
    with HostRecorder() as recorder:
        socket.getaddrinfo("example.com", None)
        socket.getaddrinfo(b"bytes.example.com", 443)
        socket.getaddrinfo("", 443)

    assert recorder.hosts == ["bytes.example.com:443", "example.com"]


def test_a_disabled_recorder_leaves_the_resolver_alone(lookups) -> None:
    before = socket.getaddrinfo

    with HostRecorder(enabled=False) as recorder:
        assert socket.getaddrinfo is before
        socket.getaddrinfo("api.example.com", 443)

    assert socket.getaddrinfo is before
    assert recorder.hosts == []


def test_restores_the_resolver_even_when_the_run_raises(lookups) -> None:
    before = socket.getaddrinfo

    with pytest.raises(RuntimeError), HostRecorder():
        assert socket.getaddrinfo is not before
        raise RuntimeError("collector blew up")

    assert socket.getaddrinfo is before


def test_records_lookups_made_from_many_threads(lookups) -> None:
    with HostRecorder() as recorder, ThreadPoolExecutor(max_workers=8) as pool:
        list(
            pool.map(lambda n: socket.getaddrinfo(f"h{n % 3}.example", 443), range(300))
        )

    assert recorder.hosts == ["h0.example:443", "h1.example:443", "h2.example:443"]


def _stub_collect_source(
    source, resources, output_dir, backend_keys, s3_bucket, s3_prefix, *, history, mode
):
    socket.getaddrinfo("api.example.com", 443)
    socket.getaddrinfo("api.example.com", 443)
    return [{"table": source, "records": 0, "seconds": 0.0, "status": "ok"}]


def test_record_hosts_prints_the_unique_hosts_of_a_run(
    monkeypatch, tmp_path, capsys, lookups
) -> None:
    monkeypatch.setattr(cli, "_collect_source", _stub_collect_source)

    exit_code = cli.main(
        [
            "--record-hosts",
            "--include",
            "macadmins",
            "endoflife",
            "--output",
            str(tmp_path),
        ]
    )

    assert exit_code == 0
    assert capsys.readouterr().out.splitlines() == ["api.example.com:443"]


def test_record_hosts_prints_nothing_when_no_host_was_contacted(
    monkeypatch, tmp_path, capsys, lookups
) -> None:
    monkeypatch.setattr(
        cli,
        "_collect_source",
        lambda source, resources, output_dir, backend_keys, s3_bucket, s3_prefix, *, history, mode: [
            {"table": source, "records": 0, "seconds": 0.0, "status": "ok"}
        ],
    )

    cli.main(["--record-hosts", "--include", "macadmins", "--output", str(tmp_path)])

    assert capsys.readouterr().out == ""


def test_without_record_hosts_nothing_is_printed(
    monkeypatch, tmp_path, capsys, lookups
) -> None:
    monkeypatch.setattr(cli, "_collect_source", _stub_collect_source)

    cli.main(["--include", "macadmins", "--output", str(tmp_path)])

    assert capsys.readouterr().out == ""
