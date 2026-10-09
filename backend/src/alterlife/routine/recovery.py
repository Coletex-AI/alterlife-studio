"""Regras de reenvio de mídias de producao/heranca-seu-abacaxi/comum/reenvio_midias.py.

Cópia só para uma imagem não localizada antes do envio; nunca é refação da geração.
"""
from __future__ import annotations

import re

LIMIT = re.compile(r"limite de uso|chegou ao limite|usage limit|reached your (?:daily )?limit", re.I)


def limit_hit(run: dict) -> bool:
    return any(LIMIT.search(a.get("message") or "") for item in run["items"] for a in item["attempts"][-1:])


def copy_request(run: dict, item: dict) -> dict | None:
    missing = (item.get("recovery") or {}).get("not_located")
    if item["state"] != "blocked" or "allow_copy" not in item.get("actions", []) or not missing:
        return None
    return {"action": "allow_copy", "index": missing.get("index", 0), "expected_revision": run["revision"]}
