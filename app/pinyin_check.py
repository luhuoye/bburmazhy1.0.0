"""Conservative line-level postprocessing; Unicode Yi syllable names are the source."""
import json
import re
from .paths import get_resource_path

def distance(a, b):
    row = list(range(len(b)+1))
    for i, x in enumerate(a, 1):
        nxt = [i]
        for j, y in enumerate(b, 1):
            nxt.append(min(nxt[-1]+1, row[j]+1, row[j-1]+(x != y)))
        row = nxt
    return row[-1]

class PinyinChecker:
    def __init__(self):
        self.mapping = json.loads(get_resource_path("data/yi_pinyin.json").read_text(encoding="utf8"))
        self.reverse = {}
        for c, p in self.mapping.items():
            self.reverse.setdefault(p, []).append(c)

    def check(self, text, auto_correct=False):
        """Return (text, review notes). Only check unambiguous leading Yi + Latin fields.
        Auto correction is opt-in; low-quality pages should use review-only.
        """
        lines, notes = [], []
        for number, line in enumerate(text.splitlines(), 1):
            m = re.match(r"^(\s*)([\ua000-\ua48f]+)(\s+)([A-Za-z]+)(?=\s|$|[，,。；;：:])", line)
            if not m:
                lines.append(line)
                continue
            yi, latin = m.group(2), m.group(4).lower()
            if any(c not in self.mapping for c in yi):
                notes.append(f"第 {number} 行：存在未收录彝文，需人工复核")
                lines.append(line)
                continue
            expected = "".join(self.mapping[c] for c in yi)
            if expected == latin:
                lines.append(line)
                continue
            # Find single-character substitutions whose complete romanization
            # exactly matches the OCR Latin field. Never guess on ambiguous matches.
            candidates = set()
            for i, c in enumerate(yi):
                prefix = "".join(self.mapping[x] for x in yi[:i])
                suffix = "".join(self.mapping[x] for x in yi[i+1:])
                if not latin.startswith(prefix) or not latin.endswith(suffix):
                    continue
                end = len(latin)-len(suffix) if suffix else len(latin)
                if end <= len(prefix):
                    continue
                part = latin[len(prefix):end]
                for replacement in self.reverse.get(part, []):
                    if replacement != c:
                        candidates.add(yi[:i]+replacement+yi[i+1:])
            if distance(expected, latin) <= 1 and len(candidates) == 1:
                replacement = next(iter(candidates))
                if auto_correct:
                    line = line[:m.start(2)] + replacement + line[m.end(2):]
                    notes.append(f"第 {number} 行：自动修正 {yi} → {replacement}，建议复核")
                else:
                    notes.append(f"第 {number} 行：需人工复核，候选 {replacement}（原文 {yi}）")
            else:
                notes.append(f"第 {number} 行：拼音不一致，需人工复核（查表 {expected}，识别 {latin}）")
            lines.append(line)
        return "\n".join(lines), notes
