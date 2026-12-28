"""Read ASV's USX 3.0 milestones into a plain-text view, without footnotes."""
from __future__ import annotations

from collections import Counter

from .model import FormatError


def read_usx3(root, code, labels):
    """Follow paired sid/eid markers, including verses spanning many paragraphs."""
    def require(condition, why):
        if not condition:
            raise FormatError(f"{code}.usx  {why}")

    require(root.get("version") == "3.0", "USX 3.0 버전 오류.")
    require(len(root) and root[0].tag == "book" and root[0].get("code") == code,
            "book 코드가 일치하지 않습니다.")
    for style, key in [("h", "short"), ("toc1", "name"), ("toc2", "short"), ("toc3", "abbr")]:
        header = root.findall(f"para[@style='{style}']")
        require(len(header) == 1 and "".join(header[0].itertext()).strip() == labels[key],
                f"{style} 헤더가 메타데이터와 다릅니다.")

    stats = Counter()
    chapters = []
    chapter_id = verse_id = None
    fragments = []
    has_note = False
    crossed = False

    def text(part):
        if verse_id is not None and part:
            fragments.append(part)

    for node in root[1:]:
        if node.tag == "chapter":
            require(verse_id is None, f"{verse_id} 절 종료 표식이 없습니다.")
            if "sid" in node.attrib:
                n = str(len(chapters) + 1)
                require(chapter_id is None and node.get("number") == n
                        and node.get("sid") == f"{code} {n}", f"{n}장 시작 표식 오류.")
                chapter_id = node.get("sid")
                chapters.append({"verses": [], "paragraphs": []})
            else:
                require(chapter_id and node.get("eid") == chapter_id, "장 종료 표식 오류.")
                chapter_id = None
            continue
        require(node.tag == "para", f"지원하지 않는 루트 요소입니다. {node.tag}")
        stats["para_elements"] += 1
        require(node.get("vid") == verse_id, f"문단 vid가 열린 절과 다릅니다. {verse_id}")
        if verse_id is not None:
            stats["continuation_paragraphs"] += 1
            if not crossed:
                stats["multi_paragraph_verses"] += 1
                crossed = True
            # Keep line breaks inside a verse, but do not treat them as new verses.
            text("\n")
        text(node.text)
        first_start = True
        for child in node:
            if child.tag == "verse":
                require(chapter_id and not len(child), "장 밖의 절이거나 잘못된 표식입니다.")
                current = chapters[-1]
                verses = current["verses"]
                if "sid" in child.attrib:
                    n = len(verses) + 1
                    require(verse_id is None and child.get("number") == str(n)
                            and child.get("sid") == f"{chapter_id}:{n}", f"{chapter_id}:{n} 시작 오류.")
                    verse_id = child.get("sid")
                    if first_start:
                        current["paragraphs"].append(n)
                        first_start = False
                    fragments = []
                    has_note = crossed = False
                else:
                    require(verse_id and child.get("eid") == verse_id, f"{verse_id} 종료 오류.")
                    value = "\n".join(line.strip() for line in "".join(fragments).splitlines()
                                      if line.strip())
                    verses.append(value or None)
                    if has_note and not value:
                        stats["note_only_verses"] += 1
                    verse_id = None
            elif child.tag == "char":
                require(not len(child), "중첩된 char 요소는 지원하지 않습니다.")
                text(child.text)
            elif child.tag == "note":
                stats["notes"] += 1
                has_note = True
            else:
                raise FormatError(f"{code}.usx 지원하지 않는 문단 요소입니다. {child.tag}")
            text(child.tail)
    require(chapter_id is None and verse_id is None, "닫히지 않은 장·절이 있습니다.")
    return chapters, stats
