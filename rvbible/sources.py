"""Local source adapters. No network, original archive or app installation needed."""
from __future__ import annotations

import csv
import json
import re
from pathlib import Path

from .model import Edition, FormatError, from_source


def _unique_fields(pairs):
    result = {}
    for key, value in pairs:
        if key in result:
            raise FormatError(f"중복된 JSON 필드입니다. {key}")
        result[key] = value
    return result


def _number(value, line, field):
    if not re.fullmatch(r"[1-9][0-9]*", value.strip()):
        raise FormatError(f"{line}행 {field}에 양의 정수가 필요합니다.")
    return int(value)


def _table(stream, delimiter):
    rows = csv.reader(stream, delimiter=delimiter, strict=True)
    header = [s.strip() for s in next(rows, [])]
    required = {"book", "chapter", "verse", "text"}
    if len(set(header)) != len(header) or set(header) not in (required, required | {"code"}):
        raise FormatError("열 이름은 book,chapter,verse,text이며 code 열을 추가할 수 있습니다.")
    books = []
    for fields in rows:
        if not fields:
            continue
        line = rows.line_num
        if len(fields) != len(header):
            raise FormatError(f"{line}행의 열 개수가 머리글과 다릅니다.")
        row = dict(zip(header, fields))
        name = row["book"].strip()
        code = row.get("code", "").strip()
        ch = _number(row["chapter"], line, "chapter")
        verse = _number(row["verse"], line, "verse")
        if not books or books[-1]["name"] != name:
            books.append({"name": name, "chapters": []})
            if code:
                books[-1]["code"] = code
        book = books[-1]
        if book.get("code", "") != code:
            raise FormatError(f"{line}행 {name}의 권 코드가 앞 행과 다릅니다.")
        chapters = book["chapters"]
        if ch == len(chapters) + 1:
            chapters.append([])
        if ch != len(chapters) or verse != len(chapters[-1]) + 1:
            raise FormatError(f"{line}행 {name} {ch}:{verse} 장·절 번호가 1부터 연속되지 않습니다.")
        chapters[-1].append(row["text"])
    return books


def load_source(path: Path, *, name=None, abbreviation=None) -> Edition:
    ext = path.suffix.lower()
    with path.open(encoding="utf-8-sig", newline="") as stream:
        if ext == ".json":
            if name is not None or abbreviation is not None:
                raise FormatError("JSON 판본명과 약어는 파일 안에 지정하세요.")
            return from_source(json.load(stream, object_pairs_hook=_unique_fields))
        if ext not in (".csv", ".tsv"):
            raise FormatError("지원하는 입력 확장자는 .json, .csv, .tsv 입니다.")
        if not name or not abbreviation:
            raise FormatError("표 입력에는 --name과 --abbreviation이 필요합니다.")
        return from_source({
            "name": name, "abbreviation": abbreviation,
            "books": _table(stream, "," if ext == ".csv" else "\t"),
        })
