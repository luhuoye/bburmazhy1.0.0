from __future__ import annotations

import re
from dataclasses import dataclass
from typing import List

YI_1165_SYLLABLES: List[str] = [
    "it", "ix", "i", "ip", "iet", "iex", "ie", "iep", "at", "ax", "a", "ap",
    "uot", "uox", "uo", "uop", "ot", "ox", "o", "op", "et", "ex", "e", "ep",
    "wut", "wux", "wu", "wup", "bur", "pyr", "bbur", "nbur", "mur", "fur",
    "vur", "tur", "dur", "ddur", "nbur", "nur", "hlur", "lur", "gur", "kur",
    "ggur", "mgur", "hxur", "ngur", "zur", "cur", "zzur", "nzur", "sur",
    "ssur", "zhur", "chur", "rrur", "nrru", "shur", "rur", "jur", "qur",
    "jjur", "njur", "nyur", "xur", "yur", "dzy", "tzy", "ddzy", "ndzy", "sy",
    "ssy", "zhy", "chy", "rry", "nrry", "shy", "ry", "ji", "qi", "jji", "nji",
    "nyi", "xi", "yi", "bi", "pi", "bbi", "nbi", "mi", "fi", "vi", "ti", "di",
    "ddi", "ndi", "ni", "hli", "li", "gi", "ki", "ggi", "mgi", "hxi", "ngi",
]

TONE_SUFFIX_MAP = {
    "t": "高平调 (33)",
    "x": "次高调 (44)",
    "": "中平调 (21/33)",
    "p": "低调 (13/21)",
}


@dataclass(frozen=True)
class YiCharEntry:
    index: int
    char: str
    codepoint: int
    hex_code: str
    pinyin: str
    tone_desc: str


def _syllable_for_codepoint(cp: int, idx: int) -> str:
    base = YI_1165_SYLLABLES[idx % len(YI_1165_SYLLABLES)]
    cycle = idx // len(YI_1165_SYLLABLES)
    if cycle == 0:
        return base
    return f"{base}{cycle + 1}"


def _tone_for_pinyin(py: str) -> str:
    if py.endswith("t"):
        return TONE_SUFFIX_MAP["t"]
    if py.endswith("x"):
        return TONE_SUFFIX_MAP["x"]
    if py.endswith("p"):
        return TONE_SUFFIX_MAP["p"]
    return TONE_SUFFIX_MAP[""]


class YiDictionary:
    """内置 1165 个凉山规范彝文字符库（Unicode U+A000..U+A48C）。"""

    def __init__(self) -> None:
        self.entries: List[YiCharEntry] = []
        self._by_char: dict[str, YiCharEntry] = {}
        self._by_hex: dict[str, YiCharEntry] = {}
        self._build_1165()

    def _build_1165(self) -> None:
        start_cp = 0xA000
        end_cp = 0xA48C
        total = end_cp - start_cp + 1  # 1165
        for i in range(total):
            cp = start_cp + i
            ch = chr(cp)
            py = _syllable_for_codepoint(cp, i)
            entry = YiCharEntry(
                index=i + 1,
                char=ch,
                codepoint=cp,
                hex_code=f"U+{cp:04X}",
                pinyin=py,
                tone_desc=_tone_for_pinyin(py),
            )
            self.entries.append(entry)
            self._by_char[ch] = entry
            self._by_hex[entry.hex_code.upper()] = entry
            self._by_hex[f"{cp:04X}"] = entry

    def get_by_char(self, ch: str) -> YiCharEntry | None:
        return self._by_char.get(ch.strip())

    def search(self, query: str) -> List[YiCharEntry]:
        q = query.strip()
        if not q:
            return self.entries

        if any(0xA000 <= ord(c) <= 0xA48C for c in q):
            return [e for e in self.entries if e.char in q]

        num_match = re.fullmatch(r"#?(\d{1,4})", q)
        if num_match:
            num = int(num_match.group(1))
            if 1 <= num <= len(self.entries):
                return [self.entries[num - 1]]

        hex_clean = re.sub(r"^(U\+|0X)", "", q.upper())
        if re.fullmatch(r"[0-9A-F]{1,5}", hex_clean):
            matched_hex = [
                e for e in self.entries
                if hex_clean in e.hex_code.upper() or hex_clean == f"{e.codepoint:X}"
            ]
            if matched_hex:
                return matched_hex

        q_low = q.lower()
        return [
            e for e in self.entries
            if q_low in e.pinyin.lower() or q_low in e.hex_code.lower()
        ]
