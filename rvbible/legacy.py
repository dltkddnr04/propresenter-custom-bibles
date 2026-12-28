"""Read the SQLite v1 archives supplied as BBE and CUV, without installing them."""
from __future__ import annotations

import hashlib
import sqlite3
import tempfile
from contextlib import closing, contextmanager
from pathlib import Path

from .model import FormatError, KRV_CODES


@contextmanager
def _database(data):
    if not data.startswith(b"SQLite format 3\0"):
        raise FormatError("SQLite 파일 머리글이 없습니다.")
    with tempfile.TemporaryDirectory() as tmp:
        if hasattr(sqlite3.Connection, "deserialize"):
            db = sqlite3.connect(":memory:")
        else:  # Python 3.9 and 3.10 do not expose deserialize().
            path = Path(tmp) / "sample.db"
            path.write_bytes(data)
            db = sqlite3.connect(path.as_uri() + "?mode=ro&immutable=1", uri=True)
        with closing(db):
            try:
                if hasattr(db, "deserialize"):
                    db.deserialize(data)
                db.execute("PRAGMA trusted_schema=OFF")
                db.execute("PRAGMA query_only=ON")
                expected = {"ZBIBLE", "ZBOOK", "ZCHAPTER", "ZVERSE", "Z_METADATA", "Z_PRIMARYKEY"}
                tables = set()
                for kind, name, sql in db.execute("SELECT type, name, sql FROM sqlite_master"):
                    if kind == "index":
                        continue
                    if kind != "table" or not sql or not sql.startswith("CREATE TABLE "):
                        raise FormatError(f"지원하지 않는 SQLite 객체입니다. {name}")
                    tables.add(name)
                if tables != expected:
                    raise FormatError("SQLite의 여섯 테이블이 BBE/CUV 구조와 다릅니다.")
                if db.execute("PRAGMA quick_check").fetchone() != ("ok",):
                    raise FormatError("SQLite quick_check에 실패했습니다.")
                yield db
            except sqlite3.Error as exc:
                raise FormatError(f"SQLite 읽기 오류. {exc}") from exc


def _language(name):
    if name == "English":
        return dict(name=name, iso="eng", script="Latin", script_code="Latn")
    if name == "Chinese":
        return dict(name=name, iso="zho", script="Han", script_code="Hant")
    return dict(name=name or "Unknown", iso="und", script="Unknown", script_code="Zzzz")


def read_sqlite(files, info):
    members = [path for path in files if path.endswith(".sqlite3")]
    if len(members) != 1 or len(files) != 2 or "/" in members[0] or "\\" in members[0]:
        raise FormatError("v1에는 루트의 .sqlite3 한 개와 rvmetadata.xml이 필요합니다.")
    member = members[0]
    data = files[member]
    with _database(data) as db:
        # Only query the bibliographic columns. No registration data is used.
        bibles = db.execute("SELECT Z_PK, ZBIBLE_NAME, ZBIBLE_ABBREVIATION, ZBIBLE_LANGUAGE, "
                            "ZBIBLE_PUBLISHER FROM ZBIBLE").fetchall()
        if len(bibles) != 1 or bibles[0][1:3] != (info["name"], info["abbreviation"]):
            raise FormatError("ZBIBLE과 rvmetadata.xml의 판본 정보가 다릅니다.")
        bible_id, _, _, language, publisher = bibles[0]
        books, chapters, details = {}, {}, []
        sql = ("SELECT Z_PK, ZBOOK_INDEX, ZBOOK_NAME, ZTOBIBLE "
               "FROM ZBOOK ORDER BY ZBOOK_INDEX")
        for pk, index, name, parent in db.execute(sql):
            if parent != bible_id or index != len(books) + 1:
                raise FormatError(f"ZBOOK의 판본 연결 또는 순번 오류. Z_PK={pk}")
            books[pk] = {"name": name, "chapters": []}
            details.append({"index": index, "pk": pk, "name": name})
        sql = ("SELECT Z_PK, ZCHAPTER_NUMBER, ZTOBOOK FROM ZCHAPTER "
               "ORDER BY ZTOBOOK, ZCHAPTER_NUMBER")
        for pk, number, parent in db.execute(sql):
            if parent not in books or number != len(books[parent]["chapters"]) + 1:
                raise FormatError(f"ZCHAPTER의 권 연결 또는 번호 오류. Z_PK={pk}")
            chapters[pk] = []
            books[parent]["chapters"].append(chapters[pk])
        sql = ("SELECT ZTOCHAPTER, ZVERSE_NUMBER, ZVERSE_CONTENT FROM ZVERSE "
               "ORDER BY ZTOCHAPTER, ZVERSE_NUMBER")
        for parent, number, text in db.execute(sql):
            if parent not in chapters or number != len(chapters[parent]) + 1:
                raise FormatError(f"ZVERSE의 장 연결 또는 번호 오류. ZTOCHAPTER={parent}")
            if text is not None and not isinstance(text, str):
                raise FormatError(f"ZVERSE 본문 형식 오류. ZTOCHAPTER={parent}")
            chapters[parent].append((text or "").strip() or None)
        for detail, book in zip(details, books.values()):
            counts = [len(c) for c in book["chapters"]]
            detail.update(chapters=len(counts), verses=sum(counts), verses_per_chapter=counts)
        maxima = dict(db.execute("SELECT Z_NAME, Z_MAX FROM Z_PRIMARYKEY"))
        report = {
            "member": member, "bytes": len(data), "sha256": hashlib.sha256(data).hexdigest(),
            "language": language, "publisher": publisher, "primary_key_max": maxima,
        }
    # The supplied SQLite editions have no USX code column. Their 66 indices
    # were checked against both DBL editions, independent of custom input defaults.
    if info["abbreviation"] in {"BBE", "CUV"} and len(books) == len(KRV_CODES):
        for book, code in zip(books.values(), KRV_CODES):
            book["code"] = code
    source = {"books": list(books.values()), "language": _language(language)}
    return source, details, report
