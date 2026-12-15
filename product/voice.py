"""Giọng nói → lõi: chuẩn hoá mã đơn từ transcript (Ngày 26)."""
from __future__ import annotations

import re

WORD2DIGIT = {"không": "0", "linh": "0", "một": "1", "mốt": "1", "hai": "2", "ba": "3", "bốn": "4",
              "tư": "4", "năm": "5", "lăm": "5", "sáu": "6", "bảy": "7", "bẩy": "7", "tám": "8", "chín": "9"}
# Từ đệm được bỏ qua khi đang đọc số. KHÔNG có "không": trong mã đơn "không" là chữ số 0.
FILLERS = {"à", "ừ", "ờ", "thì", "là", "số"}
_WRITTEN = re.compile(r"\b(dh)[\s\-]?(\d{3})\b", re.I)
_SPOKEN = re.compile(r"đê\s+hát", re.I)
_TOKEN = re.compile(r"[^\s,.!?;:…]+")
ID_DIGITS = 3


def _spoken_candidates(transcript: str) -> list[tuple[int, str, str]]:
    """Mọi mã đọc bằng lời ĐỦ 3 chữ số: (vị trí, mã, đoạn bằng chứng). Đọc dở -> không tính."""
    out = []
    for m in _SPOKEN.finditer(transcript):
        digits: list[str] = []
        end = m.end()
        for tok in _TOKEN.finditer(transcript, m.end()):
            word = tok.group(0).lower()
            if word in WORD2DIGIT:                      # xét chữ số TRƯỚC từ đệm
                digits.append(WORD2DIGIT[word])
                end = tok.end()
                if len(digits) == ID_DIGITS:
                    break
            elif word in FILLERS:
                continue
            else:
                break
        if len(digits) == ID_DIGITS:
            out.append((m.start(), "DH-" + "".join(digits), transcript[m.start():end]))
    return out


def parse(transcript: str) -> dict:
    """Trả slot theo hợp đồng giong_noi (docs/CONTRACTS.md).

    Khách có thể tự sửa mã trong cùng câu ("DH-531, à không phải, là dh 291"): lấy mã nói SAU CÙNG.
    Không đọc chắc được đủ 3 chữ số -> order_id None, ask_back True (hỏi lại, không đoán).
    """
    out = {"order_id": None, "confidence": 0.0, "evidence": "", "ask_back": True}
    cands = [(m.start(), f"DH-{m.group(2)}", m.group(0), 0.95) for m in _WRITTEN.finditer(transcript)]
    cands += [(pos, oid, ev, 0.8) for pos, oid, ev in _spoken_candidates(transcript)]
    if not cands:
        return out
    _, oid, evidence, conf = max(cands, key=lambda c: c[0])
    if len({c[1] for c in cands}) > 1:
        conf = min(conf, 0.7)                           # có tự sửa: vẫn chọn mã sau cùng nhưng bớt chắc
    out.update(order_id=oid, confidence=conf, evidence=evidence, ask_back=False)
    return out
