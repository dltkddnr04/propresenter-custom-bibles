# ProPresenter Custom Bibles

JSON, CSV, TSV로 ProPresenter용 `.rvbible` 파일을 만들고 검사하는 비공식 Python 도구입니다. 원하는 권명과 순서, 장마다 다른 절 수를 지정할 수 있습니다. Python 3.9 이상의 표준 라이브러리만 사용합니다.

**[검증용 예제 다운로드](https://github.com/dltkddnr04/propresenter-custom-bibles/raw/refs/heads/main/examples/custom-codes.rvbible)** · [JSON 원본](examples/custom-codes.json) · [CSV 원본](examples/custom-codes.csv) · [상세 사용법](docs/usage.ko.md)

## 빠른 시작

```sh
git clone https://github.com/dltkddnr04/propresenter-custom-bibles.git
cd propresenter-custom-bibles
python3 -m rvbible build examples/custom-codes.json -o output/custom-codes.rvbible
python3 -m rvbible inspect output/custom-codes.rvbible
python3 -m rvbible verify output/custom-codes.rvbible --strict --source examples/custom-codes.json
```

Windows에서는 `python3` 대신 `py -3`을 사용할 수 있습니다. 예제는 다음처럼 읽힙니다.

```text
세 권 예제 (새 코드) (ABGX)  USX 2.0  3권 5장 9절  명세 5/5 일치
ALP  알파  2장 3절
BET  베타  1장 3절
GAM  감마  2장 3절
```

예제의 **알파·베타·감마**가 ProPresenter에서 모두 표시된 사례를 확인했습니다. 앱 버전별 설치 방식, 다른 권 코드와 대규모 자료의 화면 표시는 별도 확인이 필요합니다. 도구는 파일만 만들며 앱이나 설치된 성경을 변경하지 않습니다.

## 내 자료로 만들기

프로젝트 루트에 `local/` 폴더를 만들고 다음 형식으로 `local/my-book.json`을 저장합니다. `books`의 각 항목이 한 권, `chapters` 안의 배열 하나가 한 장, 배열 안의 문자열 하나가 한 절입니다.

```json
{
  "name": "관찰 기록",
  "abbreviation": "OBS",
  "books": [
    {"code": "SKY", "name": "하늘", "chapters": [["별", "달"], ["새벽빛"]]},
    {"code": "SEA", "name": "바다", "chapters": [["물결", "등대"]]}
  ]
}
```

```sh
python3 -m rvbible build local/my-book.json -o output/OBS.rvbible
```

코드는 영문 대문자와 숫자 세 자리로 지정합니다. 생략하면 `XAA`, `XAB` 순으로 자동 배정합니다. 파일을 저장하기 전에 권명, 문단, 모든 절의 평문, 장절표와 체크섬을 다시 대조합니다. 같은 이름의 출력 파일이 이미 있으면 덮어쓰지 않습니다.

| 명령 | 용도 |
| --- | --- |
| `build` | JSON·CSV·TSV를 DBL 2.1 + USX 2.0 패키지로 생성 |
| `inspect` | 권명, 순서, 장절 수 확인. `--json`으로 본문 없는 분석 결과 출력 |
| `verify` | ZIP과 내부 파일의 연결 검증. `--source`로 원문 대조 |
| `export` | 지원하는 DBL·SQLite 판본을 편집용 평문 JSON으로 변환 |

## 자료와 검증 범위

저장소에는 직접 작성한 9절짜리 예제만 포함합니다. 실제 성경 본문은 제공하지 않습니다. 사용 권한이 있는 자료를 `local/`에 두고 결과물을 `output/`에 저장하면 두 폴더 모두 Git 추적에서 제외됩니다.

- [상세 사용법](docs/usage.ko.md)에는 CSV·TSV, 언어, 약칭, 빈 절, Python 인터페이스와 앱 확인 절차가 있습니다.
- [KRV 파일 구조](docs/format.ko.md)에는 ZIP, 권명 연결, USX, 장절표, 명세의 대조 결과가 있습니다.
- [네 판본 비교](docs/editions.ko.md)와 [66권 대조표](docs/book-names.tsv)에서 KRV·ASV·BBE·CUV의 차이와 평문 변환 시 빠지는 정보를 확인할 수 있습니다.

```sh
python3 -m unittest discover -v
```

기본 테스트에는 실제 성경이 필요하지 않습니다. [비교 문서의 원본 파일](docs/editions.ko.md#표본-식별과-재검증)을 `local/samples/`에 두면 해당 판본의 통합 검사도 실행됩니다.
