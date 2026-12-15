"""TLS/SSL certificate expiration probe using standard library ssl + socket."""

from __future__ import annotations

import socket
import ssl
from datetime import UTC, datetime

from ops_sentinel.domain.results import ProbeResult
from ops_sentinel.domain.specs import SslTarget


class SslProbe:
    def check(self, target: SslTarget) -> ProbeResult:
        ctx = ssl.create_default_context()
        try:
            with (
                socket.create_connection((target.host, target.port), timeout=5.0) as sock,
                ctx.wrap_socket(sock, server_hostname=target.host) as ssock,
            ):
                cert = ssock.getpeercert()
            not_after = cert.get("notAfter") if cert else None
            if not not_after:
                return ProbeResult(
                    target_id=target.id,
                    kind="ssl",
                    name=target.name,
                    status="critical",
                    detail="Certificate missing notAfter field.",
                )
            expiry = datetime.strptime(str(not_after), "%b %d %H:%M:%S %Y %Z").replace(tzinfo=UTC)
            days_left = (expiry - datetime.now(tz=UTC)).days
            if days_left < 0:
                status = "critical"
            elif days_left <= target.warn_days_before:
                status = "warning"
            else:
                status = "ok"
            return ProbeResult(
                target_id=target.id,
                kind="ssl",
                name=target.name,
                status=status,
                detail=f"Expires in {days_left} days ({expiry.date().isoformat()}).",
            )
        except (OSError, ssl.SSLError, ValueError) as exc:
            return ProbeResult(
                target_id=target.id,
                kind="ssl",
                name=target.name,
                status="critical",
                detail=f"TLS check failed: {exc}",
            )
