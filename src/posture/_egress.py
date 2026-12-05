"""Record the network hosts a run connects to, for egress allowlisting.

Runtimes that filter outbound traffic (a Snowflake network rule attached to an
External Access Integration, a corporate egress proxy, a VPC-locked Lambda)
need every ``host:port`` a collector will contact listed up front. Collectors
build those hosts from constants, operator config and vendor responses (a
regional host discovered at login, a ``next`` link, a redirect), so no static
declaration can be complete. Instead, run once somewhere with open egress and
record what actually gets contacted.

The recorder wraps ``socket.getaddrinfo``, the one call every outbound
connection makes before it connects. That covers ``requests``, ``urllib3`` and
any vendor SDK built on them, whether or not the collector goes through its own
session, and it sees a host even when the connection that follows fails. Only
``host:port`` is kept, never a URL, so no path, query string or token is ever
captured. When a proxy is configured, the proxy is what the process connects
to, so the proxy is what is recorded.

The wrapper is process-wide and thread-safe, which is what lets it watch
``posturecollect``'s concurrent sources. It restores the original function on
exit, even when the run raises.
"""

from __future__ import annotations

import socket
import threading
from types import TracebackType
from typing import Any


class HostRecorder:
    """Context manager collecting every ``host:port`` looked up inside it.

    With ``enabled=False`` it does nothing and ``hosts`` stays empty, so a
    caller can always use it and decide once whether it records.
    """

    def __init__(self, *, enabled: bool = True) -> None:
        self._enabled = enabled
        self._hosts: set[tuple[str, int | None]] = set()
        self._lock = threading.Lock()
        self._original: Any = None

    def __enter__(self) -> HostRecorder:  # noqa: PYI034
        if not self._enabled:
            return self
        self._original = socket.getaddrinfo
        original = self._original

        def recording_getaddrinfo(host: Any, port: Any, *args: Any, **kwargs: Any):
            self._record(host, port)
            return original(host, port, *args, **kwargs)

        socket.getaddrinfo = recording_getaddrinfo
        return self

    def __exit__(
        self,
        exc_type: type[BaseException] | None,
        exc: BaseException | None,
        tb: TracebackType | None,
    ) -> None:
        if self._enabled:
            socket.getaddrinfo = self._original

    def _record(self, host: Any, port: Any) -> None:
        if isinstance(host, bytes):
            host = host.decode("ascii", "replace")
        if not host:
            return
        try:
            number = int(port) if port is not None else None
        except (TypeError, ValueError):
            number = None
        with self._lock:
            self._hosts.add((str(host).lower(), number))

    @property
    def hosts(self) -> list[str]:
        """Sorted ``host:port`` entries (``host`` alone when no port was given)."""
        with self._lock:
            found = sorted(self._hosts, key=lambda item: (item[0], item[1] or 0))
        return [host if port is None else f"{host}:{port}" for host, port in found]
