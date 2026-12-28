"""Run with python3 -m rvbible."""
from __future__ import annotations

import argparse
import csv
import json
import sys
from pathlib import Path

from . import build, compare, inspect_file, load_source
from .model import FormatError


def _source_options(parser):
    parser.add_argument("--name", help="CSV/TSV 판본명")
    parser.add_argument("--abbreviation", help="CSV/TSV 판본 약어")


def _parser():
    parser = argparse.ArgumentParser(prog="python3 -m rvbible", description="RVBible 평문 판본 도구")
    commands = parser.add_subparsers(dest="command", required=True)
    generate = commands.add_parser("build", help="JSON, CSV 또는 TSV를 검증된 .rvbible로 변환")
    generate.add_argument("source", type=Path)
    generate.add_argument("-o", "--output", type=Path, required=True, help="새 .rvbible 파일")
    _source_options(generate)
    for command, help_text in [
        ("inspect", "판본, 권 목록과 장절 통계 조회"),
        ("verify", "ZIP, 명세, 권명, USX와 장절표를 검증"),
        ("export", "수정 가능한 JSON으로 본문과 권명 내보내기"),
    ]:
        sub = commands.add_parser(command, help=help_text)
        sub.add_argument("archive", type=Path)
        sub.add_argument("--strict", action="store_true", help="release/metadata.xml 누락도 오류로 처리")
        if command == "inspect":
            sub.add_argument("--json", action="store_true", help="본문 없는 JSON 분석 결과")
        if command == "verify":
            sub.add_argument("--source", type=Path, help="입력과 권 순서, 이름, 문단, 전체 본문 대조")
            _source_options(sub)
        if command == "export":
            sub.add_argument("-o", "--output", type=Path, required=True, help="새 .json 파일")
    return parser


def _write(path, data, suffix):
    if path.suffix.lower() != suffix:
        raise FormatError(f"출력 파일 확장자는 {suffix} 이어야 합니다.")
    path.parent.mkdir(parents=True, exist_ok=True)
    try:
        with path.open("xb") as stream:
            stream.write(data)
    except FileExistsError as exc:
        raise FormatError(f"기존 파일을 덮어쓰지 않습니다. 다른 경로를 지정하세요. {path}") from exc


def _json(data):
    return json.dumps(data, ensure_ascii=False, indent=2)


def _run(args):
    if args.command == "build":
        edition = load_source(args.source, name=args.name, abbreviation=args.abbreviation)
        _write(args.output, build(edition), ".rvbible")
        print(f"생성 및 원문 대조 완료  {args.output}  ({len(edition.books)}권)")
        return

    result = inspect_file(args.archive, strict=args.strict)
    report, edition = result.report, result.edition
    if args.command == "inspect" and args.json:
        print(_json(report))
        return
    manifest = report.get("manifest")
    for path in report.get("manifest", {}).get("missing", []):
        print(f"경고  명세에만 있고 ZIP에 없는 파일  {path}", file=sys.stderr)
    if args.command == "export":
        _write(args.output, (_json(edition.to_source()) + "\n").encode("utf-8"), ".json")
        if report["format"] == "USX 3.0":
            print(f"평문 변환  서식·제목과 각주 {report.get('notes', 0)}개 제외", file=sys.stderr)
        if report["format"] == "SQLite":
            print("평문 변환  원본의 권 순번에 따라 USX 코드를 배정했습니다.", file=sys.stderr)
        if report["empty_verses"]:
            print(f"빈 절 {len(report['empty_verses'])}개는 null로 번호를 보존했습니다.", file=sys.stderr)
        print(f"JSON 저장 완료  {args.output}")
        return
    if args.command == "verify":
        if args.source is not None:
            compare(load_source(args.source, name=args.name, abbreviation=args.abbreviation), edition)
            print("입력과 판본 정보, 권 순서·이름, 문단과 전체 본문 일치")
        elif args.name is not None or args.abbreviation is not None:
            raise FormatError("--name과 --abbreviation은 --source 표 입력에만 사용합니다.")
        print("파일 검증 완료", end="  ")
    t = report["totals"]
    result = (f"명세 {manifest['verified']}/{manifest['entries']} 일치" if manifest
              else "SQLite quick_check 및 권·장·절 연결 정상")
    print(f"{edition.name} ({edition.abbreviation})  {report['format']}  "
          f"{t['books']}권 {t['chapters']}장 {t['verses']}절  {result}")
    if report["empty_verses"]:
        print(f"평문이 없는 절 {len(report['empty_verses'])}개  " + ", ".join(report["empty_verses"]))
    if args.command == "inspect":
        for book in report["books"]:
            key = book.get("code") or f"#{book['index']}"
            names = list(dict.fromkeys(book[k] for k in ("short", "abbr", "name") if k in book))
            print(f"{key}  {' / '.join(names)}  {book['chapters']}장 {book['verses']}절")


def main():
    try:
        _run(_parser().parse_args())
    except (OSError, ValueError, csv.Error, RecursionError) as exc:
        print(f"오류  {exc}", file=sys.stderr)
        return 1
    return 0


if __name__ == "__main__":
    sys.exit(main())
