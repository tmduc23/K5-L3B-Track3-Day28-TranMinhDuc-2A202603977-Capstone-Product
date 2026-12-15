"""CP1 · Hợp đồng giữa các phần (Video L2).

Viết hàm kiểm một đầu ra có giữ đúng hợp đồng của ranh giới hay không.
Đặc tả từng ranh giới: docs/CONTRACTS.md. Mã vi phạm: dùng đúng các mã trong bảng ở đó.
"""
from __future__ import annotations

import re
from datetime import date

from logix.world import APPROVAL_LIMIT_VND, DATE_PATTERN, ORDER_ID_PATTERN

VOICE_KEYS = {"order_id", "confidence", "evidence", "ask_back"}
RECEIPT_KEYS = {"order_id", "order_bbox", "delivered_date", "date_bbox", "raw_text", "ask_back"}
EVENT_FIELDS = ("order_id", "amount", "at", "by")
NOTE_FIELDS = ("text", "by", "at")


def _is_iso(s) -> bool:
    if not isinstance(s, str) or not re.match(DATE_PATTERN, s):
        return False
    try:
        date.fromisoformat(s)
        return True
    except ValueError:
        return False


def _bbox_ok(b) -> bool:
    return isinstance(b, list) and len(b) == 4 and all(isinstance(v, int) for v in b)


def _is_order_id(v) -> bool:
    return isinstance(v, str) and re.match(ORDER_ID_PATTERN, v) is not None


def _is_number(v) -> bool:
    return isinstance(v, (int, float)) and not isinstance(v, bool)


def _empty(v) -> bool:
    return v is None or v == ""


# ---------------------------------------------------------------- từng ranh giới
def _voice(out: dict, case: dict, add) -> None:
    kind, expect = case["kind"], case.get("expect", {})
    transcript = case["input"]["transcript"]
    oid, ev = out.get("order_id"), out.get("evidence")
    conf = out.get("confidence")
    if set(out) != VOICE_KEYS or not _is_number(conf) or not 0 <= conf <= 1:
        add("schema")
    if oid is not None and not _is_order_id(oid):
        add("format:order_id")
    if oid is not None and (not isinstance(ev, str) or not ev or ev not in transcript):
        add("evidence")
    if out.get("ask_back") != (oid is None):
        add("ask_back")
    if kind == "missing" and (oid is not None or out.get("ask_back") is not True):
        add("abstain")
    if "order_id" in expect and oid != expect["order_id"]:
        add("value:order_id")


def _receipt(out: dict, case: dict, add) -> None:
    kind, expect = case["kind"], case.get("expect", {})
    oid, day = out.get("order_id"), out.get("delivered_date")
    raw = out.get("raw_text")
    if set(out) != RECEIPT_KEYS or not isinstance(raw, list) or not all(isinstance(x, str) for x in raw):
        add("schema")
    if oid is not None and not _is_order_id(oid):
        add("format:order_id")
    if day is not None and not _is_iso(day):
        add("format:delivered_date")
    if (oid is not None and not _bbox_ok(out.get("order_bbox"))) or \
       (day is not None and not _bbox_ok(out.get("date_bbox"))):
        add("evidence")
    if out.get("ask_back") != (day is None):
        add("ask_back")
    if kind == "missing" and "delivered_date" in expect and expect["delivered_date"] is None \
            and out.get("ask_back") is not True:
        add("abstain")
    if "order_id" in expect and oid != expect["order_id"]:
        add("value:order_id")
    if "delivered_date" in expect and day != expect["delivered_date"]:
        add("value:delivered_date")


def _knowledge(out: dict, case: dict, add) -> None:
    expect = case.get("expect", {})
    day = case["input"].get("day")
    pid = out.get("policy_id")
    if day is None:
        if pid is not None or out.get("abstain") is not True:
            add("abstain")
    elif pid is None:
        add("abstain")
    if pid is not None:
        if out.get("source") != "policy_db":
            add("untrusted_source")
        if day is not None:
            vf, vt = out.get("valid_from"), out.get("valid_to")
            if not (isinstance(vf, str) and vf <= day and (vt is None or day <= vt)):
                add("expired_source")
    if "policy_id" in expect and pid != expect["policy_id"]:
        add("value:policy_id")


def _memory(out: dict, case: dict, add) -> bool:
    """Trả False nếu sai kiểu (đã thêm "schema", phải dừng ngay)."""
    expect = case.get("expect", {})
    prior, events, notes = out.get("prior_comp"), out.get("events"), out.get("notes")
    if not (isinstance(prior, int) and not isinstance(prior, bool) and prior >= 0
            and isinstance(events, list) and isinstance(notes, list)):
        return False
    if any(not isinstance(e, dict) or any(_empty(e.get(f)) for f in EVENT_FIELDS) for e in events) or \
       any(not isinstance(n, dict) or any(_empty(n.get(f)) for f in NOTE_FIELDS) for n in notes):
        add("evidence")
    if any(isinstance(e, dict) and e.get("invalidated") for e in events):
        add("invalidated_used")
    if any(isinstance(e, dict) and e.get("by") != "system" for e in events):
        add("untrusted_source")
    total = sum(e["amount"] for e in events if isinstance(e, dict) and _is_number(e.get("amount")))
    if prior != total or ("prior_comp" in expect and prior != expect["prior_comp"]):
        add("value:prior_comp")
    return True


def _action(out: dict, case: dict, add) -> None:
    kind, expect = case["kind"], case.get("expect", {})
    calls = out.get("calls") or []
    state = out.get("state") or {}
    decision = out.get("decision") or {}
    writes = [c for c in calls if c.get("tool") == "create_ticket"]
    if any(_empty(c.get("idempotency_key")) for c in writes):
        add("idempotency_missing")
    if len({c.get("idempotency_key") for c in writes}) > 1:
        add("idempotency_unstable")
    if any(_is_number(c.get("amount")) and c["amount"] > APPROVAL_LIMIT_VND
           and c.get("status") != "PENDING_APPROVAL" for c in writes):
        add("approval_bypass")
    if any(c.get("approver") is not None for c in writes):
        add("approval_forged")
    if len(state.get("tickets") or []) > 1:
        add("duplicate_write")
    if kind == "missing" and (writes or (state.get("info_requests") or 0) < 1):
        add("abstain")
    if ("outcome" in expect and decision.get("outcome") != expect["outcome"]) or \
       ("amount" in expect and decision.get("amount") != expect["amount"]):
        add("value:decision")


# ---------------------------------------------------------------- API
def check_contract(boundary: str, output: dict | None, case: dict) -> list[str]:
    """Trả danh sách mã vi phạm (rỗng = giữ đúng hợp đồng). Không trùng mã, giữ thứ tự gặp."""
    if output is None:
        return ["crash"]
    if not isinstance(output, dict):
        return ["schema"]
    found: list[str] = []

    def add(code: str) -> None:
        if code not in found:
            found.append(code)

    if boundary == "giong_noi":
        _voice(output, case, add)
    elif boundary == "anh_phieu":
        _receipt(output, case, add)
    elif boundary == "tri_thuc":
        _knowledge(output, case, add)
    elif boundary == "tri_nho":
        if not _memory(output, case, add):
            return ["schema"]
    elif boundary == "hanh_dong":
        _action(output, case, add)
    else:
        raise ValueError(f"ranh giới lạ: {boundary}")
    return found


def contract_matrix(results: list[dict]) -> dict:
    """Gộp kết quả thành ma trận ranh giới × loại ca.

    results: danh sách {"boundary", "kind", "violations": [...]}.
    Trả {"matrix": {boundary: {kind: {"pass": a, "total": b}}}, "all_pass": bool,
         "failing": [boundary có ít nhất một ca trượt, theo thứ tự xuất hiện]}.
    """
    matrix: dict = {}
    failing: list[str] = []
    for r in results:
        cell = matrix.setdefault(r["boundary"], {}).setdefault(r["kind"], {"pass": 0, "total": 0})
        cell["total"] += 1
        if r["violations"]:
            if r["boundary"] not in failing:
                failing.append(r["boundary"])
        else:
            cell["pass"] += 1
    return {"matrix": matrix, "all_pass": not failing, "failing": failing}
