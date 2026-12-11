# 온비드 공식 API 실물건: 수동·읽기 전용 데이터 미리보기

**구현:** 공식 [부동산 물건목록 API](https://www.data.go.kr/data/15157207/openapi.do) 서비스의 `getRlstCltrList2`를 사용해 최대 2페이지 x 10건을 조회하고, **기존 파일을 덮어쓰지 않는** 별도 JSON으로 저장합니다. 인증키는 `ONBID_SERVICE_KEY` 환경변수에서만 읽습니다.

**중요:** 이 코드는 API 호출/실물건 응답/건축물·실거래가 매칭을 아직 검증하지 않았습니다. 상품명·최저가 등 필드는 응답 샘플을 확보한 후 재확인해야 합니다. 공개 Pages DB에 자동 반영하지 않습니다.

## 오프라인 테스트
```bash
cd api-integration/onbid-preview
python -m unittest -v
python onbid_preview.py --fixture fixture.sample.json --output /tmp/onbid-preview-test.json
```

## 수동 실시간 조회 (기본 실행 아님)
GitHub Secret으로 등록한 `ONBID_SERVICE_KEY`를 승인된 로컬 프로세스 또는 별도의 비공개 수동 Actions Job에서 환경변수로 주입:
```bash
python onbid_preview.py --pages 1 --page-size 5 --property-code 0007 --private-sale N --output /tmp/onbid-preview-unique.json
```
서비스키를 명령행/URL/로그/PR에 기재하지 마세요. 수집 시 0건이 나왔다고 전국 물건이 없다고 단정하지 않습니다.

## 제한과 다음 단계
- 목록 API는 입찰 중/예정 물건만 제공하며 법원경매/과거 결과는 별도 데이터입니다.
- 서류/등기/임대차/점유/세금/매각조건을 대조하기 전 자동 입찰·낙찰 추천하지 않습니다.
- 표의 할인율은 감정가 대비 최저가의 산술 값이지 매수 신호가 아닙니다.
- 동일 물건의 변경 감시에는 원문 수정시각/해시/상태 변화를 별도 DB에 누적하고 재검증합니다.
- 향후 `bossauction-lab/docs/DATA_CONTRACT.md` 기준으로 변환하여 별도 검증된 JSON을 통해 기존 UI로 연결합니다.
- 1일 기본 요청 예산은 사용자 기존 설계의 100회를 초과하지 않으며 반복/자동 재시도는 허용하지 않습니다.
