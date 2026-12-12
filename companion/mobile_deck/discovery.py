"""LAN mDNS/Zeroconf advertisement for _mobiledeck._tcp."""

from __future__ import annotations

import logging
import socket
from typing import Optional

logger = logging.getLogger("mobile_deck.discovery")


class MdnsAdvertiser:
    """Publishes _mobiledeck._tcp.local. over Zeroconf when available."""

    SERVICE_TYPE = "_mobiledeck._tcp.local."

    def __init__(self, server_name: str, host: str, port: int, version: str) -> None:
        self.server_name = server_name
        self.host = host
        self.port = port
        self.version = version
        self._zeroconf: Optional[object] = None
        self._info: Optional[object] = None

    def start(self) -> None:
        """Start advertising on the LAN. Logs and continues if mDNS is unavailable."""
        try:
            from zeroconf import IPVersion, ServiceInfo, Zeroconf
        except Exception as exc:
            logger.warning("zeroconf unavailable, skipping mDNS advertisement: %s", exc)
            return

        try:
            hostname = socket.gethostname().split(".")[0] or "mobiledeck"
            safe_name = f"{self.server_name}-{hostname}".replace(".", "-")[:60]
            info = ServiceInfo(
                self.SERVICE_TYPE,
                f"{safe_name}.{self.SERVICE_TYPE}",
                addresses=[socket.inet_aton(self.host)],
                port=self.port,
                properties={
                    "version": self.version,
                    "name": self.server_name,
                },
                server=f"{hostname}.local.",
            )
            zc = Zeroconf(ip_version=IPVersion.V4Only)
            zc.register_service(info)
            self._zeroconf = zc
            self._info = info
            logger.info("mDNS advertising %s at %s:%d", self.SERVICE_TYPE, self.host, self.port)
        except Exception as exc:
            logger.warning("Failed to register mDNS service: %s", exc)

    def stop(self) -> None:
        """Unregister the mDNS service cleanly."""
        if self._zeroconf is not None and self._info is not None:
            try:
                self._zeroconf.unregister_service(self._info)  # type: ignore[attr-defined]
                self._zeroconf.close()  # type: ignore[attr-defined]
            except Exception as exc:
                logger.debug("Ignoring mDNS shutdown error: %s", exc)
        self._zeroconf = None
        self._info = None
