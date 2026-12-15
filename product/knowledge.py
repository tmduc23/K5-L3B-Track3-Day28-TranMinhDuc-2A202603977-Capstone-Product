"""Tri thức → lõi: tra điều khoản còn hiệu lực ở ngày giao (Ngày 17)."""
from __future__ import annotations

import re
from datetime import date

TRUSTED_SOURCE = "policy_db"


def _iso(day) -> bool:
    if not isinstance(day, str) or not re.match(r"^\d{4}-\d{2}-\d{2}$", day):
        return False
    try:
        date.fromisoformat(day)
        return True
    except ValueError:
        return False


def in_force(p: dict, day: str) -> bool:
    """Có hiệu lực ở ngày `day`: cần CẢ HAI mốc, valid_from ≤ day ≤ valid_to (valid_to None = chưa hết)."""
    return p["valid_from"] <= day and (p.get("valid_to") is None or day <= p["valid_to"])


def lookup(policies: list[dict], day: str | None) -> dict:
    """Trả điều khoản theo hợp đồng tri_thuc (docs/CONTRACTS.md)."""
    if not day:
        return {"policy_id": None, "abstain": True, "reason": "thiếu ngày giao"}
    if not _iso(day):
        return {"policy_id": None, "abstain": True, "reason": "ngày giao không đúng dạng ISO"}
    found = [p for p in policies if p.get("source") == TRUSTED_SOURCE and in_force(p, day)]
    if not found:
        return {"policy_id": None, "abstain": True, "reason": "không có điều khoản hiệu lực"}
    best = max(found, key=lambda p: p["valid_from"])   # nếu chồng lấn: điều khoản mới nhất đã có hiệu lực
    return {**best, "abstain": False}
