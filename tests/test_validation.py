import hashlib
import io
import subprocess
import sys
import tempfile
import unittest
import warnings
import xml.etree.ElementTree as ET
from pathlib import Path
from zipfile import ZipFile

from rvbible import FormatError, compare, inspect_bytes, inspect_file, load_source
from rvbible.usx3 import read_usx3

ROOT = Path(__file__).resolve().parents[1]
SAMPLE = ROOT / "examples" / "custom-codes.rvbible"
ALP = "release/USX_1/ALP.usx"
VRS = "release/versification.vrs"


def changed(edit, restamp=True, duplicate=None):
    with ZipFile(SAMPLE) as z:
        files = {p: z.read(p) for p in z.namelist() if not p.endswith("/")}
    edit(files)
    if restamp:
        meta = ET.fromstring(files["metadata.xml"])
        for res in meta.find("manifest"):
            path = res.get("uri")
            if path in files:
                res.set("size", str(len(files[path])))
                res.set("checksum", hashlib.md5(files[path]).hexdigest())
        files["metadata.xml"] = ET.tostring(meta, encoding="utf-8")
    stream = io.BytesIO()
    with ZipFile(stream, "w") as z, warnings.catch_warnings():
        warnings.simplefilter("ignore", UserWarning)
        for name, data in files.items():
            z.writestr(name, data)
        if duplicate:
            z.writestr(duplicate, files[duplicate])
    return stream.getvalue()


def replace(path, original, replacement):
    def edit(files):
        assert original in files[path]
        files[path] = files[path].replace(original, replacement, 1)
    return edit


class ValidationTests(unittest.TestCase):
    def test_corruption_detected_after_original_sizes_and_hashes_are_recomputed(self):
        for key, old, new, error in [
            ("metadata.xml", b'role="ALP"', b'role="ZZZ"', "코드 집합"),
            ("metadata.xml", b'name="book-alp"', b'name="book-bet"', "연결"),
            ("metadata.xml", b'src="release/', b'src="../', "연결"),
            ("metadata.xml", b'id="book-alp"', b'id="book-xxx"', "권 ID"),
            ("rvmetadata.xml", b"RVBibleMetdata", b"RVBibleMetadata", "XML"),
            ("license.xml", b'id="', b'id="x', "license ID"),
            (ALP, b'code="ALP"', b'code="BET"', "book"),
            (ALP, b'number="2" style="v"', b'number="3" style="v"', "2절"),
            (ALP, b'style="toc1"', b'style="toc2"', "헤더"),
            (ALP, b"</para>\n  <chapter", b"<note/></para>\n  <chapter", "헤더"),
            (VRS, b"ALP 1:2", b"ALP 1:9", "장·절 수"),
            (VRS, b"GAM 1:1", b"ALP 1:1", "중복"),
        ]:
            with self.subTest(change=(key, old, new)), self.assertRaisesRegex(FormatError, error):
                inspect_bytes(changed(replace(key, old, new)), strict=True)

    def test_zip_inventory_and_file_integrity(self):
        cases = [
            (b"not a zip", "ZIP"),
            (changed(lambda files: files.pop(ALP)), "없는 파일"),
            (changed(lambda files: None, duplicate=ALP), "중복"),
            (changed(lambda files: files.update({"../other.xml": b"??? "})), "경로"),
            (changed(lambda files: files.update({"extra.xml": b"????"})), "누락"),
            (changed(replace(ALP, b"UTF8", b"UTF9"), restamp=False), "MD5"),
            (changed(replace(ALP, b"UTF8", b"UTF-8"), restamp=False), "크기"),
            (changed(replace(ALP, b"<usx ", b"<!DOCTYPE usx><usx ")), "XML 선언"),
        ]
        for data, error in cases:
            with self.subTest(error=error), self.assertRaisesRegex(FormatError, error):
                inspect_bytes(data)

    def test_modified_verse_is_detected_against_source_even_if_package_is_consistent(self):
        data = changed(replace(ALP, "작은".encode(), "커다란".encode()))
        with self.assertRaisesRegex(FormatError, "알파 1장 2절"):
            compare(inspect_file(SAMPLE).edition, inspect_bytes(data, strict=True).edition)

    def test_usx3_spanning_and_notes(self):
        xml = """<usx version="3.0"><book code="ABC" style="id"/>
          <para style="h">S</para><para style="toc1">Long</para>
          <para style="toc2">S</para><para style="toc3">A</para>
          <para style="mt1">UNRELATED HEADING</para><chapter sid="ABC 1" number="1"/>
          <para style="p"><verse sid="ABC 1:1" number="1"/>First <char style="add">word</char>!</para>
          <para style="q1" vid="ABC 1:1">Second<note>skip</note> line.<verse eid="ABC 1:1"/>
          <verse sid="ABC 1:2" number="2"/><note>note only</note><verse eid="ABC 1:2"/></para>
          <chapter eid="ABC 1"/></usx>"""
        labels = {"name": "Long", "short": "S", "abbr": "A"}
        chapters, stats = read_usx3(ET.fromstring(xml), "ABC", labels)
        self.assertEqual(chapters[0]["verses"], ["First word!\nSecond line.", None])
        self.assertEqual(stats["multi_paragraph_verses"], 1)
        self.assertEqual(stats["note_only_verses"], 1)
        for attr in ['eid="ABC 1:1"', 'vid="ABC 1:1"', 'sid="ABC 1:2"', 'eid="ABC 1"']:
            with self.subTest(attr=attr), self.assertRaises(FormatError):
                read_usx3(ET.fromstring(xml.replace(attr, attr.replace("ABC", "XYZ"))), "ABC", labels)

    def test_cli_export_build_verify_and_refuse_overwrite(self):
        def cli(*args):
            return subprocess.run([sys.executable, "-m", "rvbible", *args], cwd=ROOT,
                                  text=True, capture_output=True)

        with tempfile.TemporaryDirectory() as tmp:
            source = Path(tmp) / "시작.json"
            dest = Path(tmp) / "결과" / "검증.rvbible"
            self.assertEqual(cli("export", SAMPLE, "-o", source).returncode, 0)
            self.assertEqual(load_source(source), inspect_file(SAMPLE).edition)
            self.assertEqual(cli("build", source, "-o", dest).returncode, 0)
            self.assertEqual(cli("verify", dest, "--strict", "--source", source).returncode, 0)
            before = dest.read_bytes()
            attempt = cli("build", source, "-o", dest)
            self.assertNotEqual(attempt.returncode, 0)
            self.assertNotIn("Traceback", attempt.stderr)
            self.assertEqual(dest.read_bytes(), before)
            bad = Path(tmp) / "bad.rvbible"
            source.write_text('{"books":[]}', encoding="utf8")
            self.assertNotEqual(cli("build", source, "-o", bad).returncode, 0)
            self.assertFalse(bad.exists())
