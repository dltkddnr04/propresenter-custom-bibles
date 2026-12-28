"""Exercise archive readers in a public checkout without bundling Bible texts."""
import hashlib
import io
import sqlite3
import tempfile
import unittest
import xml.etree.ElementTree as ET
from contextlib import closing
from pathlib import Path
from zipfile import ZipFile

from rvbible import FormatError, build, from_source, inspect_bytes


def archive(files):
    out = io.BytesIO()
    with ZipFile(out, "w") as z:
        for path, data in files.items():
            z.writestr(path, data)
    return out.getvalue()


def sqlite_example(orphan=False):
    # PK order is deliberately different from book, chapter and verse order.
    with tempfile.TemporaryDirectory() as directory:
        path = Path(directory) / "text.sqlite3"
        with closing(sqlite3.connect(path)) as db:
            db.executescript("""
                CREATE TABLE Z_METADATA (Z_VERSION INTEGER);
                CREATE TABLE Z_PRIMARYKEY (Z_NAME TEXT, Z_MAX INTEGER);
                CREATE TABLE ZBIBLE (Z_PK, ZBIBLE_NAME, ZBIBLE_ABBREVIATION,
                                     ZBIBLE_LANGUAGE, ZBIBLE_PUBLISHER);
                CREATE TABLE ZBOOK (Z_PK, ZBOOK_INDEX, ZBOOK_NAME, ZTOBIBLE);
                CREATE TABLE ZCHAPTER (Z_PK, ZCHAPTER_NUMBER, ZTOBOOK);
                CREATE TABLE ZVERSE (ZTOCHAPTER, ZVERSE_NUMBER, ZVERSE_CONTENT);
                INSERT INTO ZBIBLE VALUES (1, 'Garden', 'GRD', 'English', 'Example');
                INSERT INTO ZBOOK VALUES (1, 2, 'Flower', 1), (9, 1, 'Seed', 1);
                INSERT INTO ZCHAPTER VALUES (1, 2, 9), (2, 1, 9), (3, 1, 1);
                INSERT INTO ZVERSE VALUES (2, 2, char(10)), (2, 1, 'Earth'),
                                          (3, 1, 'Petals'), (1, 1, 'Water');
            """)
            if orphan:
                db.execute("UPDATE ZVERSE SET ZTOCHAPTER = 999 WHERE ZTOCHAPTER = 3")
                db.commit()
        data = path.read_bytes()
    return archive({
        "Garden.sqlite3": data,
        "rvmetadata.xml": """<RVBibleMetdata>
            <name>Garden</name><abbreviation>GRD</abbreviation>
            <version>1</version><revision>1</revision><licenseType>0</licenseType><license/>
        </RVBibleMetdata>""",
    })


def usx3_example():
    edition = from_source({
        "name": "Garden", "abbreviation": "GRD",
        "books": [{"name": "Seed", "code": "SED", "chapters": [["Earth", None]]}],
    })
    with ZipFile(io.BytesIO(build(edition))) as z:
        rv = ET.fromstring(z.read("rvmetadata.xml"))
        metadata = ET.fromstring(z.read("metadata.xml"))
    rv.find("version").text = "2.2.1"
    metadata.set("version", "2.2.1")
    metadata.find("identification/abbreviation").text = "engGRD"
    resources = {
        "release/USX_1/SED.usx": b"""<usx version="3.0"><book code="SED" style="id"/>
            <para style="h">Seed</para><para style="toc1">Seed</para>
            <para style="toc2">Seed</para><para style="toc3">Seed</para>
            <chapter sid="SED 1" number="1" style="c"/>
            <para style="p"><verse number="1" sid="SED 1:1"/>Earth<verse eid="SED 1:1"/>
            <verse number="2" sid="SED 1:2"/><note>Aside</note><verse eid="SED 1:2"/></para>
            <chapter eid="SED 1"/></usx>""",
        "release/versification.vrs": b"# Chapter limits\r\nSED 1:2\r\nOTH 1:3\r\nSED 1:2 = OTH 1:3\r\n",
        "release/styles.xml": b"<styles/>",
    }
    manifest = metadata.find("manifest")
    manifest.clear()
    for path, raw in resources.items():
        ET.SubElement(manifest, "resource", uri=path, size=str(len(raw)),
                      mimeType="text/plain" if path.endswith(".vrs") else "application/xml",
                      checksum=hashlib.md5(raw, usedforsecurity=False).hexdigest())
    return archive({**resources, "rvmetadata.xml": ET.tostring(rv), "metadata.xml": ET.tostring(metadata)})


class ReaderTests(unittest.TestCase):
    def test_sqlite_indices_and_blank_verse(self):
        result = inspect_bytes(sqlite_example(), strict=True)
        self.assertEqual(result.edition.display_abbreviation, "GRD")
        self.assertEqual([b.name for b in result.edition.books], ["Seed", "Flower"])
        self.assertEqual(result.edition.books[0].chapters[0].verses, ("Earth", None))
        self.assertEqual(result.edition.books[0].chapters[1].verses, ("Water",))
        self.assertEqual(result.edition.books[1].chapters[0].verses, ("Petals",))
        self.assertEqual(inspect_bytes(build(result.edition)).edition, result.edition)

    def test_sqlite_refuses_orphan_verse(self):
        with self.assertRaisesRegex(FormatError, "ZVERSE"):
            inspect_bytes(sqlite_example(orphan=True))

    def test_usx3_distinct_abbreviations_extra_definitions_and_note_only_verse(self):
        result = inspect_bytes(usx3_example(), strict=True)
        self.assertEqual(result.edition.abbreviation, "GRD")
        self.assertEqual(result.report["dbl_abbreviation"], "engGRD")
        self.assertEqual(result.report["vrs_books"], 2)
        self.assertEqual(result.report["vrs_mapping_lines"], 1)
        self.assertEqual(result.report["note_only_verses"], 1)
        self.assertEqual(result.edition.books[0].chapters[0].verses, ("Earth", None))
        self.assertEqual(inspect_bytes(build(result.edition)).edition, result.edition)
