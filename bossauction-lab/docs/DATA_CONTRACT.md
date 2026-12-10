# 경·공매 데이터 계약 초안

## 엔티티
- AuctionLot: id, source, sourceUrl, caseNumber, itemNumber, auctionType (court | public), address, propertyType, appraisedPriceKRW, minimumBidKRW, scheduleAtKST, status, updatedAtKST, provenance.
- AuctionEvent: lotId, eventAtKST, eventType, bidMinimumKRW, observedResult, provenance.
- Document: lotId, documentType, sourceUrl, publishedAt, sha256, accessRight.
- Watchlist: ownerId, lotId, createdAt (서버 운영 시 인증 필요).
- RiskReview: lotId, documentIds, checks[], reviewedBy, reviewedAt. 자동 위험 점수를 확정 법률판단으로 표시 금지.

## 정합성·수집 게이트
1. source + original lot/case/item key로 중복 제거.
2. 원문의 기준일, 입찰기간/매각기일, 타임존을 별도 필드에 보존.
3. 결측값은 null, 절대 0이나 가상의 법원·사건번호로 대체하지 않음.
4. 취소·변경·유찰·매각 결과를 변경이력으로 관리.
5. 페이지에는 최근 검증된 동기화 시점과 데이터 출처를 표시.
6. 허가된 API만 사용하고 robots/약관/호출 제한 준수.

## 데모 변환
지금의 DEMO-001~008은 실제 사건 ID가 아니며 모든 날짜·금액은 인위적으로 작성한 샘플이다.

## 후보 검토 파일의 원문 상태
기존 CSV·JSON 반입 스키마를 사용합니다. 선택 항목 `sourceStatus`에는 원문이 제공한 물건 상태를 보존합니다. 한글 별칭은 `물건상태`, `진행상태`, `상태`이며 `status`와 `pbctStatCd`도 인식합니다. 상태 미입력은 `null`이고 모의 검토에서 보류합니다. 기일은 서울 기준 검토일과 비교합니다. 동일 ID 중복은 기존 반입 검사에서 차단합니다. 파일의 출처·가격·권리 상태는 사용자가 원문에서 다시 확인합니다.

## Actions 공식 수집본

`bossauction-official-v1`은 수집 시각과 지역별 `ok`·`partial`·`error` 상태, 수신·조건 일치 건수를 포함합니다. 물건관리번호와 공매조건번호를 조합해 회차별 물건을 식별합니다. 공매 개시·마감은 초 단위까지 입력하고 한국 표준시를 명시합니다. 최저가가 총액으로 확인되지 않으면 `null`로 전달합니다.

국토부 실거래는 종료된 최근 3개월 중 정상적으로 읽은 자료에서 해제 거래를 제외합니다. 같은 법정동·유형·전용면적 구간에서 유효한 신고가 3건 이상일 때 중위값·최솟값·최댓값을 제공합니다. 온비드 건물면적과 국토부 전용면적은 화면에 구분해 표시합니다. 수집 시각이 36시간을 초과하면 최신 자료 확인 항목이 표시되고, 이미 마감된 공매는 후보에서 제외됩니다.
