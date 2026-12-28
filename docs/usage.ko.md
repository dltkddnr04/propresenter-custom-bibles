# 새 권명으로 ProPresenter 성경 파일 만들기

[표시 확인된 예제](../examples/custom-codes.rvbible) · [편집할 JSON](../examples/custom-codes.json) · [CSV](../examples/custom-codes.csv) · [KRV 파일 구조](format.ko.md) · [네 판본 비교](editions.ko.md) · [66권 대조표](book-names.tsv)

Python 3.9 이상에서 프로젝트 루트의 터미널로 실행한다. 외부 패키지, 인터넷, 원본 성경, 앱 설치 없이 JSON·CSV·TSV를 KRV 방식의 **DBL 2.1 + USX 2.0** ZIP으로 만들 수 있다. 도구는 앱을 열거나 설치된 성경을 변경하지 않는다.

## 1. 예제 실행

```sh
python3 -m rvbible build examples/custom-codes.json -o output/custom-codes.rvbible
python3 -m rvbible inspect output/custom-codes.rvbible
python3 -m rvbible verify output/custom-codes.rvbible --strict --source examples/custom-codes.json
```

```text
세 권 예제 (새 코드) (ABGX)  USX 2.0  3권 5장 9절  명세 5/5 일치
ALP  알파  2장 3절
BET  베타  1장 3절
GAM  감마  2장 3절
```

`build`는 저장 전에 새 ZIP을 다시 읽어 입력과 대조한다. 권 순서, 코드, 이름, 각 장의 문단·절 수와 모든 절의 평문을 비교한다. 출력 폴더는 자동으로 만들고 기존 파일은 덮어쓰지 않는다. 다시 만들 때는 새 파일명을 지정한다.

### ProPresenter에서 확인한 결과

**`custom-codes.rvbible`에서 알파·베타·감마 세 권이 모두 표시되는 것을 확인한 사례가 있다.** 새 자료를 만들 때 이 파일과 같은 [JSON 예제](../examples/custom-codes.json)를 출발점으로 권장한다. 파일 검증과 실제 앱 표시 결과는 구분해야 한다.

| 파일 | 약어 | 내부 권 코드 | 테스트 환경의 결과 |
| --- | --- | --- | --- |
| [custom-codes.rvbible](../examples/custom-codes.rvbible) | ABGX | ALP, BET, GAM | 알파·베타·감마 모두 표시 |
| 초기 비교 파일 (미포함) | ABG | GEN, EXO, LEV | ‘설치된 성경이 없음’으로 표시됨 |

두 파일 모두 3권 5장 9절이며 권명과 본문은 같다. 판본명과 약어, 그에 따른 ID, 고지문도 달라 실패 원인을 권 코드로 단정할 수 없다. 기존 성경의 정상적인 `GEN` 코드까지 사용할 수 없다는 뜻도 아니다. [두 파일의 차이와 대조 파일](format.ko.md#6-실제-표시-결과와-대조-파일)을 참고한다.

## 2. 내 자료로 만들기

프로젝트 루트에 `local/` 폴더를 만들고 `local/my-book.json`에 아래와 같이 UTF-8로 저장한다. 입력 배열 순서가 권 순서다. 각 권의 `chapters` 안 배열 하나가 한 장이고, 그 안 문자열 하나가 한 절이다. 장과 절은 각각 1부터 매긴다.

```json
{
  "name": "나의 모음집",
  "abbreviation": "MYP",
  "books": [
    {"code": "ALP", "name": "알파", "chapters": [["첫 장 첫 절", "첫 장 둘째 절"], ["둘째 장 첫 절"]]},
    {"code": "BET", "name": "베타", "chapters": [["베타의 시작"]]},
    {"code": "GAM", "name": "감마", "chapters": [["감마의 시작", "감마의 끝"]]}
  ]
}
```

```sh
python3 -m rvbible build local/my-book.json -o output/MYP.rvbible
```

| 필드 | 규칙 |
| --- | --- |
| 판본 `name`, `abbreviation` | 필수. 사용 중인 다른 판본과 구분되는 이름과 약어를 권장한다. |
| `name_local`, `display_abbreviation`, `revision` | 생략하면 각각 판본명, 약어, 1이다. `revision`은 양의 정수다. |
| `books[].name` | 필수 권명. DBL `long`, USX `toc1`, `mt1`에 기록한다. |
| `books[].short`, `books[].abbr` | 기본값은 각각 권명이다. `short`는 DBL 짧은 이름과 USX `h`, `toc2`에, `abbr`는 DBL 약어와 USX `toc3`에 쓴다. |
| `books[].code` | 선택. 영문 대문자·숫자 세 자리다. 지정한 코드를 먼저 예약한다. 생략한 권은 `XAA`, `XAB`, `XAC` 순으로 새 코드를 배정한다. KRV 및 ASV의 장절표에 있는 117개 코드는 자동 배정에서 제외한다. |
| `language` | 기본은 한국어다. 영어 예시는 `{"name":"English","iso":"eng","script":"Latin","script_code":"Latn","direction":"LTR"}`이다. 다른 언어라면 다섯 필드를 함께 지정한다. |
| `license`, `rights_holder` | 자료의 고지문과 권리자 이름. 생략하면 공란이다. |

자동 배정한 코드는 입력 순서에 따라 달라진다. 판본을 업데이트할 때 기존 코드가 유지되어야 한다면 각 권에 직접 지정한다. 새 자동 코드의 앱 표시는 아직 확인되지 않았다. **출애굽기 한 권만** 만들거나 순서를 바꾼 성경이라면 `"code": "EXO"`처럼 직접 지정한다. 코드만 지정하고 권명을 생략할 수는 없다. 사용자가 지정한 권 수, 장 수와 절 수는 원본 66권의 분량에 묶이지 않는다. 번호 이외의 장 제목을 독립된 메뉴 항목으로 처리하는 구조는 표본에서 확인되지 않았다.

* 문단을 나누려면 한 장을 `{"verses":["첫 절","둘째 절","셋째 절"],"paragraphs":[1,3]}`처럼 쓴다. 1절과 3절에서 문단을 시작한다.
* 번호만 있는 자리는 JSON `null`로 둔다. 예를 들어 `["첫 절",null,"셋째 절"]`은 3절을 유지한다. 빈 문자열은 오류로 처리한다. 원본의 ‘(없음)’ 같은 문구는 그대로 보존된다.
* 양끝 공백을 정리하고 줄바꿈을 LF로 맞춘다. 본문 안의 줄바꿈과 XML 특수 문자는 보존한다. 중복 코드, 다른 권과 겹치는 이름·약칭, 빈 장, 잘못된 문단 번호, XML 제어 문자 등은 거부한다.

### CSV와 TSV

[예제 CSV](../examples/custom-codes.csv)의 머리글은 `code,book,chapter,verse,text`다. `code` 열은 생략할 수 있다. 같은 권은 연속된 행에 두고 장·절 번호를 1부터 오름차순으로 적는다. 번호가 빠지거나 중복되면 해당 행을 알려준다. TSV는 같은 열을 탭으로 구분한다. 두 형식 모두 UTF-8 BOM을 지원한다.

```sh
python3 -m rvbible build examples/custom-codes.csv \
  --name '세 권 예제 (새 코드)' --abbreviation ABGX -o output/ABGX.rvbible
python3 -m rvbible verify output/ABGX.rvbible --strict \
  --source examples/custom-codes.csv --name '세 권 예제 (새 코드)' --abbreviation ABGX
```

CSV·TSV는 기본 한국어 판본 설정을 사용한다. 외국어 설정, 약칭, 권리 정보나 빈 절 표식이 필요하면 JSON 또는 아래 Python 인터페이스를 사용한다.

### 다른 데이터베이스나 API 연결

외부 형식은 판본 → 권 → 장 → 절 순으로 묶은 뒤 `from_source`에 전달하면 된다. 정렬은 데이터 원본에서 확정한다. 아래 코드는 외부 서비스와 통신하지 않는다.

```python
from pathlib import Path
from rvbible import build, from_source

rows = [("하늘", "SKY", [["별", "달"]]), ("바다", "SEA", [["물결"], ["등대"]])]
edition = from_source({
    "name": "관찰 기록",
    "abbreviation": "OBS",
    "books": [{"name": title, "code": code, "chapters": chapters}
              for title, code, chapters in rows],
})
data = build(edition)
Path("output").mkdir(exist_ok=True)
with Path("output/OBS.rvbible").open("xb") as output:
    output.write(data)
```

## 3. 기존 파일을 읽거나 변환하기

이 절의 명령은 별도로 보유한 원본을 `local/samples/`에 둔 경우에 사용한다. 예제만 있다면 `python3 -m rvbible export examples/custom-codes.rvbible -o output/custom-edit.json`으로 변환을 확인할 수 있다.

```sh
python3 -m rvbible inspect local/samples/KBS_Korean_Revised_Version.rvbible --json
python3 -m rvbible verify local/samples/bbe-en.rvbible
python3 -m rvbible export local/samples/bbe-en.rvbible -o output/bbe-edit.json
```

* `inspect --json`은 본문을 출력하지 않고 SHA-256, 권별 명칭과 장절표, 명세 대조 결과 또는 SQLite 정보를 보여준다.
* `verify`는 원본 KRV에 있던 `release/metadata.xml` 명세 누락을 경고한다. `--strict`는 이 경우에도 실패한다. 생성 파일은 항상 엄격하게 검증한다. 입력 ZIP과 압축 해제 총량에는 각각 128 MiB의 도구 한도가 있다.
* `export`는 **편집용 평문 JSON**을 만든다. 분석한 BBE·CUV의 66권은 대조한 순번에 따라 KRV 코드를 부여한다. DBL 파일은 원래 권 코드를 보존한다. ASV는 절 안의 문단을 줄바꿈으로 이어 붙이고 표제·서식·각주를 제외한다. 원본의 주석, 모든 출판 메타데이터, 등록 정보와 ZIP 배치까지 복제하지 않는다. 원본을 보존하고 편집한 파일에는 독립된 판본명과 약어를 사용한다.
* 새 ID는 판본명과 약어에서 결정적으로 계산한다. `revision`만 바꾸면 ID는 유지된다. `license_type`은 원본 파일의 숫자 값을 보존하며 새 입력의 기본값은 0이다. KRV의 `publication_rights` 다섯 불리언도 내보내고 다시 읽는다. 원본에 이 블록이 없는 경우와 새 입력은 `allowOffline`만 참으로 초기화한다. 이 값은 도구의 작성 기본값이며 권리 부여나 앱 등록을 뜻하지 않는다. 이용 권한이 있는 자료와 실제 고지문을 사용한다.

## 4. ProPresenter에서 확인할 항목

macOS에서 기존 성경 파일이 보관된 경로의 한 예는 `/Library/Application Support/RenewedVision/RVBibles/v2/`다. 이 경로는 컴퓨터의 공용 폴더다. 이 도구는 해당 위치에 아무것도 설치하지 않는다. 별도의 테스트 환경에서 기존 `.rvbible` 파일의 보관 위치를 확인하고, 설치 방식을 시험할 경우 원본을 그대로 둔 채 예제만 새 이름으로 추가한다. 버전마다 해당 경로를 읽는지, 공식 가져오기 메뉴가 사용자 파일을 지원하는지는 확인하지 않았다.

1. 표시가 확인된 `custom-codes.rvbible`을 기준으로 판본 목록에 ‘세 권 예제 (새 코드)’(ABGX)가 있는지 확인한다.
2. 권 목록에 알파 → 베타 → 감마가 나타나고 다른 63권이 없는지 확인한다.
3. 알파 2:1의 첫 단어는 ‘이튿날’, 베타 1:3은 ‘창문을’, 감마 2:2는 ‘새잎’이다. 권별 마지막 절과 장 개수가 맞는지도 확인한다.
4. 앱에서 확인한 범위는 ABGX의 세 권명 표시다. 개별 절 검색, 슬라이드 출력, 66권 초과 표시, 다른 앱 버전의 동작은 별도로 확인해야 한다.

## 5. 검증 재실행

```sh
python3 -m unittest discover -v
```

비교 문서에 기재된 네 원본을 `local/samples/`에 두면 전체 본문과 1,189장 대조까지 실행한다. 원본이 없는 환경에서는 해당 통합 검사만 건너뛴다. JSON과 CSV로 예제를 다시 생성한 뒤 저장소의 예제 파일과 ZIP 내부 경로·순서, 압축 전 파일 내용까지 대조한다. 잘못된 권명·장절·체크섬, 문단과 빈 절, 66권 초과 입력도 원본 없이 시험한다.
