# 자료 출처와 입력 버전

확인일: 2026-11-09 (Asia/Seoul). 증거 표기: [DOC] 원문 명시, [OBS] 파일 계산,
[INF] 해석, [ASM] 연구 정책, [SYN] 인위적 오류. 이후 문서에도 동일하게 적용한다.

## 확보 자료와 진위 확인 범위

- [OBS] 등록 입력은 로컬에서 확보한 `data/raw/dunnhumby_The-Complete-Journey.zip`이다.
  파일 크기·SHA-256·멤버별 CRC/체크섬/ZIP 시각은
  [source_manifest.json](../results/profile/source_manifest.json)에 고정한다.
  `python3 scripts/prepare.py`가 검증하며 ZIP 자체는 쓰기 모드로 열지 않는다.
- [DOC] 동봉 `dunnhumby - The Complete Journey User Guide.pdf`의 저작권 표기는
  2023이고, p.2는 소매업체의 빈번한 방문 가구를 대상으로 한 두 해의 거래 표현이라고 설명한다.
- [INF] 이 프로젝트의 버전 이름은 **제공 ZIP SHA-256 고정판(2023 패키징)**이다.
  ZIP 타임스탬프는 데이터 관측 연도나 공식 릴리스 번호가 아니다.
  공식 의미 버전·공식 공개 체크섬은 확인하지 못했다. 파일명만으로 공식 서버의 현행 ZIP과
  바이트가 동일하다고 인증할 수 없다. 확보한 자료의 출처와 동봉 가이드·스키마·범위를 대조했다.
- [DOC/INF] 공식 페이지는 자료를 거래의 representation으로 설명하고, 동봉 가이드는 일반화한 분류값을 안내한다.
  이 저장소의 '원본'은 **제공 ZIP과 그 안의 CSV/PDF를 변경하지 않은 입력**을 뜻한다.
  상류에서의 익명화·변환 이력, 최초 배포판과의 동일성은 확인되지 않았다.
- [ASM] R 패키지, Complete Journey 2.0, 제3자 CSV를 결합하거나 대체하지 않는다.

## 출처 목록과 사용한 주장 위치

| ID | 자료 / URL | 접근·사용 위치 | 이용 범위 |
|---|---|---|---|
| D1 | [dunnhumby Source Files](https://www.dunnhumby.com/source-files/) | 웹 접근 성공; The Complete Journey / What's inside?, What's it for? | [DOC] 가구 거래 연구용 자료의 공식 소개·범위 |
| D2 | 동봉 **The Complete Journey User guide**, ©2023 dunnhumby | ZIP 내부 경로·체크섬은 manifest; p.2 개요, p.3 거래/금액, p.4 가구/캠페인, p.5 상품/쿠폰/사용, p.6 프로모션, pp.7–9 사례 | [DOC] 가장 우선하는 필드 의미. 원본 ZIP에서 확보; 공식 진입점은 D1 |
| D3 | [Terms & Conditions](https://www.dunnhumby.com/terms-and-conditions/) | 웹 접근 성공; A.1 Copyright Information, B. Disclaimer | [DOC] 연구·개인·비상업적 열람/다운로드 조건과 권리 유보 |
| T1 | [토스플레이스 주문 - 개념 상세](https://docs.tossplace.com/reference/open-api/order/order-model.html) | 웹 접근 성공; Order, OrderLineItem, OrderState | [DOC] 주문·내역·상태를 별도로 표현하는 비교 개념 |
| T2 | [토스플레이스 Payment API](https://docs.tossplace.com/reference/open-api/payment.html) | 웹 접근 성공; Payment, PaymentState, PaymentCashDetails | [DOC] 결제·승인/취소·결제수단의 별도 개념 |

위 웹 자료의 접근일은 모두 문서 첫머리의 확인일이다. D2는 로컬 원문을 실제로 읽었고,
`python3 scripts/read_bundled_guide.py`로 `data/work/guide.txt`를 재생성할 수 있다.
이 도구는 고정 PDF용 제한적 텍스트 추출기이며 이미지 표는 포함하지 않는다.
p.3 이미지 표도 로컬 원문 이미지로 확인했다. 문서 자체 오류를 피하려고
텍스트 추출 결과만으로 모든 필드를 자동 매핑하지 않는다.

## 접근·라이선스 판단

- [OBS] 분석에는 로컬 ZIP을 사용했다. 공식 서버 ZIP의 직접 다운로드 경로와 체크섬은 확인하지 못했다.
- [DOC] D1은 연구·수업 사용을 안내한다. D3 A.1은 비상업적 연구 등에 관한 제한을 두며
  다른 권리를 유보한다. ZIP에는 별도 LICENSE/재배포 허가 파일이 없다 [OBS: manifest].
- [ASM] 현재 허용 범위는 제공 자료의 로컬 비상업적 연구, 코드·요약 산출물 준비다.
  **원본 ZIP·CSV·PDF·추출 텍스트·가구 단위 표본·DB는 Git/공개 배포에서 제외한다.**
  공개 포트폴리오에 집계 결과를 게시하는 권한까지 명시적으로 확인된 것으로 간주하지 않는다.
  게시 전에 적용되는 다운로드 약관 또는 별도 허가를 확인해야 한다. 지금은 게시하지 않는다.
- [INF] D3은 사이트 일반 약관이므로 데이터별 별도 허가의 대용으로 확정하지 않는다.
  유료 서비스 계약·다른 dunnhumby 상품 약관은 적용 근거가 없어 사용하지 않았다.

## 공식 설명과 데이터의 충돌 처리

- [DOC] D2 p.3의 `SALES_VALUE`는 소매업체가 수취하는 달러 금액이다.
  제조사 쿠폰은 소매업체에 환급되므로 고객 지출과 다를 수 있다.
- [DOC] D2 p.3의 가격 공식 이름과 할인 제외를 설명하는 예시 사이에 혼동의 여지가 있다.
  [ASM] 선반/정가 복원 실험은 보류한다. `SALES_VALUE + COUPON_DISC`는 문서 사례와 부호를
  대조하는 **고객 부담액 파생 후보 [INF]**로만 다루며 결제 승인액으로 부르지 않는다.
- [DOC] D2 p.4 인구통계 표에 거래 필드명이 반복된다. CSV에는 `classification_*`가 있다 [OBS].
  [ASM] 연령·소득·성별 등으로 역매핑하지 않고 소비자/실험 범위에서 제외한다.
- [DOC] D2 p.5 TypeA는 개인별 수신 쿠폰을 식별할 수 없다. 수신·발급·미사용률은 산출하지 않는다.
- [INF] T1/T2는 주문과 결제의 분리 필요성을 설명하는 개념 참고다.
  dunnhumby 식별자·금액을 해당 API 필드에 동일시하거나 토스플레이스 운영 데이터라고 표현하지 않는다.
