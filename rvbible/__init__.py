"""Build and check local ProPresenter Bible archives."""

from .model import Edition, FormatError, from_source
from .reader import inspect_bytes, inspect_file
from .sources import load_source
from .writer import pack


def compare(expected: Edition, actual: Edition) -> None:
    """Require full content equality and report the first mismatch without quoting text."""
    for field in vars(expected):
        if field != "books" and getattr(expected, field) != getattr(actual, field):
            raise FormatError(f"입력과 판본 정보가 다릅니다. {field}")
    if len(expected.books) != len(actual.books):
        raise FormatError("입력과 권 수가 다릅니다.")
    for index, (a, b) in enumerate(zip(expected.books, actual.books), 1):
        if (a.code, a.name, a.short, a.abbr) != (b.code, b.name, b.short, b.abbr):
            raise FormatError(f"입력과 {index}권의 코드, 이름 또는 순서가 다릅니다.")
        if len(a.chapters) != len(b.chapters):
            raise FormatError(f"입력과 {a.name}의 장 수가 다릅니다.")
        for ch, (one, two) in enumerate(zip(a.chapters, b.chapters), 1):
            if one.paragraphs != two.paragraphs or len(one.verses) != len(two.verses):
                raise FormatError(f"입력과 {a.name} {ch}장 문단 또는 절 수가 다릅니다.")
            for n, (v, w) in enumerate(zip(one.verses, two.verses), 1):
                if v != w:
                    raise FormatError(f"입력과 {a.name} {ch}장 {n}절 본문이 다릅니다.")


def build(edition: Edition) -> bytes:
    """Return a verified RVBible archive ready to write to a file."""
    data = pack(edition)
    compare(edition, inspect_bytes(data, strict=True).edition)
    return data


__all__ = ["Edition", "FormatError", "build", "compare", "from_source",
           "inspect_bytes", "inspect_file", "load_source"]
