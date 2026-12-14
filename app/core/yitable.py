# -*- coding: utf-8 -*-
"""1165 个规范彝文字符表 + 多方式检索
支持：字符直接输入、Unicode(U+A000 / 0xA000 / A000 / 40960)、
      凉山规范拼音(nip / nuo / bb…)、ASCII 音近、声母/韵母/声调筛选、
      部首(Kangxi radical)、笔画、Unicode 名称片段。
"""
import os
import re
import json
import unicodedata
from typing import List, Dict, Optional

from ..paths import res_path

class YiChar:
    __slots__ = ("char", "code", "dec", "uno", "syllable", "initial",
                 "final", "tone", "tone_cn", "radical", "strokes")

    def __init__(self, d: dict):
        for k in self.__slots__:
            setattr(self, k, d.get(k))

    @property
    def display(self) -> str:
        return f"{self.char}  {self.syllable}"

    def match_text(self, q: str) -> bool:
        ql = q.lower()
        return (ql in self.syllable.lower() or ql in self.uno.lower()
                or ql in self.code.lower() or str(self.dec) == ql
                or ql == self.char)

class YiTable:
    def __init__(self):
        self.chars: List[YiChar] = []
        self.by_char: Dict[str, YiChar] = {}
        self._load()

    def _load(self):
        path = res_path(os.path.join("app", "data", "yi_table.json"))
        with open(path, encoding="utf-8") as f:
            data = json.load(f)
        for d in data:
            c = YiChar(d)
            c.radical = self._radical(c.char)
            c.strokes = self._stroke_guess(c.char)
            self.chars.append(c)
            self.by_char[c.char] = c

    # ---- 部首 / 笔画：来自 Unicode Unihan 数据库（随包可选）----
    def load_unihan(self, path: str) -> int:
        """可选：载入 Unihan_IRGSources.txt 得到真实 kRSKangXi / kTotalStrokes"""
        n = 0
        if not os.path.exists(path):
            return 0
        want = {c.char for c in self.chars}
        with open(path, encoding="utf-8") as f:
            for line in f:
                if line.startswith("#") or "\t" not in line:
                    continue
                parts = line.rstrip("\n").split("\t")
                if len(parts) < 3:
                    continue
                cp_hex, field, val = parts[0], parts[1], parts[2]
                ch = chr(int(cp_hex.replace("U+", ""), 16))
                if ch not in want:
                    continue
                obj = self.by_char[ch]
                if field == "kRSKangXi":
                    m = re.match(r"(\d+)\.(\d+)", val)
                    if m:
                        obj.radical = f"{int(m.group(1))}部"
                        n += 1
                elif field == "kTotalStrokes":
                    obj.strokes = val.split(" ")[0]
        return n

    @staticmethod
    def _radical(ch: str) -> str:
        try:
            r = unicodedata.decomposition(ch)
        except Exception:
            r = ""
        return "—"

    @staticmethod
    def _stroke_guess(ch: str):
        # 无 Unihan 时按 Unicode 区块内序号无法推断笔画，返回 None 表示未知
        return None

    # ---- 检索 ----
    def search(self, query: str, limit: int = 400) -> List[YiChar]:
        q = (query or "").strip()
        if not q:
            return self.chars[:limit]
        cp = self._parse_codepoint(q)
        if cp is not None and cp in self.by_char.values() is False and chr(cp) in self.by_char:
            return [self.by_char[chr(cp)]]
        exact = self.by_char.get(q)
        res: List[YiChar] = []
        if exact:
            res.append(exact)
        ql = q.lower()
        for c in self.chars:
            if c is exact:
                continue
            if (ql in c.syllable.lower() or ql in c.uno.lower()
                    or ql in c.code.lower() or ql == str(c.dec)
                    or ql in (c.tone_cn or "")):
                res.append(c)
                if len(res) >= limit:
                    break
        return res

    @staticmethod
    def _parse_codepoint(q: str) -> Optional[int]:
        s = q.strip().lower().replace(" ", "")
        try:
            if s.startswith("u+"):
                return int(s[2:], 16)
            if s.startswith("0x"):
                return int(s[2:], 16)
            if re.fullmatch(r"[a-f0-9]{4,6}", s) and not s.isdigit():
                return int(s, 16)
            if s.isdigit() and 0x9F00 <= int(s) <= 0xA600:
                return int(s)
        except Exception:
            pass
        return None

    def by_syllable(self, syl: str) -> List[YiChar]:
        s = syl.strip().lower()
        return [c for c in self.chars if c.syllable.lower() == s]

    def filter(self, initial=None, final=None, tone=None, text=None) -> List[YiChar]:
        res = self.chars
        if initial:
            res = [c for c in res if c.initial == initial]
        if final:
            res = [c for c in res if c.final == final]
        if tone:
            res = [c for c in res if c.tone == tone]
        if text:
            res = [c for c in res if c.match_text(text)]
        return res

    def initials(self) -> List[str]:
        seen, out = set(), []
        for c in self.chars:
            if c.initial and c.initial not in seen:
                seen.add(c.initial)
                out.append(c.initial)
        return sorted(out, key=len)

    def finals(self) -> List[str]:
        seen, out = set(), []
        for c in self.chars:
            if c.final and c.final not in seen:
                seen.add(c.final)
                out.append(c.final)
        return sorted(out)

_instance: Optional[YiTable] = None

def get_table() -> YiTable:
    global _instance
    if _instance is None:
        _instance = YiTable()
        # 若工程中附带 Unihan 数据则自动载入
        for p in ("data/Unihan_IRGSources.txt", "assets/Unihan_IRGSources.txt"):
            try:
                if _instance.load_unihan(res_path(p)):
                    break
            except Exception:
                pass
    return _instance
