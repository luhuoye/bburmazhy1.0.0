# -*- coding: utf-8 -*-
"""生成 ASCII 音近映射 ascii_map.json：拼音(无声调) -> [字符...]
用于用户用拉丁字母模糊搜索彝文（如 ni / nuo / bb / mg）
"""
import json, unicodedata, os
RAW2ASCII = {  # Unicode 彝文音节名用的拉丁转写 -> 凉山规范方案常用写法
 "hx":"hx","rr":"r","zy":"zy","ny":"ny","nd":"nd","mg":"mg","nb":"nb","nr":"nr",
 "sh":"sh","ch":"ch","zh":"zh","gg":"g","kg":"k","hm":"hm","hl":"hl","hn":"hn",
 "ng":"ng","mp":"p","nt":"t","n":"n","m":"m","l":"l","r":"r","s":"s","z":"z",
 "c":"c","j":"j","q":"q","y":"y","v":"v","t":"t","d":"d","p":"p","b":"b","g":"g",
 "k":"k","h":"h","f":"f","w":"w","x":"x","by":"b","py":"p","gy":"g","ky":"k","hy":"h","ly":"l","ry":"r",
}
m = {}
for cp in range(0xA000, 0xA48D):
    ch = chr(cp)
    n = unicodedata.name(ch, "")
    if not n.startswith("YI SYLLABLE"): continue
    s = n.replace("YI SYLLABLE ", "")
    if s[-1:] in "TXP": s = s[:-1]
    s = s.lower()
    for ini in sorted(RAW2ASCII, key=len, reverse=True):
        if s.startswith(ini) and len(s) > len(ini):
            key = RAW2ASCII[ini] + s[len(ini):]
            break
    else:
        key = s
    m.setdefault(key, []).append(ch)
os.makedirs("app/data", exist_ok=True)
json.dump(m, open("app/data/ascii_map.json","w",encoding="utf-8"), ensure_ascii=False, separators=(",",":"))
print(len(m), "syllables")
