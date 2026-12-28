"""Optional integration tests over the four supplied archives, never bundled as fixtures."""
import json
import sqlite3
import tempfile
import unittest
import xml.parsers.expat
from contextlib import closing
from pathlib import Path
from zipfile import ZipFile

from rvbible import FormatError, build, from_source, inspect_bytes, inspect_file
from rvbible.model import KRV_CODES, REFERENCE_CODES

ROOT = Path(__file__).resolve().parents[1]
SAMPLES = ROOT / "local" / "samples"
FILES = {
    "KRV": SAMPLES / "KBS_Korean_Revised_Version.rvbible",
    "ASV": SAMPLES / "publicdomain_American_Standard_Version_11.rvbible",
    "BBE": SAMPLES / "bbe-en.rvbible", "CUV": SAMPLES / "PublicDomain_cuvt-zh_V2.rvbible",
}


def xml_verses(data):
    """Independent SAX-style traversal. Ignore spaces only when comparing content."""
    verses = []
    active = None
    ignored = 0

    def start(tag, attrs):
        nonlocal active, ignored
        if tag == "note":
            ignored += 1
        if tag == "verse" and "number" in attrs:
            active = []
            verses.append(active)
        elif tag == "chapter" or (tag == "verse" and "eid" in attrs):
            active = None

    def end(tag):
        nonlocal ignored
        if tag == "note":
            ignored -= 1

    def text(value):
        if active is not None and not ignored:
            active.append(value)

    parser = xml.parsers.expat.ParserCreate()
    parser.StartElementHandler, parser.EndElementHandler = start, end
    parser.CharacterDataHandler = text
    parser.Parse(data, True)
    return ["".join("".join(parts).split()) for parts in verses]


class SourceArchiveTests(unittest.TestCase):
    @unittest.skipUnless(FILES["KRV"].is_file(), "KRV 미제공")
    def test_krv_report_and_known_manifest_anomaly(self):
        actual = inspect_file(FILES["KRV"])
        self.assertEqual(actual.report, json.loads((ROOT / "docs/krv-inspection.json").read_text(encoding="utf8")))
        self.assertEqual(actual.report["totals"], {"books": 66, "chapters": 1189, "verses": 31103,
                                                    "paragraphs": 4950})
        self.assertEqual([b.code for b in actual.edition.books], KRV_CODES)
        self.assertEqual(actual.report["manifest"]["missing"], ["release/metadata.xml"])
        with self.assertRaisesRegex(FormatError, "release/metadata.xml"):
            inspect_file(FILES["KRV"], strict=True)

    @unittest.skipUnless(FILES["ASV"].is_file(), "ASV 미제공")
    def test_asv_separate_titles_and_milestones(self):
        r = inspect_file(FILES["ASV"], strict=True).report
        self.assertEqual(r["books"][0]["short"], "Genesis")
        self.assertEqual(r["books"][0]["abbr"], "Gen.")
        self.assertNotEqual(r["books"][0]["name"], r["books"][0]["short"])
        self.assertEqual((r["vrs_books"], r["vrs_mapping_lines"]), (117, 149))
        with ZipFile(FILES["ASV"]) as archive:
            lines = archive.read("release/versification.vrs").decode("ascii").splitlines()
            declared = {s.split()[0] for s in lines if s.strip() and not s.startswith("#") and "=" not in s}
            self.assertEqual(declared, REFERENCE_CODES)
        self.assertEqual((r["notes"], r["note_only_verses"]), (16, 16))
        self.assertEqual((r["continuation_paragraphs"], r["multi_paragraph_verses"]), (6567, 5142))

    @unittest.skipUnless(FILES["ASV"].is_file() and FILES["KRV"].is_file(), "XML 원본 미제공")
    def test_expat_rechecks_every_source_verse(self):
        for key in ("KRV", "ASV"):
            source = inspect_file(FILES[key]).edition
            with ZipFile(FILES[key]) as archive:
                for book in source.books:
                    expected = xml_verses(archive.read(f"release/USX_1/{book.code}.usx"))
                    actual = ["".join((v or "").split()) for c in book.chapters for v in c.verses]
                    self.assertEqual(len(actual), len(expected))
                    for index, (x, y) in enumerate(zip(actual, expected), 1):
                        self.assertTrue(x == y, f"{key} {book.code} 절 순번 {index}")

    @unittest.skipUnless(FILES["BBE"].is_file() and FILES["CUV"].is_file(), "SQLite 원본 미제공")
    def test_sqlite_independent_join_order_and_contents(self):
        for key, blanks, title in (("BBE", 5, "Genesis"), ("CUV", 2, "創 世 記")):
            source = inspect_file(FILES[key])
            self.assertEqual(source.report["books"][0]["pk"], 38)
            self.assertEqual(source.edition.books[0].name, title)
            self.assertEqual(len(source.report["empty_verses"]), blanks)
            with ZipFile(FILES[key]) as z, tempfile.TemporaryDirectory() as tmp:
                dbfile = Path(tmp) / "edition.db"
                dbfile.write_bytes(z.read(source.report["sqlite"]["member"]))
                with closing(sqlite3.connect(dbfile.as_uri() + "?mode=ro&immutable=1", uri=True)) as db:
                    db.execute("PRAGMA trusted_schema=OFF")
                    rows = db.execute("""
                        SELECT b.ZBOOK_NAME, c.ZCHAPTER_NUMBER, v.ZVERSE_NUMBER, v.ZVERSE_CONTENT
                        FROM ZVERSE v JOIN ZCHAPTER c ON v.ZTOCHAPTER=c.Z_PK
                        JOIN ZBOOK b ON c.ZTOBOOK=b.Z_PK
                        ORDER BY b.ZBOOK_INDEX,c.ZCHAPTER_NUMBER,v.ZVERSE_NUMBER
                    """)
                    for b in source.edition.books:
                        for c, chapter in enumerate(b.chapters, 1):
                            for v, text in enumerate(chapter.verses, 1):
                                name, ch, num, raw = next(rows)
                                self.assertEqual((b.name, c, v), (name, ch, num))
                                self.assertTrue(text == (raw.strip() or None), f"{key} {name} {c}:{v}")
                    self.assertIsNone(next(rows, None))

    @unittest.skipUnless(all(f.is_file() for f in FILES.values()), "네 판본이 모두 필요합니다.")
    def test_four_edition_content_roundtrip_and_all_1189_chapters(self):
        reference = {}
        for key, path in FILES.items():
            result = inspect_file(path)
            restored = from_source(json.loads(json.dumps(result.edition.to_source(), ensure_ascii=False)))
            output = inspect_bytes(build(restored), strict=True)
            self.assertTrue(output.edition == result.edition, key)
            self.assertEqual(output.report["totals"]["books"], 66)
            self.assertEqual(output.report["totals"]["chapters"], 1189)
            self.assertEqual(output.report["totals"]["verses"], 31103 if key == "KRV" else 31102)
            counts = {(b.code, n): len(ch.verses) for b in restored.books
                      for n, ch in enumerate(b.chapters, 1)}
            if key == "KRV":
                reference = counts
            else:
                self.assertEqual(counts.keys(), reference.keys())
                self.assertEqual({ref: (reference[ref], n) for ref, n in counts.items() if n != reference[ref]},
                                 {("SNG", 6): (14, 13), ("2CO", 13): (13, 14), ("3JN", 1): (15, 14)})
