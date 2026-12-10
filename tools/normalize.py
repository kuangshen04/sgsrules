"""Normalize generated markdown: fullwidth angle brackets for sentence-part marks,
un-escaping, and repair of accidentally converted HTML comments.

usage: python tools/normalize.py [--dry]
"""
import glob
import os
import re
import sys

ROOT = os.path.dirname(os.path.dirname(os.path.abspath(__file__)))
DOCS = os.path.join(ROOT, "docs")

CJK = r"\u3000-\u303f\u4e00-\u9fff\uff00-\uffef"
PAIR = re.compile(rf"<([^<>\n]{{0,60}}?[{CJK}][^<>\n]{{0,60}}?)>")
# 合法的 HTML 标签不参与「句子成分标记」转换
HTML_TAG = re.compile(
    r"</?(?:details|summary|br|hr|sub|sup|kbd|b|i|em|strong|code|span|div|p|table|tr|td|th"
    r"|SeatRing|Table3v3|ChainTransmission)\b[^<>]*>",
    re.I,
)


def fix(text):
    # repair mangled comments first
    text = text.replace("＜!--", "<!--").replace("--＞", "-->")
    # drop redundant escapes around angle brackets
    text = text.replace("\\<", "<").replace("\\>", ">")
    text = text.replace("\\＜", "＜").replace("\\＞", "＞")
    # protect real HTML comments
    comments = []

    def stash(m):
        comments.append(m.group(0))
        return f"\x00{len(comments)-1}\x00"

    text = re.sub(r"<!--.*?-->", stash, text, flags=re.S)
    text = HTML_TAG.sub(stash, text)
    # <一名角色> -> ＜一名角色＞
    text = PAIR.sub(lambda m: f"＜{m.group(1)}＞", text)
    # remaining short angle-bracket spans (e.g. <X>, <……>) are sentence-part marks too
    text = re.sub(r"<([^<>\n]{1,40})>", lambda m: f"＜{m.group(1)}＞", text)
    # restore comments
    text = re.sub(r"\x00(\d+)\x00", lambda m: comments[int(m.group(1))], text)
    # 〖〗 -> 【】, stray full-width spaces
    text = text.replace("〖", "【").replace("〗", "】")
    text = re.sub(r"[ \t]+\n", "\n", text)
    text = re.sub(r"\n{4,}", "\n\n\n", text)
    return text


def main():
    dry = "--dry" in sys.argv
    changed = []
    for path in glob.glob(os.path.join(DOCS, "**", "*.md"), recursive=True):
        with open(path, encoding="utf-8") as f:
            src = f.read()
        out = fix(src)
        if out != src:
            changed.append(path)
            if not dry:
                with open(path, "w", encoding="utf-8", newline="\n") as f:
                    f.write(out)
    print(f"{len(changed)} files changed")
    for p in changed:
        print("  ", os.path.relpath(p, ROOT))


if __name__ == "__main__":
    main()
