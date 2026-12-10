#!/usr/bin/env python3
# -*- coding: utf-8 -*-
"""从 index.html（TiddlyWiki 2.8.1 单文件）批量提取武将 / 卡牌信息，导出为 JSON。

用法:
    python tools/extract_sgs_json.py [源文件] [输出目录]

默认读取仓库根目录的 index.html，向 data/ 写出:
    sgs_data.json    完整数据（meta + heroes + cards）
    sgs_heroes.json  仅武将
    sgs_cards.json   仅卡牌

数据来源为 wiki 中各条目的信息表与「技能描述 / 游戏牌描述」段落；
字段含义见 data/README.md。
"""

from __future__ import annotations

import json
import os
import re
import sys
from datetime import datetime

ROOT = os.path.dirname(os.path.dirname(os.path.abspath(__file__)))

# ---------------------------------------------------------------- 常量映射

# 武将 tags 里的 "X势力武将" → 势力
FACTION_TAGS = {
    "魏势力武将": "魏",
    "蜀势力武将": "蜀",
    "吴势力武将": "吴",
    "群势力武将": "群",
    "神武将": "神",
    "西势力武将": "西",
}

# 势力 → 编号前缀里的英文代码
FACTION_CODE = {"魏": "WEI", "蜀": "SHU", "吴": "WU", "群": "QUN", "神": "LE", "西": "WEST"}

# 卡牌所属包代码 → 包名（据 wiki《游戏牌》图例与《标准版》《三国杀国战》条目）
PACK_NAMES = {
    "标": "标准版",
    "破": "界限突破",
    "军": "军争篇",
    "EX": "EX",
    "SP": "SP",
    "国标": "国战标准版",
    "国势": "国战势包",
    "国阵": "国战阵包",
    "3v3": "3v3",
    "1v1": "1v1",
    "S": "英文版（Standard）",
}

# 武将编号前缀 → 平行模式（G./V./D. 分别对应国战、3v3、1v1 的独立编号）
CODE_PREFIX_MODES = {"G.": "国战", "V.": "3v3", "D.": "1v1"}

SUIT_COLOR = {"♠": "黑", "♣": "黑", "♥": "红", "♦": "红"}

CARD_TAGS = ("基本牌", "锦囊牌", "装备牌", "标志牌")

# 原文勘误：这四张牌的「子类」列被误写作「武器」，但站内《游戏牌》图例把它们
# 归在「防具」，英文行亦作 Armor。导出时按防具更正，并在 meta.corrections 记录。
SUBTYPE_FIXES = {
    "仁王盾": ("武器", "防具"),
    "八卦阵": ("武器", "防具"),
    "白银狮子": ("武器", "防具"),
    "藤甲": ("武器", "防具"),
}

DEFAULT_SECTION = "默认"
EN_SECTION_TITLES = ("english", "en", "abilities", "英文")

PIPE_PLACEHOLDER = "\x00"


# ---------------------------------------------------------------- 文本工具

def unescape_html(text: str) -> str:
    """TiddlyWiki 对正文做过一次 HTML 转义；再还原作者写的字符实体。"""
    import html as _html

    text = _html.unescape(text)
    text = re.sub(r"&#(\d+);", lambda m: chr(int(m.group(1))), text)
    text = re.sub(r"&#x([0-9a-fA-F]+);", lambda m: chr(int(m.group(1), 16)), text)
    return text


def mask_pipes(text: str) -> str:
    """替换 [[...]] 内部的竖线，避免切断表格单元格。"""
    return re.sub(r"\[\[[^\]]*\]\]", lambda m: m.group(0).replace("|", PIPE_PLACEHOLDER), text)


def unmask_pipes(text: str) -> str:
    return text.replace(PIPE_PLACEHOLDER, "|")


def strip_markup(text: str) -> str:
    """去掉 TiddlyWiki 行内标记，得到纯文本。"""
    s = unmask_pipes(text)
    s = re.sub(r"@@[^;@]*?;(.*?)@@", r"\1", s, flags=re.S)  # @@class;text@@
    s = re.sub(r"@@(.*?)@@", r"\1", s, flags=re.S)
    s = re.sub(r"\{\{\{(.*?)\}\}\}", r"\1", s, flags=re.S)  # {{{等宽}}}
    s = re.sub(r"'''(.*?)'''", r"\1", s, flags=re.S)
    s = s.replace("''", "")
    s = re.sub(r"(?<![\w])~([A-Za-z\u4e00-\u9fff])", r"\1", s)  # ~转义
    return s.strip()


def link_display(text: str) -> str:
    """[[显示文字|目标]] → 显示文字；[[目标]] → 目标。"""
    s = re.sub(r"\[\[([^\]|]*)\|([^\]]*)\]\]", lambda m: m.group(1), text)
    return re.sub(r"\[\[([^\]]*)\]\]", lambda m: m.group(1), s)


def plain(text: str) -> str:
    return strip_markup(link_display(text))


def link_target(text: str) -> str:
    """[[显示文字|目标]] → 目标；[[目标]] → 目标。"""
    s = re.sub(r"\[\[([^\]|]*)\|([^\]]*)\]\]", lambda m: m.group(2), text)
    s = re.sub(r"\[\[([^\]]*)\]\]", lambda m: m.group(1), s)
    return plain(s)


def squash(s: str) -> str:
    return re.sub(r"[ \t\u3000]+", " ", s).strip()


def squash_multiline(s: str) -> str:
    return "\n".join(squash(x) for x in s.split("\n") if x.strip())


def plain_block(text: str) -> str:
    """块级文本 → 纯文本（保留段落换行，去掉行首的 > 引用符）。"""
    s = strip_markup(unmask_pipes(text))
    s = re.sub(r"^>+", "", s, flags=re.M)
    return squash_multiline(s)


# ------------------------------------------------- TiddlyWiki {{class{...}}} 块
# 站内用 {{normal{...}}} / {{tucao{...}}} 包裹“现行文本 / 吐槽（旧版）文本”，
# 对应 CSS 里的 .normal{display:block} 与 .tucao{display:none}。

BLOCK_OPEN = re.compile(r"\{\{([\w][\w ]*)\{")


def iter_brace_blocks(text: str):
    """产出最外层 {{类名{ 内容 }}} 块：(类名, 内容, 起点, 终点)。"""
    pos = 0
    while True:
        m = BLOCK_OPEN.search(text, pos)
        if not m:
            return
        cls = m.group(1)
        cstart = m.end()
        depth = 1
        j = cstart
        end = None
        close = cstart
        while j < len(text):
            m2 = BLOCK_OPEN.search(text, j)
            m3 = text.find("}}}", j)
            if m3 == -1:
                break
            if m2 and m2.start() < m3:
                depth += 1
                j = m2.end()
            else:
                depth -= 1
                close = m3
                if depth == 0:
                    end = m3 + 3
                    break
                j = m3 + 3
        if end is None:
            return
        yield cls, text[cstart:close], m.start(), end
        pos = end


def process_blocks(text: str, drop: tuple[str, ...] = ()) -> str:
    """展开 {{类名{...}}}：drop 里的类整块删除，其余保留内容。"""
    out: list[str] = []
    last = 0
    for cls, content, start, end in iter_brace_blocks(text):
        out.append(text[last:start])
        last = end
        if cls not in drop:
            out.append(content)
    out.append(text[last:])
    return "".join(out)


def split_skill_names(s: str) -> list[str]:
    """按 、 切分技能名，括号内的 、 不切（如「魂姿（英姿、英魂）」）。"""
    out: list[str] = []
    depth = 0
    cur = ""
    for ch in s:
        if ch in "（(":
            depth += 1
        elif ch in "）)":
            depth = max(0, depth - 1)
        if ch == "、" and depth == 0:
            out.append(cur)
            cur = ""
        else:
            cur += ch
    out.append(cur)
    return [x.strip() for x in out if x.strip()]


# ---------------------------------------------------------------- 表格工具

def split_cells(line: str) -> list[str]:
    s = mask_pipes(line.strip())
    if s.startswith("|"):
        s = s[1:]
    if s.endswith("|"):
        s = s[:-1]
    return [unmask_pipes(c.strip()) for c in s.split("|")]


def parse_table(lines: list[str], start: int) -> list[list[str]]:
    """读取 start 行开始的连续表格；`~` 表示沿用上一行同列。"""
    rows: list[list[str]] = []
    prev: list[str] = []
    i = start
    while i < len(lines) and lines[i].startswith("|"):
        cells = split_cells(lines[i])
        i += 1
        if all(c.startswith("!") or c.startswith(">") or c == "" for c in cells):
            continue  # 表头行
        resolved = [prev[k] if (c == "~" and k < len(prev)) else c for k, c in enumerate(cells)]
        rows.append(resolved)
        prev = resolved
    return rows


# ---------------------------------------------------------------- 章节工具

def parse_sections(body: str) -> dict:
    """把正文按 !/!!/!!! 拆成三级结构。"""
    root: dict = {"preamble": [], "blocks": []}
    cur1 = cur2 = cur3 = None
    for raw in body.split("\n"):
        if raw.startswith("!!!"):
            if cur2 is not None:
                cur3 = {"title": raw[3:].strip(), "lines": []}
                cur2["sub"].append(cur3)
            continue
        if raw.startswith("!!"):
            if cur1 is not None:
                cur2 = {"title": raw[2:].strip(), "lines": [], "sub": []}
                cur1["sub"].append(cur2)
                cur3 = None
            continue
        if raw.startswith("!"):
            cur1 = {"title": raw[1:].strip(), "lines": [], "sub": []}
            root["blocks"].append(cur1)
            cur2 = cur3 = None
            continue
        if cur3 is not None:
            cur3["lines"].append(raw)
        elif cur2 is not None:
            cur2["lines"].append(raw)
        elif cur1 is not None:
            cur1["lines"].append(raw)
        else:
            root["preamble"].append(raw)
    return root


def text_of(lines: list[str]) -> str:
    s = "\n".join(lines)
    s = re.sub(r"\n{3,}", "\n\n", s)
    return s.strip("\n")


def is_en_title(title: str) -> bool:
    return title.strip().lower() in EN_SECTION_TITLES


def parse_skill_block(text: str) -> tuple[list[dict], list[str]]:
    """解析中文技能段：''技能名''——[[''类型'']]。描述 / >注。"""
    skills: list[dict] = []
    preamble: list[str] = []
    cur: dict | None = None

    for raw in text.split("\n"):
        line = raw.strip()
        if not line:
            continue
        if line.startswith("''"):
            m = re.match(r"^''([^']{1,40})''(?:——|—|--)?(.*)$", line)
            if m:
                name = m.group(1)
                rest = m.group(2)
                types: list[str] = []
                tm = re.match(r"^\s*''([^']{1,12})''(.*)$", rest)
                if tm:
                    types = [tm.group(1)]
                    rest = tm.group(2)
                rest = re.sub(r"^[。．.：:，,、\s]+", "", rest)
                cur = {"name": name, "types": types, "description": plain(rest), "notes": []}
                skills.append(cur)
                continue
        if line.startswith(">"):
            note = plain(re.sub(r"^>+", "", line))
            if not note:
                continue
            (cur["notes"] if cur is not None else preamble).append(note)
            continue
        body = plain(line)
        if not body:
            continue
        if cur is not None:
            cur["description"] = (cur["description"] + "\n" + body).strip()
        else:
            preamble.append(body)

    for sk in skills:
        sk["description"] = squash_multiline(sk["description"])
        sk["notes"] = [squash(n) for n in sk["notes"] if squash(n)]
    return skills, preamble


def parse_images(block: str) -> list[dict]:
    labels: list[str] = []
    imgs: list[str] = []
    for line in block.split("\n"):
        if line.strip().startswith("|!"):
            labels = [c.lstrip("!").strip() for c in split_cells(line) if c.strip()]
        elif "[img[" in line:
            imgs = [x.strip() for x in re.findall(r"\[img\[([^\]]*)\]\]", line)]
    return [
        {"label": labels[k] if k < len(labels) else None, "path": p}
        for k, p in enumerate(imgs)
        if p
    ]


# ---------------------------------------------------------------- 条目识别

def classify(tags: list[str]) -> str:
    if any(t.endswith("武将") for t in tags):
        return "hero"
    if any(t in CARD_TAGS for t in tags):
        return "card"
    return "other"


def load_tiddlers(path: str) -> list[dict]:
    src = open(path, encoding="utf-8").read()
    pat = re.compile(r'<div title="([^"]*)"([^>]*)>\s*<pre>(.*?)</pre>', re.S)
    out = []
    for m in pat.finditer(src):
        tags: list[str] = []
        mt = re.search(r'tags="([^"]*)"', m.group(2))
        if mt:
            tags = unescape_html(mt.group(1)).split()
        out.append(
            {
                "title": unescape_html(m.group(1)),
                "tags": tags,
                "body": unescape_html(m.group(3)),
            }
        )
    return out


# ---------------------------------------------------------------- 武将

def split_code(code: str) -> tuple[str | None, str | None]:
    m = re.match(r"^([A-Za-z.\u2606]+)\s+(\S.*)$", code)
    if m:
        return m.group(1), m.group(2).strip()
    m = re.match(r"^(\D*?)\s*(\d.*)$", code)
    if m:
        return (m.group(1).strip() or None), m.group(2).strip()
    return None, None


def code_mode(code: str) -> str | None:
    for pref, mode in CODE_PREFIX_MODES.items():
        if code.startswith(pref):
            return mode
    return None


def parse_hero(t: dict, warnings: list[str]) -> dict:
    body, tags, title = t["body"], t["tags"], t["title"]
    lines = body.split("\n")

    rows_raw: list[list[str]] = []
    for i, line in enumerate(lines):
        if line.startswith("|!编号") and "!势力" in line:
            rows_raw = parse_table(lines, i)
            break
    if not rows_raw:
        warnings.append(f"[武将] {title}: 未找到武将信息表")

    versions: list[dict] = []
    for cells in rows_raw:
        if len(cells) < 7:
            warnings.append(f"[武将] {title}: 表格列数不足 {cells}")
            continue
        code, faction, name_cell, epithet, gender, hp, skill_cell = cells[:7]
        name_disp = plain(name_cell)
        gender_c = plain(gender)
        is_en = bool(re.fullmatch(r"[A-Za-z ()0-9.\-·]+", plain(faction))) or gender_c in ("Male", "Female")
        try:
            hp_val: float | int | None = float(plain(hp)) if plain(hp) else None
            if hp_val is not None and float(hp_val).is_integer():
                hp_val = int(hp_val)
        except ValueError:
            hp_val = None
            warnings.append(f"[武将] {title}: 体力无法解析 {hp!r}")
        code_c = plain(code)
        prefix, number = split_code(code_c)
        ver = {
            "code": code_c,
            "codePrefix": prefix,
            "codeNumber": number,
            "faction": plain(faction),
            "name": name_disp,
            "nameTarget": link_target(name_cell),
            "gender": gender_c,
            "hp": hp_val,
            "skills": (
                [s.strip() for s in re.split(r"[,，、]", plain(skill_cell)) if s.strip()]
                if is_en
                else split_skill_names(plain(skill_cell))
            ),
            "mode": code_mode(code_c),
            "lang": "en" if is_en else "zh",
        }
        if is_en:
            ver["edition"] = plain(epithet) or None
        else:
            ver["epithet"] = plain(epithet) or None
        versions.append(ver)

    zh_rows = [v for v in versions if v["lang"] == "zh"]
    en_rows = [v for v in versions if v["lang"] == "en"]
    master = zh_rows[0] if zh_rows else (versions[0] if versions else None)

    faction = next((FACTION_TAGS[x] for x in tags if x in FACTION_TAGS), None)
    if faction is None and master and master["faction"] and not master["faction"].isascii():
        faction = master["faction"]
    gender = "女" if "女性武将" in tags else "男" if "男性武将" in tags else (master["gender"] if master else None)
    pack_tags = [
        x[:-2] for x in tags if x.endswith("武将") and x not in FACTION_TAGS and x not in ("男性武将", "女性武将")
    ]

    # ---- 技能描述（{{normal{...}}} 展开为现行文本；{{tucao{...}}} 为旧版/吐槽，另存）
    tucao_blocks = [c for cls, c, _, _ in iter_brace_blocks(body) if cls == "tucao"]
    body_text = process_blocks(body, drop=("tucao", "img"))

    zh_block = en_block = None
    for blk in parse_sections(body_text)["blocks"]:
        if blk["title"] in ("技能描述", "武将技能"):
            zh_block = blk
        elif is_en_title(blk["title"]):
            en_block = blk

    mode_skills: dict[str, list[dict]] = {}
    mode_text: dict[str, str] = {}
    preamble: list[str] = []
    en_parts: list[str] = []

    def take_section(title_: str, text: str) -> None:
        key = squash(title_)
        sk, pre = parse_skill_block(text)
        mode_skills[key] = sk
        mode_text[key] = plain_block(text)
        preamble.extend(pre)

    if zh_block is not None:
        base = text_of(zh_block["lines"])
        if base:
            take_section(DEFAULT_SECTION, base)
        for sub in zh_block["sub"]:
            if is_en_title(sub["title"]):
                en_parts.append(render_sub(sub))
                continue
            if sub["sub"]:
                for ss in sub["sub"]:
                    take_section(f"{squash(sub['title'])}/{squash(ss['title'])}", text_of(ss["lines"]))
                mode_text[squash(sub["title"])] = plain_block(render_sub(sub))
                mode_skills.setdefault(squash(sub["title"]), [])
                continue
            take_section(sub["title"], text_of(sub["lines"]))
    if en_block is not None:
        en_parts.insert(0, render_sub(en_block))

    # 合并同名同描述技能，记录出现过的模式
    merged: list[dict] = []
    index: dict[tuple, dict] = {}
    for mode, sks in mode_skills.items():
        for sk in sks:
            key = (sk["name"], sk["description"], tuple(sk["types"]))
            if key in index:
                if mode not in index[key]["modes"]:
                    index[key]["modes"].append(mode)
                for n in sk["notes"]:
                    if n not in index[key]["notes"]:
                        index[key]["notes"].append(n)
            else:
                item = dict(sk, modes=[mode])
                index[key] = item
                merged.append(item)

    # 表内技能名与描述中解析出的技能名对不上时提示（原文可能缺描述）
    parsed_names = {sk["name"] for sk in merged}
    table_names: set[str] = set()
    for v in zh_rows:
        for s in v["skills"]:
            table_names.add(re.sub(r"[（(].*?[）)]", "", s).strip())
    missing = sorted(n for n in table_names if n and n not in parsed_names and not n.isascii())
    if missing:
        warnings.append(f"[武将] {title}: 信息表列有 {missing}，但技能描述段落中未找到对应条目")

    # ---- 图片
    images: list[dict] = []
    for m in re.finditer(r"\{\{img\{(.*?)\}\}\}", body, re.S):
        images.extend(parse_images(m.group(1)))

    # ---- 吐槽（表格型的 {{tucao{|!吐槽|...|}}}）与旧版技能异文
    comment = None
    alternates: list[str] = []
    for block in tucao_blocks:
        if "|!吐槽|" in block:
            cells: list[str] = []
            for line in block.split("\n"):
                if line.strip().startswith("|"):
                    cells.extend(split_cells(line))
            comment = squash(" ".join(plain(c) for c in cells if c and not c.startswith("!"))) or None
        else:
            text = plain_block(block)
            if text:
                alternates.append(text)

    # ---- 同名区分
    distinguish: list[str] = []
    md = re.search(r"◇本条目不是(.*?)。", body)
    if md:
        distinguish = [plain(x) for x in re.findall(r"\[\[[^\]]*\]\]", md.group(1))]

    hp_by_mode = {v["mode"]: v["hp"] for v in versions if v["mode"] and v["hp"] is not None}
    skill_en: list[str] = []
    for v in en_rows:
        for s in v["skills"]:
            if s not in skill_en:
                skill_en.append(s)

    hero = {
        "title": title,
        "name": master["name"] if (master and zh_rows) else title,
        "nameEn": (en_rows[0]["name"] if en_rows else None) or (master["name"] if master and not zh_rows else None),
        "epithet": master.get("epithet") if master else None,
        "faction": faction,
        "factionCode": FACTION_CODE.get(faction) if faction else None,
        "gender": gender,
        "hp": master["hp"] if master else None,
        "hpByMode": hp_by_mode,
        "skillNames": master["skills"] if master else [],
        "skillNamesEn": skill_en,
        "packs": pack_tags,
        "codes": list(dict.fromkeys(v["code"] for v in versions if v["code"])),
        "versions": versions,
        "skills": merged,
        "skillText": mode_text,
        "english": "\n\n".join(plain_block(p) for p in en_parts if p.strip()) or None,
        "images": images,
        "distinguishFrom": distinguish,
        "comment": comment,
        "alternates": alternates,
        "tags": tags,
        "raw": body,
        "source": "index.html",
    }
    if preamble:
        hero["notes"] = preamble
    return hero


def render_sub(sub: dict) -> str:
    """把 !! 节（可能含 !!! 子节）还原为带 ### 小标题的文本。"""
    parts = []
    base = text_of(sub["lines"])
    if base:
        parts.append(base)
    for ss in sub["sub"]:
        parts.append(f"### {ss['title']}\n{text_of(ss['lines'])}")
    return "\n\n".join(parts)


# ---------------------------------------------------------------- 卡牌

def parse_suits(text: str) -> list[dict]:
    s = strip_markup(text)
    out = []
    for m in re.finditer(r"([♠♥♦♣])\s*\(+([0-9A-Za-z/]+)\)*", s):
        suit = m.group(1)
        out.append(
            {
                "suit": suit,
                "ranks": [r for r in m.group(2).split("/") if r],
                "color": SUIT_COLOR[suit],
            }
        )
    return out


def parse_card(t: dict, warnings: list[str], corrections: list[dict]) -> dict:
    body, tags, title = t["body"], t["tags"], t["title"]
    lines = body.split("\n")

    rows_raw: list[list[str]] = []
    marker = False
    for i, line in enumerate(lines):
        if line.startswith("|!类别"):
            rows_raw = parse_table(lines, i)
            break
        if line.startswith("|!编号") and "|!名称" in line:
            rows_raw = parse_table(lines, i)
            marker = True
            break
    if not rows_raw:
        warnings.append(f"[卡牌] {title}: 未找到卡牌信息表")

    versions: list[dict] = []
    if marker:
        for cells in rows_raw:
            if len(cells) < 2:
                continue
            versions.append(
                {
                    "code": plain(cells[0]),
                    "name": plain(cells[1]),
                    "category": "标志牌",
                    "subtype": None,
                    "pack": None,
                    "packName": None,
                    "count": None,
                    "suitCount": 0,
                    "countMatchesSuits": None,
                    "cards": [],
                    "rawSuit": None,
                    "lang": "zh",
                }
            )
    else:
        for cells in rows_raw:
            if len(cells) < 6:
                warnings.append(f"[卡牌] {title}: 表格列数不足 {cells}")
                continue
            category, subtype, name_cell, pack, count, suit = cells[:6]
            category_c, pack_c = plain(category), plain(pack)
            is_en = bool(re.fullmatch(r"[A-Za-z /()0-9\-]+", category_c)) or pack_c == "S"
            cards = parse_suits(suit)
            suit_n = sum(len(c["ranks"]) for c in cards)
            try:
                cnt: int | None = int(plain(count))
            except ValueError:
                cnt = None
            match = None if cnt is None else cnt == suit_n
            if match is False:
                warnings.append(
                    f"[卡牌] {title}/{pack_c}: 小计 {cnt} 与花色明细 {suit_n} 不符（原文如此，已按花色列出）"
                )
            versions.append(
                {
                    "code": None,
                    "name": plain(name_cell),
                    "category": category_c,
                    "subtype": plain(subtype),
                    "pack": pack_c,
                    "packName": PACK_NAMES.get(pack_c),
                    "count": cnt,
                    "suitCount": suit_n,
                    "countMatchesSuits": match,
                    "cards": cards,
                    "rawSuit": plain(suit),
                    "lang": "en" if is_en else "zh",
                }
            )

    # ---- 子类勘误（原文把防具写成武器）
    subtype_original = None
    fix = SUBTYPE_FIXES.get(title)
    if fix:
        wrong, right = fix
        if any(v["subtype"] == wrong for v in versions):
            for v in versions:
                if v["subtype"] == wrong:
                    v["subtype"] = right
            subtype_original = wrong
            corrections.append(
                {
                    "title": title,
                    "field": "subtype",
                    "from": wrong,
                    "to": right,
                    "reason": "条目「子类」列误作「武器」；站内《游戏牌》图例归为防具，英文行作 Armor",
                }
            )
            warnings.append(f"[卡牌] {title}: 子类原文作『{wrong}』，已更正为『{right}』")

    zh_rows = [v for v in versions if v["lang"] == "zh"]
    en_rows = [v for v in versions if v["lang"] == "en"]
    master = zh_rows[0] if zh_rows else (versions[0] if versions else None)

    # ---- 描述
    desc: dict[str, str] = {}
    en_parts: list[str] = []
    for blk in parse_sections(body)["blocks"]:
        if blk["title"] not in ("游戏牌描述", "标志描述", "卡牌描述"):
            continue
        base = text_of(blk["lines"])
        if base:
            desc[DEFAULT_SECTION] = plain_block(base)
        for sub in blk["sub"]:
            if is_en_title(sub["title"]):
                en_parts.append(render_sub(sub))
                continue
            text = render_sub(sub)
            if sub["sub"]:
                for ss in sub["sub"]:
                    en_parts.append(f"### {ss['title']}\n{text_of(ss['lines'])}")
                continue
            desc[squash(sub["title"])] = plain_block(text)

    full = "\n".join(desc.values()) + "\n" + "\n".join(en_parts)
    attack_range = None
    m = re.search(r"（\s*攻击范围\s*[：:]\s*(\d+(?:\.\d+)?)\s*）", full) or re.search(
        r"\(\s*Attack Range\s*[：:]\s*(\d+(?:\.\d+)?)\s*\)", full, re.I
    )
    if m:
        attack_range = float(m.group(1))
        if attack_range.is_integer():
            attack_range = int(attack_range)

    names: list[str] = []
    for v in zh_rows or versions:
        if v["name"] and v["name"] not in names:
            names.append(v["name"])
    packs: list[str] = []
    for v in zh_rows:
        if v["pack"] and v["pack"] not in packs:
            packs.append(v["pack"])
    packs_en: list[str] = []
    for v in en_rows:
        if v["pack"] and v["pack"] not in packs_en:
            packs_en.append(v["pack"])
    # 英文表是同一批牌的对照表，可与中文行重复，故分开汇总
    per_pack: dict[str, int] = {}
    for v in zh_rows:
        if v["pack"] and v["count"] is not None:
            per_pack[v["pack"]] = per_pack.get(v["pack"], 0) + v["count"]
    per_pack_en: dict[str, int] = {}
    for v in en_rows:
        if v["pack"] and v["count"] is not None:
            per_pack_en[v["pack"]] = per_pack_en.get(v["pack"], 0) + v["count"]

    if master and master["subtype"] == "武器" and attack_range is None:
        warnings.append(
            f"[卡牌] {title}: 子类标为『武器』但描述中没有攻击范围（原条目如此）"
        )

    card = {
        "title": title,
        "name": master["name"] if master else title,
        "nameEn": en_rows[0]["name"] if en_rows else None,
        "names": names,
        "category": master["category"] if master else None,
        "categoryEn": en_rows[0]["category"] if en_rows else None,
        "subtype": master["subtype"] if master else None,
        "subtypeEn": en_rows[0]["subtype"] if en_rows else None,
        "packs": packs,
        "packNames": [PACK_NAMES.get(p) for p in packs],
        "packsEn": packs_en,
        "countsByPack": per_pack,
        "countsByPackEn": per_pack_en,
        "mainCount": master["count"] if master else None,
        "attackRange": attack_range,
        "versions": versions,
        "descriptions": desc,
        "english": "\n\n".join(plain_block(p) for p in en_parts if p.strip()) or None,
        "tags": tags,
        "raw": body,
        "source": "index.html",
    }
    if subtype_original:
        card["subtypeOriginal"] = subtype_original
    if marker:
        card.pop("attackRange", None)
    return card


# ---------------------------------------------------------------- 主流程

def main() -> int:
    src = sys.argv[1] if len(sys.argv) > 1 else os.path.join(ROOT, "index.html")
    out_dir = sys.argv[2] if len(sys.argv) > 2 else os.path.join(ROOT, "data")
    if not os.path.isfile(src):
        print(f"找不到源文件: {src}", file=sys.stderr)
        return 1

    tiddlers = load_tiddlers(src)
    warnings: list[str] = []
    corrections: list[dict] = []
    heroes, cards = [], []
    for t in tiddlers:
        kind = classify(t["tags"])
        if kind == "hero":
            heroes.append(parse_hero(t, warnings))
        elif kind == "card":
            cards.append(parse_card(t, warnings, corrections))
    heroes.sort(key=lambda h: h["title"])
    cards.sort(key=lambda c: c["title"])

    meta = {
        "source": os.path.basename(src),
        "sourceBytes": os.path.getsize(src),
        "siteTitle": next((t["body"].strip() for t in tiddlers if t["title"] == "SiteTitle"), None),
        "siteSubtitle": next((t["body"].strip() for t in tiddlers if t["title"] == "SiteSubtitle"), None),
        "generator": "TiddlyWiki 2.8.1",
        "extractedAt": datetime.now().astimezone().isoformat(timespec="seconds"),
        "counts": {
            "heroes": len(heroes),
            "cards": len(cards),
            "heroVersions": sum(len(h["versions"]) for h in heroes),
            "cardVersions": sum(len(c["versions"]) for c in cards),
        },
        "packCodeNames": PACK_NAMES,
        "corrections": corrections,
        "warnings": warnings,
    }
    data = {"meta": meta, "heroes": heroes, "cards": cards}

    os.makedirs(out_dir, exist_ok=True)
    for fn, payload in (
        ("sgs_data.json", data),
        ("sgs_heroes.json", {"meta": meta, "heroes": heroes}),
        ("sgs_cards.json", {"meta": meta, "cards": cards}),
    ):
        with open(os.path.join(out_dir, fn), "w", encoding="utf-8") as f:
            json.dump(payload, f, ensure_ascii=False, indent=2)

    print(f"武将 {len(heroes)} 条 / 卡牌 {len(cards)} 条")
    print(f"武将版本行 {meta['counts']['heroVersions']} / 卡牌版本行 {meta['counts']['cardVersions']}")
    print(f"输出目录 {out_dir}")
    for fn in ("sgs_data.json", "sgs_heroes.json", "sgs_cards.json"):
        print(f"  {fn}: {os.path.getsize(os.path.join(out_dir, fn))} bytes")
    if warnings:
        print(f"\n警告 {len(warnings)} 条：")
        for w in warnings:
            print("  -", w)
    return 0


if __name__ == "__main__":
    sys.exit(main())
