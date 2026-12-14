# -*- coding: utf-8 -*-
"""生成 1165 个规范彝文字符表（Unicode Yi Syllables: U+A000-U+A48C）
输出 app/data/yi_table.json
字段: char, code(U+XXXX), dec, unicode_name, syllable(凉山规范彝文拼音), initial, final, tone
"""
import json, os, unicodedata

# 声调：Nuosu 四声——中平33(无标记) / 高调55(T) / 次高调34(X) / 紧喉21(P)
TONE_CN = {"": "中平 33", "T": "高调 55", "X": "次高 34", "P": "紧喉 21"}

def split_syl(name: str):
    """YI SYLLABLE NYIPX -> ('nyip','x')"""
    s = name.replace("YI SYLLABLE ", "")
    tone = ""
    if s.endswith(("T", "X", "P")):
        tone = s[-1]
        s = s[:-1]
    return s, tone

INITIALS = ["hx","rr","zy","ny","nd","mg","nb","nr","sh","ch","zh","gg","kg","mg","hl","hm",
            "hn","ng","ny","nd","mb","mp","nt","n","m","l","r","s","z","c","j","q","y",
            "v","t","d","p","b","g","k","h","f","w","n","x","by","py","gy","ky","hy","ly","ry",
            "a","e","i","o","u"]
# 按长度优先匹配
INITIALS = sorted(set(INITIALS), key=len, reverse=True)

def split_initial(base):
    for ini in INITIALS:
        if base.startswith(ini) and len(base) > len(ini):
            return ini, base[len(ini):]
    return "", base

def main():
    out = []
    for cp in range(0xA000, 0xA48D):
        ch = chr(cp)
        name = unicodedata.name(ch, "")
        if not name.startswith("YI SYLLABLE"):
            continue
        base, tone = split_syl(name)
        ini, fin = split_initial(base.lower())
        out.append({
            "char": ch,
            "code": "U+%04X" % cp,
            "dec": cp,
            "uno": name.replace("YI SYLLABLE ", ""),
            "syllable": (base + tone).lower(),
            "initial": ini,
            "final": fin,
            "tone": tone,
            "tone_cn": TONE_CN.get(tone, tone),
        })
    assert len(out) == 1165, len(out)
    os.makedirs("app/data", exist_ok=True)
    with open("app/data/yi_table.json", "w", encoding="utf-8") as f:
        json.dump(out, f, ensure_ascii=False, separators=(",", ":"))
    print("written", len(out), "chars ->", out[0], out[-1])

if __name__ == "__main__":
    main()
