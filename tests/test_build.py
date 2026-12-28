import hashlib
import io
import json
import tempfile
import unittest
import xml.etree.ElementTree as ET
from pathlib import Path
from zipfile import ZipFile

from rvbible import FormatError, build, compare, from_source, inspect_bytes, inspect_file, load_source
from rvbible.model import REFERENCE_CODES

EXAMPLES = Path(__file__).resolve().parents[1] / "examples"
EXAMPLE = EXAMPLES / "custom-codes.rvbible"


def edition(*books):
    return from_source({"name": "별자리", "abbreviation": "STAR", "books": list(books)})


def book(name, **kwargs):
    return {"name": name, "chapters": [["하나", "둘"]], **kwargs}


class BuildTests(unittest.TestCase):
    def test_example_uses_only_input_names_in_all_eight_positions(self):
        # Inspect raw ZIP/XML independently of the production reader.
        codes = ["ALP", "BET", "GAM"]
        with ZipFile(EXAMPLE) as archive:
            self.assertIsNone(archive.testzip())
            files = {i.filename: archive.read(i) for i in archive.infolist() if not i.is_dir()}
            self.assertEqual(len(files), 7)
            for old in ["창세기", "출애굽기", "레위기", "개역한글", "Korean Bible Society", "3c382afbf70a4326"]:
                self.assertNotIn(old.encode(), b"".join(files.values()))
            metadata = ET.fromstring(files["metadata.xml"])
            rv = ET.fromstring(files["rvmetadata.xml"])
            self.assertEqual(rv.tag, "RVBibleMetdata")
            self.assertEqual(metadata.get("id"), ET.fromstring(files["license.xml"]).get("id"))
            content = metadata.findall("./publications/publication/structure/content")
            self.assertEqual([e.get("role") for e in content], codes)
            self.assertEqual([e.get("code") for e in metadata.findall(".//canonicalContent/book")], codes)
            manifest = {e.get("uri"): e for e in metadata.findall("./manifest/resource")}
            self.assertEqual(set(manifest), set(files) - {"metadata.xml", "rvmetadata.xml"})
            for path, item in manifest.items():
                self.assertEqual(item.get("size"), str(len(files[path])))
                self.assertEqual(item.get("checksum"), hashlib.md5(files[path]).hexdigest())
            for entry, code, label in zip(content, codes, ["알파", "베타", "감마"]):
                self.assertEqual(entry.get("name"), "book-" + code.lower())
                self.assertEqual(entry.get("src"), f"release/USX_1/{code}.usx")
                group = metadata.find("./names/name[@id='%s']" % entry.get("name"))
                self.assertEqual([group.findtext(k) for k in ("long", "short", "abbr")], [label] * 3)
                usx = ET.fromstring(files[entry.get("src")])
                self.assertEqual(usx.find("book").get("code"), code)
                self.assertEqual(usx.findtext("book"), metadata.findtext("identification/nameLocal"))
                for style in ("h", "toc1", "toc2", "toc3", "mt1"):
                    self.assertEqual(usx.findtext(f"./para[@style='{style}']"), label)
                v = usx.find("para/verse")
                self.assertIsNone(v.text)
                self.assertEqual(v.tail.strip(), f"{label}의 첫 문장입니다.")
            self.assertEqual(files["release/versification.vrs"],
                             f"{codes[0]} 1:2 2:1 \r\n{codes[1]} 1:3 \r\n{codes[2]} 1:1 2:2 \r\n".encode())

    def test_json_and_csv_reproduce_the_verified_package(self):
        source = load_source(EXAMPLES / "custom-codes.json")
        table = load_source(EXAMPLES / "custom-codes.csv", name="세 권 예제 (새 코드)", abbreviation="ABGX")
        self.assertEqual(source, table)
        saved = inspect_file(EXAMPLE, strict=True)
        compare(source, saved.edition)
        data = build(source)
        self.assertEqual(data, build(table))
        compare(saved.edition, inspect_bytes(data, strict=True).edition)
        # Deflate bytes may differ between platforms. Compare all uncompressed members.
        with ZipFile(EXAMPLE) as reference, ZipFile(io.BytesIO(data)) as rebuilt:
            self.assertEqual(reference.namelist(), rebuilt.namelist())
            for member in reference.namelist():
                self.assertEqual(reference.read(member), rebuilt.read(member), member)

    def test_aliases_languages_paragraphs_and_empty_slot(self):
        data = {
            "name": "Poetry <A&B>", "name_local": "노래 📖", "abbreviation": "POEM",
            "display_abbreviation": "시집", "license": "고지\n<A & B>", "rights_holder": "모임",
            "revision": 8, "language": {"name": "English", "iso": "eng", "script": "Latin",
                                        "script_code": "Latn", "direction": "LTR"},
            "books": [book("The longest title", short="A & B", abbr="A.", code="ZZ9",
                           chapters=[{"verses": ["기호 <&> \"문장\"\n줄", None, "끝."],
                                      "paragraphs": [1, 3]}])],
        }
        expected = from_source(data)
        blob = build(expected)
        self.assertEqual(inspect_bytes(blob).edition, expected)
        self.assertEqual(inspect_bytes(blob).report["empty_verses"], ["ZZ9 1:2"])
        self.assertEqual(from_source(json.loads(json.dumps(expected.to_source()))), expected)
        with ZipFile(io.BytesIO(blob)) as z:
            root = ET.fromstring(z.read("release/USX_1/ZZ9.usx"))
            self.assertEqual(root.findtext("book"), "노래 📖")
            self.assertEqual([root.findtext(f"para[@style='{x}']") for x in ("h", "toc1", "toc2", "toc3")],
                             ["A & B", "The longest title", "A & B", "A."])
            self.assertEqual([len(e) for e in root.findall("para[@style='p']")], [2, 1])

    def test_changing_book_codes_keeps_the_edition_and_verse_text(self):
        source = load_source(EXAMPLES / "custom-codes.json").to_source()
        source.update(name="세 권 예제", name_local="세 권 예제", abbreviation="ABG",
                      display_abbreviation="ABG", license="알파·베타·감마 예제용 창작 문장입니다.")
        custom = build(from_source(source))
        for row, code in zip(source["books"], ("GEN", "EXO", "LEV")):
            row["code"] = code
        canonical = build(from_source(source))
        with ZipFile(io.BytesIO(canonical)) as old, ZipFile(io.BytesIO(custom)) as new:
            for path in ("rvmetadata.xml", "license.xml"):
                self.assertEqual(old.read(path), new.read(path))
            for before, after in (("GEN", "ALP"), ("EXO", "BET"), ("LEV", "GAM")):
                usx = old.read(f"release/USX_1/{before}.usx")
                self.assertEqual(usx.replace(before.encode(), after.encode()),
                                 new.read(f"release/USX_1/{after}.usx"))

    def test_input_order_does_not_depend_on_code_or_canonical_counts(self):
        many = [book(f"권 {i}") for i in range(70)]
        many[2]["code"] = "GEN"
        many[0]["chapters"] = [["절"] * 200] + [["장"]] * 175
        value = inspect_bytes(build(edition(*many)))
        self.assertEqual([x.name for x in value.edition.books], [x["name"] for x in many])
        self.assertEqual([x.code for x in value.edition.books[:3]], ["XAA", "XAB", "GEN"])
        self.assertEqual({b.code for b in value.edition.books} & REFERENCE_CODES, {"GEN"})
        self.assertEqual(value.report["totals"]["chapters"], 245)
        self.assertEqual(value.report["books"][0]["verses_per_chapter"][0], 200)

    def test_default_codes_are_independent_from_scripture_and_explicit_codes(self):
        data = edition(book("알파"), book("베타"), book("감마"))
        self.assertEqual([b.code for b in data.books], ["XAA", "XAB", "XAC"])
        many = [book(str(i)) for i in range(700)]
        many[-1]["code"] = "XAA"
        codes = [b.code for b in edition(*many).books]
        self.assertEqual(codes[0], "XAB")
        self.assertEqual(codes[-1], "XAA")
        self.assertEqual(len(codes), len(set(codes)))
        self.assertTrue(set(codes).isdisjoint(REFERENCE_CODES))
        self.assertEqual(len(REFERENCE_CODES), 117)

    def test_invalid_names_numbers_verses_and_codes(self):
        cases = [
            [], [book(" ")], [book("알파"), book("알파")], [book("A"), book("b", short="a")],
            [book("A", code="GEN"), book("B", code="GEN")], [book("A", code="../")],
            [book("A", code="abc")], [book("A", code=123)], [book("A", chapters=[])],
            [book("A", chapters=[[]])], [book("A", chapters=[["   "]])],
            [book("A", chapters=[["\0"]])], [book("A", chapters=[[42]])],
            [book("A", chapters=[{"verses": ["a"], "paragraphs": [1, 2]}])],
            [book("A", chapters=[{"verses": ["a", "b"], "paragraphs": [1, 1]}])],
            [book("A", typo="X")], [book("A", chapters=[{"verses": ["a"], "paragraphs": [True]}])],
        ]
        for books in cases:
            with self.subTest(books=books), self.assertRaises(FormatError):
                edition(*books)

    def test_table_bom_multiline_and_error_locations(self):
        with tempfile.TemporaryDirectory() as directory:
            p = Path(directory) / "input.tsv"
            p.write_text('\ufeffbook\tchapter\tverse\ttext\n별\t1\t1\t"한 줄\n두 줄"\n', encoding="utf8")
            source = load_source(p, name="책", abbreviation="NEW")
            self.assertEqual(source.books[0].chapters[0].verses[0], "한 줄\n두 줄")
            self.assertEqual(source.books[0].code, "XAA")
            for row in ["별\t1\t3\t틀림", "별\t2\t1\t틀림", "별\t0\t1\t틀림", "별\t1\t1"]:
                p.write_text("book\tchapter\tverse\ttext\n" + row, encoding="utf8")
                with self.assertRaisesRegex(FormatError, "2행"):
                    load_source(p, name="판본", abbreviation="XX")
            p = Path(directory) / "input.json"
            p.write_text('{"name":"A","name":"B"}', encoding="utf-8")
            with self.assertRaisesRegex(FormatError, "중복"):
                load_source(p)
