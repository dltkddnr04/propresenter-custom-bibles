"""Inspect the KRV and ASV DBL packages and BBE/CUV SQLite packages."""
from __future__ import annotations

import hashlib
import io
import re
import xml.etree.ElementTree as ET
import zlib
from collections import Counter
from dataclasses import dataclass
from pathlib import Path
from zipfile import BadZipFile, ZipFile

from .legacy import read_sqlite
from .model import Edition, FormatError, PublicationRights, from_source
from .usx3 import read_usx3

MAX_BYTES = 128 * 1024 * 1024
VRS = "release/versification.vrs"


@dataclass(frozen=True)
class Inspection:
    edition: Edition
    report: dict


def _check(condition, message):
    if not condition:
        raise FormatError(message)


def _unzip(data):
    _check(len(data) <= MAX_BYTES, "ZIP 파일이 128 MiB를 초과합니다.")
    with ZipFile(io.BytesIO(data)) as archive:
        entries = archive.infolist()
        _check(len({i.filename for i in entries}) == len(entries), "ZIP 경로가 중복됩니다.")
        total = sum(i.file_size for i in entries)
        _check(total <= MAX_BYTES, "ZIP 압축 해제 크기가 128 MiB를 초과합니다.")
        files = {}
        for info in entries:
            path = info.filename
            _check("\\" not in path and not {"", ".", ".."}.intersection(path.rstrip("/").split("/")),
                   f"ZIP 경로가 올바르지 않습니다. {path}")
            if info.is_dir():
                _check(path in ("release/", "release/USX_1/") and info.file_size == 0,
                       f"지원하지 않는 ZIP 폴더입니다. {path}")
            else:
                _check(not info.flag_bits & 1, f"암호화된 항목입니다. {path}")
                files[path] = archive.read(info)  # CRC, no extraction to disk
    return files, {"entries": len(entries), "files": len(files), "uncompressed_bytes": total}


def _xml(files, path, tag):
    _check(path in files, f"파일이 없습니다. {path}")
    raw = files[path].decode("utf-8-sig")
    _check("<!DOCTYPE" not in raw and "<!ENTITY" not in raw and "\0" not in raw,
           f"{path}에 지원하지 않는 XML 선언이나 문자가 있습니다.")
    try:
        root = ET.fromstring(raw)
    except ET.ParseError as exc:
        raise FormatError(f"{path} XML 오류. {exc}") from exc
    _check(root.tag == tag, f"{path} 루트는 <{tag}>여야 합니다.")
    return root


def _one(parent, path):
    nodes = parent.findall(path)
    _check(len(nodes) == 1, f"<{parent.tag}> 아래 {path} 요소가 정확히 하나여야 합니다.")
    return nodes[0]


def _field(parent, path, *, empty=False):
    node = _one(parent, path)
    text = (node.text or "").strip()
    _check(not len(node) and (empty or text), f"잘못된 텍스트 필드입니다. {parent.tag}/{path}")
    return text


def _index(parent, tag, key):
    result = {}
    for node in parent:
        value = node.get(key)
        _check(node.tag == tag and value and value not in result,
               f"{parent.tag}/{tag}@{key} 누락 또는 중복입니다. {value}")
        result[value] = node
    return result


def _manifest(metadata, files, strict, modern):
    entries = _index(_one(metadata, "manifest"), "resource", "uri")
    missing = []
    for path, resource in entries.items():
        if not modern and path == "release/metadata.xml" and path not in files and not strict:
            missing.append(path)
            continue
        _check(path in files, f"명세에만 있고 ZIP에 없는 파일입니다. {path}")
        data = files[path]
        _check(resource.get("size") == str(len(data)), f"명세 크기가 다릅니다. {path}")
        _check(resource.get("checksum") == hashlib.md5(data, usedforsecurity=False).hexdigest(),
               f"명세 MD5가 다릅니다. {path}")
        mime = "application/octet-stream"
        if modern:
            mime = "text/plain" if path == VRS else "application/xml"
        _check(resource.get("mimeType") == mime, f"mimeType 오류. {path}")
    unlisted = files.keys() - entries.keys() - {"metadata.xml", "rvmetadata.xml"}
    _check(not unlisted, f"명세에서 누락된 파일입니다. {sorted(unlisted)}")
    return {"entries": len(entries), "verified": len(entries) - len(missing), "missing": missing}


def _versification(files, modern):
    _check(VRS in files, f"파일이 없습니다. {VRS}")
    result = {}
    mappings = 0
    for n, line in enumerate(files[VRS].decode("ascii").splitlines(), 1):
        if modern and (not line.strip() or line.lstrip().startswith("#")):
            continue
        if modern and "=" in line:
            # ASV also describes how reference numbers map to other editions.
            # These do not define the local table of contents or verse counts.
            mappings += 1
            continue
        parts = line.split()
        _check(len(parts) >= 2 and parts[0] not in result, f"{VRS} {n}행 누락 또는 중복입니다.")
        counts = []
        for chapter, field in enumerate(parts[1:], 1):
            _check(re.fullmatch(f"{chapter}:[1-9][0-9]*", field), f"{VRS} {n}행 오류. {field}")
            counts.append(int(field.split(":")[1]))
        result[parts[0]] = counts
    return result, mappings


def _read_usx(files, path, code, names, local_name):
    root = _xml(files, path, "usx")
    _check(root.get("version") == "2.0", f"{path} USX 2.0만 지원합니다.")
    _check(len(root) >= 9 and not (root.text or "").strip(), f"{path} USX 구조 오류.")
    header = root[0]
    _check(header.tag == "book" and header.get("style") == "id" and header.get("code") == code
           and _field(root, "book") == local_name, f"{path} book 코드 또는 판본명이 다릅니다.")
    headers = {"ide": "Unicode (UTF8)", "h": names["short"], "toc1": names["name"],
               "toc2": names["short"], "toc3": names["abbr"], "mt1": names["name"]}
    for node in root[1:7]:
        style = node.get("style")
        _check(node.tag == "para" and not len(node) and style in headers
               and (node.text or "").strip() == headers.pop(style), f"{path} 헤더 불일치. {style}")
    _check(all(not (e.tail or "").strip() for e in root), f"{path} 문단 밖 본문이 있습니다.")
    chapters = []
    for node in root[7:]:
        if node.tag == "chapter":
            number = len(chapters) + 1
            _check(node.attrib == {"number": str(number), "style": "c"}
                   and not len(node) and not (node.text or "").strip(),
                   f"{path} {number}장 표식 오류.")
            chapters.append({"verses": [], "paragraphs": []})
            continue
        _check(chapters and node.tag == "para" and node.get("style") == "p"
               and len(node) and not (node.text or "").strip(), f"{path} 지원하지 않는 문단입니다.")
        verses = chapters[-1]["verses"]
        chapters[-1]["paragraphs"].append(len(verses) + 1)
        for marker in node:
            number = len(verses) + 1
            _check(marker.tag == "verse" and marker.attrib == {"number": str(number), "style": "v"}
                   and not len(marker) and not (marker.text or "").strip(),
                   f"{path} {len(chapters)}장 {number}절 표식 또는 중첩 요소 오류.")
            verses.append((marker.tail or "").strip() or None)
    return chapters


def _content(files, metadata, local_name, modern):
    publication = _one(metadata, "publications/publication")
    _check(publication.get("default") == "true", "기본 publication이 필요합니다.")
    order = _index(_one(publication, "structure"), "content", "role")
    canonical = _index(_one(publication, "canonicalContent"), "book", "code")
    names = _index(_one(metadata, "names"), "name", "id")
    vrs, mappings = _versification(files, modern)
    _check(order.keys() == canonical.keys() and
           (order.keys() <= vrs.keys() if modern else order.keys() == vrs.keys()),
           "structure, canonicalContent, versification.vrs의 권 코드 집합이 다릅니다.")
    _check(names.keys() == {"book-" + code.lower() for code in order}, "names 권 ID가 다릅니다.")
    expected = {"metadata.xml", "rvmetadata.xml", VRS}
    if modern:
        expected.update(path for path in files if path.startswith("release/") and
                        (path.endswith(".ldml") or path == "release/styles.xml"))
    else:
        expected.add("license.xml")
    books, details, stats = [], [], Counter()
    for code, entry in order.items():
        path = f"release/USX_1/{code}.usx"
        ref = "book-" + code.lower()
        _check(re.fullmatch("[A-Z0-9]{3}", code) and entry.get("src") == path
               and entry.get("name") == ref, f"{code}의 role, src, name 연결 오류.")
        expected.add(path)
        node = names[ref]
        labels = {"name": _field(node, "long"), "short": _field(node, "short"),
                  "abbr": _field(node, "abbr")}
        if modern:
            chapters, counts3 = read_usx3(_xml(files, path, "usx"), code, labels)
            stats.update(counts3)
        else:
            chapters = _read_usx(files, path, code, labels, local_name)
        counts = [len(c["verses"]) for c in chapters]
        _check(counts == vrs[code], f"{code} USX와 versification.vrs의 장·절 수가 다릅니다.")
        books.append({"code": code, **labels, "chapters": chapters})
        item = {
            "code": code, **labels, "path": path, "bytes": len(files[path]),
            "chapters": len(counts), "verses": sum(counts),
            "verses_per_chapter": counts,
        }
        item["plain_text_paragraphs" if modern else "paragraphs"] = sum(
            len(c["paragraphs"]) for c in chapters
        )
        details.append(item)
    _check(files.keys() == expected, f"목차 밖 ZIP 경로가 있습니다. {sorted(files.keys() - expected)}")
    return books, details, {
        "vrs_books": len(vrs), "vrs_mapping_lines": mappings, **stats,
    }


def _dbl(files, info, report, strict):
    metadata = _xml(files, "metadata.xml", "DBLMetadata")
    modern = report["version"] == "2.2.1"
    identifier = metadata.get("id")
    _check(identifier and metadata.get("version") == report["version"], "DBL ID 또는 RV 버전 오류.")
    _check(metadata.get("revision") == str(info["revision"]), "DBL과 RV의 revision이 다릅니다.")
    if not modern:
        license_xml = _xml(files, "license.xml", "license")
        _check(identifier == license_xml.get("id"), "DBL ID와 license ID가 다릅니다.")
        rights = _one(license_xml, "publicationRights")
        _check(not _field(rights, "denyPlatforms", empty=True),
               "플랫폼 제한이 있는 자료는 이 변환기가 지원하지 않습니다.")
        permissions = {}
        for key in vars(PublicationRights()):
            value = _field(rights, key)
            _check(value in ("true", "false"), f"publicationRights/{key} 값 오류.")
            permissions[key] = value == "true"
        info["publication_rights"] = permissions
    identity = _one(metadata, "identification")
    dbl_name, dbl_abbr = _field(identity, "name"), _field(identity, "abbreviation")
    if not modern:
        _check(dbl_name == info["name"] and dbl_abbr == info["abbreviation"],
               "DBL과 RV의 판본명 또는 약어가 다릅니다.")
    report["manifest"] = _manifest(metadata, files, strict, modern)
    local = _field(identity, "nameLocal")
    books, details, stats = _content(files, metadata, local, modern)
    lang = _one(metadata, "language")
    info.update({
        "name_local": local,
        "rights_holder": metadata.findtext("agencies/rightsHolder/name") or "",
        "language": {"name": _field(lang, "name"), "iso": _field(lang, "iso"),
                     "script": _field(lang, "script"), "script_code": _field(lang, "scriptCode"),
                     "direction": _field(lang, "scriptDirection")},
        "books": books,
    })
    report.update(id=identifier, name_local=local, dbl_name=dbl_name, dbl_abbreviation=dbl_abbr,
                  format="USX 3.0" if modern else "USX 2.0", books=details, **stats)


def inspect_bytes(data: bytes, *, strict=False) -> Inspection:
    try:
        files, inventory = _unzip(data)
    except (BadZipFile, NotImplementedError, EOFError, zlib.error) as exc:
        raise FormatError(f"ZIP 읽기 오류. {exc}") from exc
    rv = _xml(files, "rvmetadata.xml", "RVBibleMetdata")
    version = _field(rv, "version")
    revision = _field(rv, "revision")
    _check(re.fullmatch("[1-9][0-9]*", revision), "RV revision이 잘못되었습니다.")
    abbreviation = _field(rv, "abbreviation")
    display = (abbreviation if version == "1" and rv.find("displayAbbreviation") is None
               else _field(rv, "displayAbbreviation"))
    info = {"name": _field(rv, "name"), "abbreviation": abbreviation,
            "display_abbreviation": display, "revision": int(revision)}
    report = {
        "sha256": hashlib.sha256(data).hexdigest(), "bytes": len(data), "zip": inventory,
        **info, "version": version, "license_type": _field(rv, "licenseType"),
    }
    info["license"] = _field(rv, "license", empty=True)
    _check(report["license_type"] in ("0", "1"), "지원하지 않는 licenseType입니다.")
    info["license_type"] = int(report["license_type"])
    if version == "1":
        source, details, database = read_sqlite(files, info)
        info.update(source)
        report.update(format="SQLite", books=details, sqlite=database)
    elif version in ("2.1", "2.2.1"):
        _dbl(files, info, report, strict)
    else:
        raise FormatError(f"지원하지 않는 RV 버전입니다. {version}")
    edition = from_source(info)
    report["totals"] = {
        "books": len(edition.books),
        "chapters": sum(len(b.chapters) for b in edition.books),
        "verses": sum(len(c.verses) for b in edition.books for c in b.chapters),
    }
    if version == "2.1":
        report["totals"]["paragraphs"] = sum(b["paragraphs"] for b in report["books"])
    empty = []
    for n, b in enumerate(edition.books, 1):
        ref = str(n) if version == "1" else b.code
        for i, chapter in enumerate(b.chapters, 1):
            empty.extend(f"{ref} {i}:{j}" for j, v in enumerate(chapter.verses, 1) if v is None)
    report["empty_verses"] = empty
    return Inspection(edition, report)


def inspect_file(path: Path, *, strict=False) -> Inspection:
    _check(path.stat().st_size <= MAX_BYTES, "ZIP 파일이 128 MiB를 초과합니다.")
    return inspect_bytes(path.read_bytes(), strict=strict)
