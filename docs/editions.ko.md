# 네 가지 RVBible 파일의 차이

이 문서는 아래에 명시한 네 표본의 대조 결과다. 원본 성경 파일은 저장소에 포함하지 않는다. [KRV 세부 구조](format.ko.md)와 [권명·장절 수 전체 대조표](book-names.tsv)를 함께 볼 수 있다. 대조표는 두 DBL 파일의 `structure/content` 순번과 두 SQLite 파일의 `ZBOOK_INDEX`를 대응시켰다. SQLite 원본에는 USX 코드 열이 없다.

## 공통점과 차이

| RV 약어 | 언어 | ZIP 안 파일 수 | RV version / revision | 본문 형식 | 장 | 절 번호 | 평문이 없는 절 |
| --- | --- | ---: | --- | --- | ---: | ---: | ---: |
| KRV | 한국어 | 70 | 2.1 / 1 | DBL + USX 2.0 | 1,189 | 31,103 | 0 |
| ASV | 영어 | 71 | 2.2.1 / 11 | DBL + USX 3.0 | 1,189 | 31,102 | 16 |
| BBE | 영어 | 2 | 1 / 1 | SQLite | 1,189 | 31,102 | 5 |
| CUV | 중국어 번체 | 2 | 1 / 1 | SQLite | 1,189 | 31,102 | 2 |

네 파일 모두 ZIP 루트에 `rvmetadata.xml`이 있고 루트 요소는 `RVBibleMetdata`다. 네 판본 모두 66권이다. 버전과 ZIP 내부 구성으로 판독 방식을 선택한다. CUV의 파일명에는 `V2`가 있어도 XML 버전은 1이다. BBE에는 `displayAbbreviation`이 없어 도구에서 `abbreviation`으로 보완한다. KRV의 `licenseType`은 1, 나머지 셋은 0이다. 이 관찰로 값에 따른 앱 동작을 판단하지 않는다.

### 요한3서만 다른 것은 아니다

1,189장 각각의 절 개수를 대조했다. 다음 세 장을 제외한 1,186장은 네 판본의 절 개수가 같다. 절 번호의 수가 같다는 사실만으로 번역 본문이나 구절 경계까지 같다고 결론지을 수 없다.

| 권·장 | KRV | ASV | BBE | CUV |
| --- | ---: | ---: | ---: | ---: |
| 아가 6장 (`SNG`) | 14 | 13 | 13 | 13 |
| 고린도후서 13장 (`2CO`) | 13 | 14 | 14 | 14 |
| 요한3서 1장 (`3JN`) | 15 | 14 | 14 | 14 |

고정된 절 수 표를 사용하면 일부 구절이 사라지거나 다른 장절에 배치될 수 있다. 생성기는 매번 입력에 포함된 장절 수를 사용한다.

## ASV에서 구분되는 이름 필드

ASV에서는 60권의 이름 3종이 모두 다르고 6권은 그중 두 값이 같다. 아래 대응은 **66권 전부에서 일치**한다. KRV에서는 이름 세 종류가 같아 이 구분이 드러나지 않았다.

| DBL `names/name` | USX `para@style` | ASV 첫 권 | 입력 필드 |
| --- | --- | --- | --- |
| `long` | `toc1` | The First Book of Moses, Commonly Called Genesis | `name` |
| `short` | `h`, `toc2` | Genesis | `short` |
| `abbr` | `toc3` | Gen. | `abbr` |

`mt1`은 권의 표제다. ASV에서 65권에 있고 그중 64권은 `long`과 문자열이 다르다. 이사야에는 `mt1`이 없다. 표제가 여러 줄이라면 `mt2`, `mt3`도 쓰인다. 생성기는 KRV의 한 줄 표제 형태로 `mt1`에 `name`을 기록한다. `short`와 `abbr`를 생략하면 모든 이름 위치에 `name`을 넣는다. 이 방법은 서로 다른 필드가 화면에 선택될 때 이름이 달라질 가능성을 줄인다.

판본 이름과 권 이름은 별개다. ASV의 `identification/abbreviation`은 `engASV`지만 `publication/abbreviation`과 RV의 `abbreviation`은 `ASV`다. DBL 판본명과 RV 판본명도 다르다. USX `book` 텍스트는 한글판처럼 항상 `nameLocal`과 같지 않다. 내보낼 때 판본명과 약어는 RV 값을, 현지 이름은 DBL `nameLocal`을 사용한다.

### ASV의 본문 경계

* 시작에는 `<chapter number="1" style="c" sid="GEN 1"/>`와 `<verse number="1" style="v" sid="GEN 1:1"/>`가 있다. 끝에는 `<verse eid="GEN 1:1"/>`, `<chapter eid="GEN 1"/>`가 있다. 전체 `verse` 요소는 62,204개지만 시작과 끝을 한 번씩 세므로 실제 절은 31,102개다.
* `para`는 총 17,257개다. 5,142개 절이 둘 이상의 문단에 걸치며 열린 절을 이어 받는 `para@vid`가 6,567개다. 한 문단씩 처리하며 절 상태를 초기화하면 시가 문단 등의 일부가 누락된다.
* 도구는 열린 절의 텍스트, `char`의 인라인 텍스트, 뒤따르는 텍스트를 순서대로 합친다. 이어지는 문단은 절 안의 줄바꿈으로 보존한다. 각주 본문은 제외하고 각주 뒤 텍스트는 보존한다. 16개 절은 각주만 있어 평문 JSON에서 `null`이다. 편집용 평문 변환에서는 활자 스타일, 별도 제목, 각주 내용, 원래 XML 배치를 복원할 수 없다.
* VRS에는 117개 코드의 장절 정의와 149개 번호 변환식이 있다. 실제 목차는 `structure`의 66권이다. 도구는 그 66권의 장별 절 수를 대조한다. 주석과 변환식은 목차로 사용하지 않으며 변환식을 적용하지 않는다.
* ASV의 명세 69개는 전부 실제 크기와 MD5에 맞는다. USX 66개 외에 `release/eng_en.ldml`, `release/styles.xml`, VRS가 있다. MIME 형식은 XML과 LDML이 `application/xml`, VRS가 `text/plain`이다. `license.xml`과 명시적인 디렉터리 항목은 없다.

## BBE와 CUV의 SQLite 연결

두 파일은 각각 `Bible in Basic English.sqlite3` 또는 `Chinese Union Version Traditional.sqlite3`와 RV XML을 담고 있다. 두 DB의 테이블·인덱스 선언은 동일하다. 모두 `PRAGMA quick_check`를 통과했다.

| 테이블 | 주요 필드와 역할 |
| --- | --- |
| `ZBIBLE` | `Z_PK`, `ZBIBLE_NAME`, `ZBIBLE_ABBREVIATION`, `ZBIBLE_LANGUAGE`, `ZBIBLE_PUBLISHER`로 판본 한 행을 기술한다. |
| `ZBOOK` | `ZTOBIBLE`로 판본을 참조한다. 순서는 `ZBOOK_INDEX`, 권명은 `ZBOOK_NAME`이다. |
| `ZCHAPTER` | `ZTOBOOK`은 권의 `Z_PK`, `ZCHAPTER_NUMBER`는 해당 권 안의 장 번호다. |
| `ZVERSE` | `ZTOCHAPTER`는 장의 `Z_PK`, `ZVERSE_NUMBER`와 `ZVERSE_CONTENT`는 해당 장 안의 절 번호와 본문이다. |
| `Z_PRIMARYKEY` | 엔티티 번호 1~4는 차례로 Bible, Book, Chapter, Verse다. `Z_MAX`는 1, 66, 1,189, 31,102다. |
| `Z_METADATA` | 저장소 버전, UUID 및 모델 정보가 담긴 plist가 있다. |

`Z_PK`를 표시 순서로 사용하면 틀린다. 두 파일 모두 첫 권의 `Z_PK`가 38이고, 두 번째 권의 키는 BBE에서 1, CUV에서 65다. `ZBOOK_TESTIMENT`는 **이 철자 그대로** 두 파일 66권 모두 `old`라서 구약·신약을 구분하는 근거가 되지 못한다. 세 참조 열에는 각각 인덱스가 있다.

```sql
SELECT b.ZBOOK_INDEX, b.ZBOOK_NAME, c.ZCHAPTER_NUMBER,
       v.ZVERSE_NUMBER, v.ZVERSE_CONTENT
FROM ZBIBLE AS t
JOIN ZBOOK AS b ON b.ZTOBIBLE = t.Z_PK
JOIN ZCHAPTER AS c ON c.ZTOBOOK = b.Z_PK
JOIN ZVERSE AS v ON v.ZTOCHAPTER = c.Z_PK
ORDER BY b.ZBOOK_INDEX, c.ZCHAPTER_NUMBER, v.ZVERSE_NUMBER
```

모든 절 행이 줄바꿈으로 끝난다. BBE 시편 52:1, 53:1, 60:1, 88:1, 119:81과 CUV 역대상 22:19, 요한복음 7:53은 줄바꿈 하나뿐이다. 도구는 이들을 빈 자리로 보존한다. CUV의 권명 안 공백도 보존한다. 예를 들어 첫 권은 `創 世 記`다.

분석한 BBE·CUV 각 66권을 JSON으로 내보낼 때는 두 DBL 판본과 대조한 순번에 따라 KRV의 USX 코드를 부여한다. 새 사용자 자료에는 독립된 코드를 자동 배정한다. 등록 관련 열은 본문 변환에 사용하지 않는다. 출력은 KRV와 같은 DBL 2.1 + USX 2.0이다. DB 파일, 저장소 ID, 원래 서식과 등록 정보를 재생성하지 않는다.

## 표본 식별과 재검증

| 원본 파일 | SHA-256 |
| --- | --- |
| `KBS_Korean_Revised_Version.rvbible` | `2c2f349eed81c91834cb4b6218893b08acf6961715379a8f0bb0346894a4c7f0` |
| `publicdomain_American_Standard_Version_11.rvbible` | `f2d237c9fdb74738ff6b946f2b23d986c5faa11a2099b87e7718e404e14813eb` |
| `bbe-en.rvbible` | `242e5c236db9cff1a27691311e641a268cc532672a34aedfa26ec1e2e0e1f216` |
| `PublicDomain_cuvt-zh_V2.rvbible` | `b4a663abc82b3ea9739b3c25f404f9aabcc2acd014510e0bff1f902ad3e9a23c` |

해당 원본을 프로젝트의 `local/samples/`에 두고 `python3 -m unittest tests.test_samples -v`를 실행한다. XML은 별도 이벤트 파서로 공백을 제외한 전체 본문을 대조하고 SQLite는 위와 같은 조인 순서로 전체 행을 대조한다. 각 파일의 정규화된 내용도 JSON과 새 DBL 파일을 거쳐 다시 읽어 비교한다. 검사 중 생성한 원본 판본의 변환본을 프로젝트에 저장하지 않는다.
