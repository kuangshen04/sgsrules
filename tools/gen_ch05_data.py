"""Generate 第五章 3.游戏牌 / 4.武将牌 markdown from the v3.0.2 JSON dataset.

usage: python tools/gen_ch05_data.py
reads : data/sgs_cards.json, data/sgs_heroes.json
writes: docs/book/ch05/3-*.md, docs/book/ch05/4-*.md
"""

import io
import json
import os
import re

ROOT = os.path.dirname(os.path.dirname(os.path.abspath(__file__)))
OUT = os.path.join(ROOT, "docs", "book", "ch05")


def load(name):
    with io.open(os.path.join(ROOT, "data", name), encoding="utf-8") as f:
        return json.load(f)


def clean(text):
    if not text:
        return ""
    text = text.replace("\r\n", "\n")
    lines = [ln.rstrip() for ln in text.split("\n")]
    return "\n".join(lines).strip()


def fmt_modes(modes):
    out = []
    for m in modes:
        if not m or m == "默认":
            continue
        m = m.replace(" & ", "、").replace("&", "、").replace("、、", "、")
        out.append(m)
    return "、".join(out)


def fmt_desc(text):
    """Plain text -> markdown blocks.

    ◆ lines become list items, 例如 lines become bolded examples, lines shaped
    like「技能名——描述」 become list items too. Paragraphs and lists are kept
    apart with blank lines so the markdown always parses as intended.
    """
    text = clean(text)
    if not text:
        return []
    entries = []
    for raw in text.split("\n"):
        line = raw.strip()
        if not line:
            continue
        if line.startswith("◆"):
            entries.append(("list", f"- {line}"))
        elif re.match(r"^例如[：:]", line):
            entries.append(("list", f"- **例如：**{line[3:].strip()}"))
        elif re.match(r"^[^\s，。；：、,.!?]{1,8}——", line):
            name, _, rest = line.partition("——")
            entries.append(("list", f"- **{name}**：{rest.strip()}"))
        else:
            entries.append(("p", line))

    out = []
    prev = None
    for kind, line in entries:
        if out and (kind == "p" or prev != "list"):
            out.append("")
        out.append(line)
        prev = kind
    return out


def details(summary, blocks):
    blocks = [b for b in blocks if b and b.strip()]
    if not blocks:
        return []
    # never let folded content contribute headings or horizontal rules
    soft = []
    for b in blocks:
        m = re.match(r"^#{1,6}\s+(.*)$", b)
        if m:
            b = f"**{m.group(1).strip()}**"
        elif re.fullmatch(r"[-*_]{3,}", b.strip()):
            b = ""
        soft.append(b)
    return ["", f"<details><summary>{summary}</summary>", ""] + soft + ["", "</details>"]


# --------------------------------------------------------------------------- cards


def suit_cells(version):
    """(♠, ♥, ♣, ♦) strings; rows that print card names keep them in parentheses."""
    named = {}
    for m in re.finditer(r"([^\s♠♥♣♦]+?)([♠♥♣♦])\(([^)]*)\)", version.get("rawSuit") or ""):
        name, suit, ranks = m.group(1), m.group(2), m.group(3)
        if not re.search(r"[A-Za-z]", name):
            named[suit] = f"{ranks}（{name}）"
    cells = {}
    for c in version.get("cards") or []:
        cells[c.get("suit")] = named.get(c.get("suit")) or "/".join(c.get("ranks") or [])
    return [cells.get(s, "") for s in ("♠", "♥", "♣", "♦")]


def card_block(card, level="###"):
    out = [f"{level} 【{card['title']}】", ""]

    cat = card.get("category") or ""
    sub = card.get("subtype") or ""
    cat_line = f"{cat} · {sub}" if sub else cat
    if cat_line:
        out.append(f"- **类别**：{cat_line}")
    if card.get("nameEn"):
        out.append(f"- **外文名**：{card['nameEn']}")
    if card.get("attackRange"):
        out.append(f"- **攻击范围**：{card['attackRange']}")
    names = [n for n in (card.get("names") or []) if n and n != card["title"]]
    if names:
        out.append(f"- **同名牌名**：{'、'.join(names)}")
    out.append("")

    versions = [v for v in card.get("versions") or [] if v.get("lang") == "zh"]
    versions = [v for v in versions if v.get("pack") or v.get("cards")]
    if versions:
        multi_name = len({v.get("name") for v in versions}) > 1
        head = "| 版本 | " + ("名称 | " if multi_name else "") + "小计 | ♠ | ♥ | ♣ | ♦ |"
        sep = "| --- | " + ("--- | " if multi_name else "") + "--- | --- | --- | --- | --- |"
        out += ["**版本与花色点数**", "", head, sep]
        for v in versions:
            row = [v.get("packName") or v.get("pack") or ""]
            if multi_name:
                row.append(v.get("name") or "")
            row.append(str(v.get("count") if v.get("count") is not None else ""))
            row.extend(suit_cells(v))
            out.append("| " + " | ".join(c or "" for c in row) + " |")
        out.append("")
        for v in versions:
            if v.get("countMatchesSuits") is False:
                out.append(
                    f"<!-- 原文数据：{v.get('packName') or v.get('pack')} 行小计 {v.get('count')}"
                    f" 与花色明细 {v.get('suitCount')} 张不符，此处按花色明细列出 -->"
                )
        if any(v.get("countMatchesSuits") is False for v in versions):
            out.append("")

    descs = card.get("descriptions") or {}
    if descs:
        out += ["**牌面描述**", ""]
        multiple = len([k for k in descs if k]) > 1
        for mode, text in descs.items():
            if multiple:
                out += [f"**{fmt_modes([mode]) or '通用'}**", ""]
            out += fmt_desc(text) + [""]

    if card.get("english"):
        out += details("英文描述", fmt_desc(card["english"]))
        out.append("")

    return out


# -------------------------------------------------------------------------- heroes

PREFIX_RANK = [
    (("G.",), 1),
    (("V.", "D."), 2),
    (("☆SP",), 4),
    (("SP", "OL", "PR"), 3),
    (("YJ",), 5),
]


def code_sort_key(hero):
    zh = [v for v in hero.get("versions") or [] if v.get("lang") == "zh"]
    code = (zh[0].get("code") if zh else "") or ""
    m = re.match(r"^(.+?)\s+(\d+)$", code)
    if not m:
        return (9, "ZZZ", 999, hero["title"])
    prefix, num = m.group(1), int(m.group(2))
    rank = 0
    for prefixes, r in PREFIX_RANK:
        if any(prefix.startswith(p) for p in prefixes):
            rank = r
            break
    return (rank, prefix, num, hero["title"])


def hero_block(hero, level="###"):
    title = hero["title"]
    epithet = hero.get("epithet")
    head = f"{level} 【{title}】" + (f" {epithet}" if epithet else "")
    out = [head, ""]

    out.append(f"- **势力**：{hero.get('faction') or ''}")
    hp = hero.get("hp")
    hp_txt = "" if hp is None else str(hp)
    by_mode = {k: v for k, v in (hero.get("hpByMode") or {}).items() if v != hp}
    if by_mode:
        extra = "、".join(f"{k} {v}" for k, v in by_mode.items())
        hp_txt = f"{hp_txt}（{extra}）" if hp_txt else extra
    if hp_txt:
        out.append(f"- **体力**：{hp_txt}")
    if hero.get("gender"):
        out.append(f"- **性别**：{hero['gender']}")
    if hero.get("nameEn"):
        out.append(f"- **外文名**：{hero['nameEn']}")
    codes = hero.get("codes") or []
    if codes:
        out.append(f"- **编号**：{'、'.join(codes)}")
    packs = [p for p in (hero.get("packs") or []) if p]
    if packs:
        out.append(f"- **扩展包**：{'、'.join(packs)}")
    dist = hero.get("distinguishFrom") or []
    if dist:
        out.append(f"- **区分**：本条目不是「{'」「'.join(dist)}」条目")
    out.append("")

    zh_versions = [v for v in hero.get("versions") or [] if v.get("lang") == "zh"]
    hero_modes = {v.get("mode") for v in zh_versions if v.get("mode")}
    if len(zh_versions) > 1:
        out += ["**版本**", "", "| 编号 | 势力 | 体力 | 技能 | 模式 |", "| --- | --- | --- | --- | --- |"]
        for v in zh_versions:
            out.append(
                "| "
                + " | ".join(
                    [
                        v.get("code") or "",
                        v.get("faction") or "",
                        "" if v.get("hp") is None else str(v.get("hp")),
                        "、".join(v.get("skills") or []),
                        v.get("mode") or "",
                    ]
                )
                + " |"
            )
        out.append("")

    skills = hero.get("skills") or []
    if skills:
        out += ["**技能**", ""]
        for sk in skills:
            types = [t for t in (sk.get("types") or []) if t]
            modes = fmt_modes(sk.get("modes") or [])
            show_mode = bool(modes) and not (len(zh_versions) == 1 and set(sk.get("modes") or []).issubset(hero_modes | {"默认"}))
            tag = " · ".join([x for x in ["、".join(types), modes if show_mode else ""] if x])
            out += [f"#### {sk.get('name') or '（无名）'}", ""]
            if tag:
                out += [f"*{tag}*", ""]
            out += fmt_desc(sk.get("description")) + [""]
            for note in sk.get("notes") or []:
                note = clean(note)
                if not note:
                    continue
                parts = [p.strip() for p in note.split("\n") if p.strip()]
                out.append(f"- {parts[0]}")
                for p in parts[1:]:
                    out.append(f"  - {p}")
                out.append("")

    for note in hero.get("notes") or []:
        note = clean(note)
        if note:
            out += [f"- {note}", ""]

    alts = [clean(a) for a in (hero.get("alternates") or []) if clean(a)]
    if alts:
        body = []
        for a in alts:
            name, _, text = a.partition("——")
            if text:
                body += [f"**{name}**", ""] + fmt_desc(text) + [""]
            else:
                body += fmt_desc(a) + [""]
        out += details("旧版技能（异文）", body)

    if hero.get("comment"):
        out += details("吐槽", fmt_desc(hero["comment"]))
        out.append("")

    if hero.get("english"):
        out += details("英文描述", fmt_desc(hero["english"]))
        out.append("")

    return out


# ---------------------------------------------------------------------------- main


def write(path, title, lines):
    text = "\n".join(["---", f"title: {title}", "---", ""] + lines)
    text = re.sub(r"\n(?:[ \t]*\n){2,}", "\n\n", text)
    text = re.sub(r"[ \t]+\n", "\n", text)
    with io.open(path, "w", encoding="utf-8", newline="\n") as f:
        f.write(text.rstrip() + "\n")
    print("wrote", os.path.relpath(path, ROOT), len(text))


def main():
    cards = load("sgs_cards.json")["cards"]
    heroes = load("sgs_heroes.json")["heroes"]
    by_title = {c["title"]: c for c in cards}

    # ---- 3.游戏牌 ----
    lines = []
    for t in ["杀", "闪", "桃", "酒"]:
        if t in by_title:
            lines += card_block(by_title[t])
    write(os.path.join(OUT, "3-basic-cards.md"), "基本牌", ["## 基本牌", ""] + lines)

    trick = [c for c in cards if c["category"] == "锦囊牌"]
    nd = sorted([c for c in trick if c["subtype"] == "非延时"], key=lambda c: c["title"])
    dl = sorted([c for c in trick if c["subtype"] == "延时"], key=lambda c: c["title"])
    lines = []
    if nd:
        lines += ["### 非延时锦囊", ""]
        for c in nd:
            lines += card_block(c)
    if dl:
        lines += ["### 延时锦囊", ""]
        for c in dl:
            lines += card_block(c)
    write(os.path.join(OUT, "3-trick-cards.md"), "锦囊牌", ["## 锦囊牌", ""] + lines)

    def equip(sub):
        return sorted([c for c in cards if c["category"] == "装备牌" and c["subtype"] == sub], key=lambda c: c["title"])

    write(os.path.join(OUT, "3-weapons.md"), "武器", ["## 武器", ""] + sum((card_block(c) for c in equip("武器")), []))
    write(os.path.join(OUT, "3-armors.md"), "防具", ["## 防具", ""] + sum((card_block(c) for c in equip("防具")), []))
    mounts = sorted(equip("坐骑") + equip("宝物"), key=lambda c: c["title"])
    write(os.path.join(OUT, "3-mounts-and-treasures.md"), "坐骑与宝物", ["## 坐骑与宝物", ""] + sum((card_block(c) for c in mounts), []))
    markers = sorted([c for c in cards if c["category"] == "标志牌"], key=lambda c: c["title"])
    write(os.path.join(OUT, "3-marker-cards.md"), "标志牌", ["## 标志牌", ""] + sum((card_block(c) for c in markers), []))

    # ---- 4.武将牌 ----
    factions = [
        ("魏", "4-heroes-wei.md", "魏势力武将"),
        ("蜀", "4-heroes-shu.md", "蜀势力武将"),
        ("吴", "4-heroes-wu.md", "吴势力武将"),
        ("群", "4-heroes-qun.md", "群势力武将"),
        ("神", "4-heroes-god.md", "神武将"),
        ("西", "4-heroes-west.md", "西势力武将"),
    ]
    for faction, fname, title in factions:
        items = sorted([h for h in heroes if h["faction"] == faction], key=code_sort_key)
        write(
            os.path.join(OUT, fname),
            title,
            [f"## {title}", ""] + sum((hero_block(h) for h in items), []),
        )


if __name__ == "__main__":
    main()
