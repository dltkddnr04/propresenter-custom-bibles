"""Serialize the KRV-shaped DBL 2.1 / USX 2.0 profile, entirely from source."""
from __future__ import annotations

import hashlib
import io
import xml.etree.ElementTree as ET
from zipfile import ZIP_DEFLATED, ZIP_STORED, ZipFile, ZipInfo

from .model import Book, Edition


def _children(parent, **values):
    for key, value in values.items():
        ET.SubElement(parent, key).text = str(value)


def _xml(root):
    ET.indent(root)
    return ET.tostring(root, encoding="utf-8", xml_declaration=True) + b"\n"


def _rvmetadata(edition):
    # The spelling is literal in KRV.
    root = ET.Element("RVBibleMetdata")
    _children(root, name=edition.name, abbreviation=edition.abbreviation,
              displayAbbreviation=edition.display_abbreviation, version="2.1",
              revision=edition.revision, licenseType=edition.license_type, license=edition.license)
    return _xml(root)


def _license(identifier, permissions):
    root = ET.Element("license", id=identifier)
    rights = ET.SubElement(root, "publicationRights")
    _children(rights, **{key: str(value).lower() for key, value in vars(permissions).items()})
    ET.SubElement(rights, "denyPlatforms")
    return _xml(root)


def _path(code):
    return f"release/USX_1/{code}.usx"


def _metadata(edition, identifier, resources):
    root = ET.Element("DBLMetadata", version="2.1", id=identifier, revision=str(edition.revision))
    _children(ET.SubElement(root, "identification"), name=edition.name,
              nameLocal=edition.name_local, abbreviation=edition.abbreviation,
              description="", scope="Bible", bundleProducer="rvbible")
    _children(ET.SubElement(root, "type"), medium="text", isConfidential="false",
              hasCharacters="true", isTranslation="false", isExpression="true", audience="Common")
    ET.SubElement(root, "relationships")
    agencies = ET.SubElement(root, "agencies")
    if edition.rights_holder:
        _children(ET.SubElement(agencies, "rightsHolder"), name=edition.rights_holder)
    lang = edition.language
    _children(ET.SubElement(root, "language"), name=lang.name, iso=lang.iso,
              script=lang.script, scriptCode=lang.script_code, scriptDirection=lang.direction)
    ET.SubElement(root, "countries")
    _children(ET.SubElement(root, "format"), versedParagraphs="false")
    names = ET.SubElement(root, "names")
    manifest = ET.SubElement(root, "manifest")
    for uri, data in resources.items():
        ET.SubElement(manifest, "resource", uri=uri, size=str(len(data)),
                      checksum=hashlib.md5(data, usedforsecurity=False).hexdigest(),
                      mimeType="application/octet-stream")
    ET.SubElement(root, "source")
    publications = ET.SubElement(root, "publications")
    publication = ET.SubElement(publications, "publication", id="p1", default="true")
    canonical = ET.SubElement(publication, "canonicalContent")
    structure = ET.SubElement(publication, "structure")
    for book in edition.books:
        ref = "book-" + book.code.lower()
        _children(ET.SubElement(names, "name", id=ref),
                  abbr=book.abbr, short=book.short, long=book.name)
        ET.SubElement(canonical, "book", code=book.code)
        ET.SubElement(structure, "content", name=ref, src=_path(book.code), role=book.code)
    if edition.license:
        statement = ET.SubElement(ET.SubElement(root, "copyright"), "fullStatement")
        _children(ET.SubElement(statement, "statementContent", type="xhtml"), p=edition.license)
    return _xml(root)


def _usx(book: Book, local_name: str) -> bytes:
    root = ET.Element("usx", version="2.0")
    ET.SubElement(root, "book", code=book.code, style="id").text = local_name
    for style, text in (("ide", "Unicode (UTF8)"), ("h", book.short), ("toc1", book.name),
                        ("toc2", book.short), ("toc3", book.abbr), ("mt1", book.name)):
        ET.SubElement(root, "para", style=style).text = text
    for number, chapter in enumerate(book.chapters, 1):
        ET.SubElement(root, "chapter", number=str(number), style="c")
        boundaries = chapter.paragraphs + (len(chapter.verses) + 1,)
        for start, end in zip(boundaries, boundaries[1:]):
            para = ET.SubElement(root, "para", style="p")
            para.text = " "
            for i in range(start, end):
                verse = ET.SubElement(para, "verse", number=str(i), style="v")
                verse.tail = (chapter.verses[i - 1] or "") + (" " if i + 1 < end else "")
    # Pretty-print only between top-level elements. The verse tails are content.
    root.text = "\n  "
    for child in root:
        child.tail = "\n  "
    root[-1].tail = "\n"
    return ET.tostring(root, encoding="utf-8", xml_declaration=True) + b"\n"


def _vrs(books):
    lines = []
    for book in books:
        counts = " ".join(f"{n}:{len(c.verses)}" for n, c in enumerate(book.chapters, 1))
        lines.append(f"{book.code} {counts} \r\n")
    return "".join(lines).encode("ascii")


def _put(archive, path, data=b""):
    # ZipInfo uses a fixed timestamp, making repeated local builds reproducible.
    entry = ZipInfo(path)
    entry.create_system = 3
    entry.external_attr = ((0o40755 << 16) | 0x10) if entry.is_dir() else (0o100644 << 16)
    archive.writestr(entry, data, compress_type=ZIP_STORED if entry.is_dir() else ZIP_DEFLATED)


def pack(edition: Edition) -> bytes:
    """Produce a standalone ZIP, without reading a Bible or installing anything."""
    key = f"rvbible/local/1\0{edition.abbreviation}\0{edition.name}".encode("utf-8")
    identifier = hashlib.sha256(key).hexdigest()[:16]
    resources = {_path(b.code): _usx(b, edition.name_local) for b in edition.books}
    resources["license.xml"] = _license(identifier, edition.publication_rights)
    resources["release/versification.vrs"] = _vrs(edition.books)
    output = io.BytesIO()
    with ZipFile(output, "w") as archive:
        _put(archive, "metadata.xml", _metadata(edition, identifier, resources))
        _put(archive, "release/")
        _put(archive, "release/versification.vrs", resources["release/versification.vrs"])
        _put(archive, "release/USX_1/")
        for book in edition.books:
            path = _path(book.code)
            _put(archive, path, resources[path])
        _put(archive, "license.xml", resources["license.xml"])
        _put(archive, "rvmetadata.xml", _rvmetadata(edition))
    return output.getvalue()
