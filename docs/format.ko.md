# KRV .rvbible 파일 구조 분석

분석 대상은 `KBS_Korean_Revised_Version.rvbible`이다. 아래 수치는 이 파일에서 관찰한 결과다. ASV·BBE·CUV와의 차이는 [판본 비교](editions.ko.md)에 정리했다. 생성 정책과 실제 앱에서 확인할 부분은 뒤에 따로 정리했다.

## 1. 컨테이너와 재현 방법

| 항목 | 관찰값 |
| --- | --- |
| 파일 크기 | 1,453,631 바이트 |
| SHA-256 | `2c2f349eed81c91834cb4b6218893b08acf6961715379a8f0bb0346894a4c7f0` |
| 형식 | ZIP, 선두 바이트 `50 4b 03 04` |
| 중앙 디렉터리 | 72항목, 일반 파일 70개(Deflate), 디렉터리 2개(Stored) |
| 압축 해제 크기 | 5,575,729 바이트, 모든 항목 CRC 정상 |
| 본문 | 66권, 1,189장, 4,950개 본문 문단, 31,103개 절 표식 |

```text
KBS_Korean_Revised_Version.rvbible
├── metadata.xml                27,516 B    DBL 2.1, 권명과 목차, 파일 명세
├── rvmetadata.xml                 703 B    판본 정보와 고지문
├── license.xml                    378 B    출판 권한
└── release/
    ├── versification.vrs        7,068 B    권별 장 번호와 절 수
    └── USX_1/                             USX 2.0, 권마다 한 파일
        ├── GEN.usx            264,151 B
        ├── EXO.usx            209,614 B
        ├── LEV.usx            146,695 B
        └── … 63개
```

최상위에 별도의 포장 폴더가 없다. 원본이 있다면 `local/samples/`에 둔 뒤 아래 명령으로 압축을 풀지 않고 조사할 수 있다. [권별 상세 결과](krv-inspection.json)에는 각 권의 세 이름, 장별 절 수, 경로와 명세 검증 결과가 있다. 본문은 포함하지 않았다.

```sh
python3 -m rvbible inspect local/samples/KBS_Korean_Revised_Version.rvbible --json
python3 -m rvbible verify local/samples/KBS_Korean_Revised_Version.rvbible
```

## 2. 권명과 목차의 연결

창세기·출애굽기·레위기는 파일에서 **권(book)** 이다. 그 아래 숫자로 된 장(chapter)과 절(verse)이 있다. 권명은 코드와 분리돼 있다. 아래 경로는 모두 `metadata.xml`의 `DBLMetadata` 아래에 있다.

| 경로 | 원본의 첫 권 | 연결 대상 |
| --- | --- | --- |
| `names/name@id` | `book-gen` | `content@name` |
| `names/name/{abbr,short,long}` | 모두 창세기 | 권명 세 형태 |
| `publications/publication/structure/content@role` | `GEN` | `canonicalContent/book@code`, USX의 `book@code`, VRS 행 키 |
| 같은 `content@src` | `release/USX_1/GEN.usx` | 실제 ZIP 경로와 `manifest/resource@uri` |
| 같은 `content@name` | `book-gen` | `names/name@id` |

`publication`은 한 개이며 `id="p1" default="true"`다. 순서를 기록하는 목록은 서로 다르다.

* `structure/content`와 `names/name`은 창세기부터 요한계시록까지 같은 순서다.
* `canonicalContent/book`과 명세의 USX 항목은 코드 사전순이다. 첫 세 항목은 `1CH 1CO 1JN`이다.
* ZIP 안의 USX 순서와 VRS 행 순서는 서로 같고 `HOS 1TH TIT`로 시작한다.

따라서 이 도구는 `structure/content`를 읽는 순서로 삼고 이름과 파일은 키로 찾는다. 새 파일의 권 목록은 일관되게 입력 순서로 기록한다. 원본 하나로는 앱이 어느 목록을 우선하는지 판별할 수 없다.

### ‘알파’ 한 권을 기록하는 예

아래는 권명 표시가 확인된 `custom-codes.rvbible`의 연결 예다. 가독성을 위해 줄과 본문을 줄였다. 생성기는 입력에 별도 약칭이 없을 때 같은 권명을 여덟 곳에 쓴다. 원본 66권에서도 권별로 이 여덟 값이 모두 같다.

```xml
<!-- metadata.xml의 names 안 -->
<name id="book-alp"><abbr>알파</abbr><short>알파</short><long>알파</long></name>
<!-- publication의 canonicalContent 안 -->
<book code="ALP"/>
<!-- 같은 publication의 structure 안 -->
<content name="book-alp" src="release/USX_1/ALP.usx" role="ALP"/>
```

```xml
<usx version="2.0">
  <book code="ALP" style="id">세 권 예제 (새 코드)</book>
  <para style="ide">Unicode (UTF8)</para>
  <para style="h">알파</para>
  <para style="toc1">알파</para>
  <para style="toc2">알파</para>
  <para style="toc3">알파</para>
  <para style="mt1">알파</para>
  <chapter number="1" style="c"/>
  <para style="p"> <verse number="1" style="v"/>첫 문장. <verse number="2" style="v"/>둘째 문장.</para>
</usx>
```

`book` 요소 안의 텍스트는 원본 66권에서 모두 판본의 `identification/nameLocal`인 ‘개역한글’이다. 이 자리에 권명을 넣으면 원본과 다른 구조가 된다. 예제의 첫 권은 `ALP`를 사용한다. 이에 따라 연결 키는 `book-alp`, 파일은 `ALP.usx`, VRS의 행 키는 `ALP`다. 화면에는 ‘알파’로 표시됐다.

## 3. 본문과 장절표

* USX 원본의 요소 종류는 `usx, book, para, chapter, verse` 다섯 가지다. 권마다 헤더 문단이 6개이며 본문 문단을 합해 `para`는 5,346개다.
* `chapter`는 루트 바로 아래 놓인 빈 시작 표식이다. 다음 장까지의 `para style="p"`가 그 장에 속한다. 장마다 문단이 1~39개, 본문 문단마다 절이 1~75개다.
* `verse`도 빈 시작 표식이다. 텍스트는 표식 뒤에서 다음 표식 또는 문단 끝까지 이어진다. Python ElementTree에서는 `verse.tail`에 있다. `verse.text`만 읽으면 본문을 잃는다.
* 모든 장·절 번호는 각각 1부터 연속된다. 31,103개는 실제 표식 수다. 이 중 13개는 본문이 ‘(없음)’이라도 번호가 있다. 예를 들어 마태복음 17장 21절이 그렇다. 요한3서도 이 파일에는 15절이 있다. 다른 판본의 통계로 교정하지 않는다.
* `release/versification.vrs`는 ASCII로 표현 가능한 66행이다. 각 행은 `코드 장:해당_장의_절_수 …`이며 마지막 숫자 뒤에 공백과 CRLF가 온다. 1,189장 전부에서 실제 절 수와 마지막 절 번호가 일치한다. 이 샘플만으로 결번이 있는 파일의 처리 규칙까지 정할 수는 없다.

예를 들어 알파가 2장이고 각 장에 2절과 1절이 있으면 한 행은 `ALP 1:2 2:1 \r\n`이다. 생성기는 장과 절을 입력에서 세며 KRV의 장절표를 복사하지 않는다.

## 4. 판본과 권리 정보

| 파일 | 관찰한 내용 |
| --- | --- |
| `metadata.xml` | `DBLMetadata version="2.1" id="3c382afbf70a4326" revision="1"`. `identification`에 영문 이름, 현지 이름, 약어, 설명, 범위, 생성 도구가 있다. |
| `rvmetadata.xml` | 루트 철자가 정확히 **`RVBibleMetdata`** 이다. `name`은 Korean Revised Version, `abbreviation`과 `displayAbbreviation`은 KRV, `version`은 2.1, `revision`과 `licenseType`은 각각 1이다. `license`는 고지문이다. |
| `license.xml` | `license@id`가 DBL ID와 같다. `publicationRights` 안에 오프라인, 오디오, 각주, 상호 참조, 새 출판자 허용 필드 및 `denyPlatforms`가 있다. |

DBL의 다른 섹션에는 `type, relationships, agencies, language, countries, format, source, copyright, promotion, archiveStatus`가 있다. 원본의 언어는 `한국어 / kor / LTR`이고 문자 필드는 실제 한글 본문과 달리 `Latin / Latn`이다. 판권, 단체, 보관 일시와 이 문자 필드는 원본에 고유한 정보다. 생성기는 원본의 기관명, 저작권 문구, ID나 이용 허락을 새 자료에 전용하지 않는다.

## 5. 명세와 실제 ZIP 비교

`manifest/resource`의 `size`는 압축 전 바이트 수다. `checksum`은 해당 바이트열의 소문자 MD5 32자리와 일치한다. `mimeType`은 모두 `application/octet-stream`이다. 예를 들어 `GEN.usx`는 264,151바이트이고 `6812fafc01348c6b63c91135800938f9`다. XML을 다시 직렬화하거나 개행을 바꾸기 전의 원시 바이트로 검증해야 한다.

| 대조 항목 | 결과 |
| --- | --- |
| 명세 항목 | 69개 |
| ZIP에 존재하고 크기와 MD5가 모두 일치 | USX 66개, `license.xml`, `release/versification.vrs`로 총 68개 |
| 명세에만 존재 | `release/metadata.xml`, 크기 13,396, MD5 `e91bbb7acb1ddf6fb519af15ffba90c4` |
| 명세에 없는 루트 파일 | `metadata.xml` 자체와 `rvmetadata.xml` |

루트의 27,516바이트짜리 `metadata.xml`과 누락된 파일은 경로도 크기도 다르다. 누락 이유는 알 수 없다. 새 출력은 실제 리소스에 대해서만 명세를 만들고, 한 건이라도 불일치하면 저장하지 않는다. MD5는 여기서 파일 포맷과의 일치 여부를 확인하는 용도다.

## 6. 실제 표시 결과와 대조 파일

두 예제의 ProPresenter 표시 결과와 내부 값은 다음과 같다.

| 비교한 값 | ABGX · 권명 표시 성공 | ABG · ‘설치된 성경이 없음’ |
| --- | --- | --- |
| 파일 | [custom-codes.rvbible](../examples/custom-codes.rvbible) | 초기 비교 파일 (미포함) |
| 권 코드 | ALP, BET, GAM | GEN, EXO, LEV |
| 판본명 | 세 권 예제 (새 코드) | 세 권 예제 |
| 판본 약어와 표시 약어 | ABGX | ABG |
| DBL ID와 license ID | `325ae7910ae33403` | `e5db38f6832ec5f1` |
| RV 고지문과 DBL copyright | 빈 고지문, copyright 생략 | 예제 고지문 있음 |
| 표시된 권명 | 알파, 베타, 감마 | 확인 불가 |

두 파일의 권명 여덟 위치, 절 본문, 문단 경계와 장절 수가 같다. 권 코드가 바뀌면 목차, 파일 경로, USX, VRS, 명세 체크섬도 함께 바뀐다. 제목과 약어, 고지문까지 다르므로 현재 결과만으로 특정 필드 하나를 실패 원인으로 지목할 수는 없다.

권 코드만 교체한 대조 파일은 실패한 ABG와 동일한 파일명, 판본명, 약어, ID, 고지문을 유지한다. 세 권 코드를 `ALP/BET/GAM`으로 바꾸고 관련 참조와 크기·체크섬을 다시 계산했다. 두 ABG의 `rvmetadata.xml`과 `license.xml`은 바이트 단위로 같다. 대조 파일은 구조 검증만 마쳤으며 저장소에 포함하지 않는다. `python3 -m unittest tests.test_build.BuildTests.test_changing_book_codes_keeps_the_edition_and_verse_text`로 메모리에서 이 비교를 재현할 수 있다. **두 ABG는 이름과 ID가 같으므로 함께 설치하지 않는다.** 테스트할 경우 별도 환경에서 한 번에 한 파일씩 비교한다. 일반 사용에는 ABGX를 권장한다.

## 7. 확인 범위

위 연결과 수치는 원본 파일에서 검증할 수 있다. **앱이 화면 표시, 검색, 정렬, 설치에 사용하는 우선순위와 허용 코드 목록은 파일 하나에서 확정할 수 없다.** 생성 형식은 KRV에서 본 DBL 2.1 + USX 2.0의 평문 구조다. ASV의 USX 3.0과 BBE·CUV의 SQLite 입력은 [판본별 변환 규칙](editions.ko.md)에 따라 읽는다. 임의의 USX 변형이나 여러 출판물이 섞인 입력까지 지원하지는 않는다. 사용법과 화면에서 확인할 항목은 [사용 안내](usage.ko.md)에 있다.
