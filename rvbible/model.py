"""A plain-text edition. Book identifiers never determine its display names."""
from __future__ import annotations

import itertools
import re
import unicodedata
from dataclasses import asdict, dataclass
from string import ascii_uppercase, digits
from typing import Optional


class FormatError(ValueError):
    """The input is outside the supported KRV-shaped file profile."""


# metadata.xml → publications/publication/structure/content@role, in order.
KRV_CODES = """
GEN EXO LEV NUM DEU JOS JDG RUT 1SA 2SA 1KI 2KI 1CH 2CH EZR NEH EST JOB PSA PRO
ECC SNG ISA JER LAM EZK DAN HOS JOL AMO OBA JON MIC NAM HAB ZEP HAG ZEC MAL
MAT MRK LUK JHN ACT ROM 1CO 2CO GAL EPH PHP COL 1TH 2TH 1TI 2TI TIT PHM HEB
JAS 1PE 2PE 1JN 2JN 3JN JUD REV
""".split()

# Reserve the additional codes defined in the supplied ASV versification file.
# These are valid explicit identifiers, but not good defaults for unrelated books.
REFERENCE_CODES = frozenset(KRV_CODES + """
TOB JDT ESG WIS SIR BAR LJE S3Y SUS BEL 1MA 2MA 3MA 4MA 1ES 2ES MAN PS2 ODA PSS
JSA JDB TBS SST DNT BLT XXA XXB XXC XXD XXE XXF XXG FRT BAK OTH 3ES EZA 5EZ
6EZ INT CNC GLO TDX NDX DAG PS3 2BA LBA JUB ENO
""".split())


@dataclass(frozen=True)
class Language:
    name: str = "한국어"
    iso: str = "kor"
    script: str = "Hangul"
    script_code: str = "Hang"
    direction: str = "LTR"


@dataclass(frozen=True)
class PublicationRights:
    allowOffline: bool = True
    allowAudio: bool = False
    allowFootnotes: bool = False
    allowCrossReferences: bool = False
    allowNewPublishers: bool = False


@dataclass(frozen=True)
class Chapter:
    # Explicit null preserves the number of an empty slot in the supplied v1/USX 3 files.
    verses: tuple[Optional[str], ...]
    # One-based numbers of the first verse in each paragraph.
    paragraphs: tuple[int, ...] = (1,)


@dataclass(frozen=True)
class Book:
    code: str
    name: str
    short: str
    abbr: str
    chapters: tuple[Chapter, ...]


@dataclass(frozen=True)
class Edition:
    name: str
    abbreviation: str
    books: tuple[Book, ...]
    name_local: str
    display_abbreviation: str
    language: Language
    revision: int
    license: str
    rights_holder: str
    license_type: int
    publication_rights: PublicationRights

    def to_source(self) -> dict:
        """Editable content and rights metadata, without packaging IDs or hashes."""
        data = asdict(self)
        data["books"] = list(data["books"])
        for book in data["books"]:
            book["chapters"] = [
                list(c["verses"]) if c["paragraphs"] == (1,) else
                {"verses": list(c["verses"]), "paragraphs": list(c["paragraphs"])}
                for c in book["chapters"]
            ]
        return data


def _text(value, path, *, multiline=False, optional=False):
    if not isinstance(value, str):
        raise FormatError(f"{path}에 문자열이 필요합니다.")
    if re.search(r"[\x00-\x08\x0b\x0c\x0e-\x1f\ud800-\udfff\ufffe\uffff]", value):
        raise FormatError(f"{path}에 XML에 쓸 수 없는 문자가 있습니다.")
    value = value.replace("\r\n", "\n").replace("\r", "\n").strip()
    if not value and not optional:
        raise FormatError(f"{path}이(가) 비어 있습니다.")
    if not multiline and any(c in value for c in "\t\n"):
        raise FormatError(f"{path}에 탭이나 줄바꿈을 쓸 수 없습니다.")
    return value


def _object(value, path, keys):
    if not isinstance(value, dict):
        raise FormatError(f"{path}에 객체가 필요합니다.")
    extra = value.keys() - set(keys.split())
    if extra:
        raise FormatError(f"{path}에 지원하지 않는 필드가 있습니다. {sorted(extra)}")
    return value


def _array(value, path):
    if not isinstance(value, (list, tuple)) or not value:
        raise FormatError(f"{path}에 비어 있지 않은 배열이 필요합니다.")
    return value


def _chapter(data, path):
    starts = [1]
    if isinstance(data, dict):
        _object(data, path, "verses paragraphs")
        starts = _array(data.get("paragraphs", starts), f"{path}.paragraphs")
        data = data.get("verses")
    verses = tuple(
        None if v is None else _text(v, f"{path} {i}절", multiline=True)
        for i, v in enumerate(_array(data, path), 1)
    )
    if (any(type(i) is not int for i in starts) or starts[0] != 1
            or sorted(set(starts)) != list(starts) or starts[-1] > len(verses)):
        raise FormatError(f"{path}.paragraphs는 1부터 시작하는 오름차순 문단 첫 절 번호여야 합니다.")
    return Chapter(verses, tuple(starts))


def _available_codes(reserved):
    used = REFERENCE_CODES.union(reserved)
    # Prefer three letters (XAA, XAB, ...) and exhaust them before using digits.
    prefixes = "XYZ" + ascii_uppercase[:-3]
    for suffix in ("", digits):
        chars = ascii_uppercase + suffix
        for parts in itertools.product(prefixes + suffix, chars, chars):
            code = "".join(parts)
            if code not in used and (not suffix or not code.isalpha()):
                yield code


def _books(rows):
    rows = _array(rows, "books")
    reserved = set()
    for i, row in enumerate(rows, 1):
        _object(row, f"{i}권", "code name short abbr chapters")
        if "code" in row:
            code = row["code"]
            if not isinstance(code, str) or not re.fullmatch("[A-Z0-9]{3}", code):
                raise FormatError(f"{i}권 code는 대문자 A-Z 및 숫자 세 자리여야 합니다.")
            if code in reserved:
                raise FormatError(f"중복된 권 코드입니다. {code}")
            reserved.add(code)

    available = _available_codes(reserved)
    aliases = {}
    for i, row in enumerate(rows, 1):
        code = row.get("code") or next(available, None)
        if code is None:
            raise FormatError("사용 가능한 세 자리 권 코드가 부족합니다.")
        name = _text(row.get("name"), f"{i}권 name")
        short = _text(row.get("short", name), f"{name} short")
        abbr = _text(row.get("abbr", name), f"{name} abbr")
        for alias in (name, short, abbr):
            key = unicodedata.normalize("NFC", alias).casefold()
            if aliases.setdefault(key, code) != code:
                raise FormatError(f"권 이름이나 약칭이 다른 권과 겹칩니다. {alias}")
        chapters = _array(row.get("chapters"), f"{name} chapters")
        yield Book(code, name, short, abbr, tuple(
            _chapter(ch, f"{name} {n}장") for n, ch in enumerate(chapters, 1)
        ))


def from_source(data: dict) -> Edition:
    """Normalize JSON-shaped dictionaries from files or a custom adapter."""
    _object(data, "판본", "name abbreviation name_local display_abbreviation books "
            "language revision license rights_holder license_type publication_rights")
    name = _text(data.get("name"), "name")
    abbreviation = _text(data.get("abbreviation"), "abbreviation")
    revision = data.get("revision", 1)
    if type(revision) is not int or revision < 1:
        raise FormatError("revision은 1 이상의 정수여야 합니다.")
    license_type = data.get("license_type", 0)
    if type(license_type) is not int or license_type not in (0, 1):
        raise FormatError("license_type은 표본에서 확인한 정수 0 또는 1이어야 합니다.")
    rights = _object(data.get("publication_rights", {}), "publication_rights",
                     " ".join(vars(PublicationRights())))
    if any(type(value) is not bool for value in rights.values()):
        raise FormatError("publication_rights에는 true 또는 false가 필요합니다.")
    lang = _object(data.get("language", {}), "language", "name iso script script_code direction")
    language = Language(**{k: _text(v, f"language.{k}") for k, v in lang.items()})
    if not re.fullmatch("[a-z]{3}", language.iso) or language.direction not in ("LTR", "RTL"):
        raise FormatError("language.iso는 소문자 세 자리, direction은 LTR 또는 RTL이어야 합니다.")
    return Edition(
        name, abbreviation, tuple(_books(data.get("books"))),
        _text(data.get("name_local", name), "name_local"),
        _text(data.get("display_abbreviation", abbreviation), "display_abbreviation"),
        language, revision,
        _text(data.get("license", ""), "license", multiline=True, optional=True),
        _text(data.get("rights_holder", ""), "rights_holder", optional=True),
        license_type, PublicationRights(**rights),
    )
