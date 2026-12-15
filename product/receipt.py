"""Ảnh phiếu giao → lõi: đọc mã đơn và ngày giao kèm vùng ảnh (Ngày 25)."""
from __future__ import annotations

import re
from datetime import datetime

_ID = re.compile(r"Mã đơn:\s*(DH-\d{3})\b")
_DATE = re.compile(r"Ngày giao:\s*(\S+)")
# Các dạng ngày phiếu giao hay dùng. Đầu ra LUÔN là ISO yyyy-mm-dd (hợp đồng anh_phieu).
_DATE_FORMATS = ((re.compile(r"^\d{2}/\d{2}/\d{4}$"), "%d/%m/%Y"),
                 (re.compile(r"^\d{2}-\d{2}-\d{4}$"), "%d-%m-%Y"),
                 (re.compile(r"^\d{4}-\d{2}-\d{2}$"), "%Y-%m-%d"))


def to_iso(raw: str) -> str | None:
    """Chuẩn hoá ngày về ISO; không đọc chắc được (nhoè, sai dạng, ngày không tồn tại) -> None."""
    raw = raw.strip().rstrip(".,;")
    for shape, fmt in _DATE_FORMATS:
        if shape.match(raw):
            try:
                return datetime.strptime(raw, fmt).date().isoformat()
            except ValueError:
                return None
    return None


def parse(blocks: list[dict]) -> dict:
    """Trả slot theo hợp đồng anh_phieu (docs/CONTRACTS.md). """
    out = {"order_id": None, "order_bbox": None, "delivered_date": None, "date_bbox": None,
           "raw_text": [b["text"] for b in blocks], "ask_back": False}
    for b in blocks:
        m = _ID.search(b["text"])
        if m and out["order_id"] is None:
            out["order_id"], out["order_bbox"] = m.group(1), list(b["bbox"])
        d = _DATE.search(b["text"])
        if d and out["delivered_date"] is None:
            value = to_iso(d.group(1))
            if value is None:
                continue                         # không đọc chắc được: để None -> hỏi lại (chuỗi gốc vẫn ở raw_text)
            out["delivered_date"], out["date_bbox"] = value, list(b["bbox"])
    out["ask_back"] = out["delivered_date"] is None
    return out
