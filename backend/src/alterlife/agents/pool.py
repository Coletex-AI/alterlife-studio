"""Fonte idêntica à ponte estado_do_pool: omp usage --json. Nunca lê tokens."""
from __future__ import annotations

import json
import math
import os
import subprocess
import threading
import time

from ..domain.errors import ToolUnavailable
from .omp import comando_omp

_lock = threading.Lock()
_cached: dict | None = None
_cached_at = 0.0


def percent(amount: dict) -> float | None:
    try:
        remaining, limit = float(amount["remaining"]), float(amount["limit"])
    except (KeyError, TypeError, ValueError):
        return None
    if not math.isfinite(remaining) or not math.isfinite(limit) or limit <= 0:
        return None
    return max(0, min(100, remaining / limit * 100))


def project_usage(raw: dict) -> dict:
    accounts = []
    for report in raw.get("reports", []):
        metadata = report.get("metadata") or {}
        buckets, seen = [], set()
        for limit in report.get("limits", []):
            scope, window = limit.get("scope") or {}, limit.get("window") or {}
            shared = scope.get("sharedGroup")
            key = (shared, window.get("id")) if shared else (limit.get("id"), window.get("id"))
            if key in seen:
                continue
            seen.add(key)
            buckets.append({"label": limit.get("label", "Cota"), "window": window.get("label", window.get("id")),
                            "remaining_percent": percent(limit.get("amount") or {}),
                            "resets_at": window.get("resetsAt"), "status": limit.get("status", "unknown"),
                            "shared": bool(scope.get("shared"))})
        accounts.append({"provider": report["provider"], "account": metadata.get("email") or metadata.get("accountId") or "Sem identificação",
                         "fetched_at": report.get("fetchedAt"), "status": "reported", "buckets": buckets})
    for key, status in (("accountsWithoutUsage", "unknown"), ("disabledCredentials", "disabled")):
        for account in raw.get(key, []):
            accounts.append({"provider": account.get("provider", "unknown"),
                             "account": account.get("email") or account.get("accountId") or "Sem identificação",
                             "fetched_at": None, "status": status, "buckets": []})
    return {"generated_at": raw.get("generatedAt"), "accounts": accounts, "source": "omp usage --json --redact --no-extensions"}


def snapshot() -> dict:
    global _cached, _cached_at
    with _lock:
        if _cached is not None and time.monotonic() - _cached_at < 60:
            return _cached
        try:
            command = [*comando_omp(), "usage", "--json", "--redact", "--no-extensions"]
            result = subprocess.run(command, capture_output=True, stdin=subprocess.DEVNULL, timeout=45,  # noqa: S603 - comando próprio, sem shell
                                    check=False, creationflags=subprocess.CREATE_NO_WINDOW if os.name == "nt" else 0)
            if result.returncode:
                raise ValueError("OMP indisponível")
            data = project_usage(json.loads(result.stdout))
        except (OSError, subprocess.TimeoutExpired, ValueError) as exc:
            raise ToolUnavailable("Não foi possível ler o pool OMP. Confira omp usage no terminal.", code="agent_pool_unavailable") from exc
        _cached, _cached_at = data, time.monotonic()
        return data
