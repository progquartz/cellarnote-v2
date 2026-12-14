# 한국 주류 픽업(스마트오더) 통합 DB 아키텍처 설계

> 브랜치: `feat/dailyshot-pickup-db`  
> 작성일: 2026-12-14  
> 목표: **데일리샷 전체 공개 카탈로그(약 37,535건)**를 안정적으로 수집·정규화하여 CellarNote에 통합하고, 향후 **키햐(Kihya) · 와인나라(Winenara)** 등 국내 픽업 서비스를 동일한 파이프라인으로 확장할 수 있는 구조를 설계한다.

---

## 1. 데일리샷 공개 API 조사 결과

실제 단건 프로브를 통해 확인된 공개 엔드포인트와 응답 특성:

- **목록 엔드포인트**: `GET https://api.dailyshot.co/items/?page={N}&page_size=100`
  - 인증 없이 표준 JSON 반환 (`count`, `next`, `previous`, `results`)
  - 전체 규모: **37,535건** (`page_size=100` 기준 약 **376페이지**)
- **핵심 응답 필드**:
  - 식별/그룹: `id`, `top_product_id`, `top_product_name`, `name`, `en_name`, `seller_id`
  - 분류: `category`, `subcategory`, `category_id`, `subcategory_id`, `tags`
  - 가격/할인: `price`, `discount_percent`, `benefit_price`, `price_usd`, `net_price_usd`
  - 평점/인기: `vivino_score`, `review_rate`, `review_count`, `sales_count`
  - 유통/재고: `service_type`, `expose_service`, `status` (`0`=판매중, `1`=품절, `2`=예약/특가), `stock`
  - 미디어/스펙: `thumbnail_image`, `thumbnail_display_volume`

### `service_type` 분류 (수집 후 전수 검증 예정)
| `service_type` | 확인된 샘플 특성 | 웹 노출 정책 |
| :---: | :--- | :--- |
| `1`, `7`, `10` | 국내 스마트오더 픽업 (와인·위스키·맥주 등) | **기본 포함 (국내 픽업)** |
| `3` | 국내 전통주/우리술 (택배·픽업) | **기본 포함 (전통주)** |
| `6` | 해외/일본 직구·특수 유통 (사케·한정 위스키 등) | **포함 (직구 배지 표기, 필터 토글 제공)** |
| `0` | 내부 테스트/도매 등 (`설명회 테스트...`) | **제외** |
| `price_usd > 0` | 면세점 전용 상품 | **별도 태그 (`면세`) 또는 기본 제외 옵션** |

---

## 2. 데이터베이스(SQLite) 및 동일 상품 통합(Canonical) 설계

기존 `data/stock.sqlite`에 **원본 수집 테이블(`dailyshot_items`)**, **다중 채널 오퍼 테이블(`pickup_offers`)**, 그리고 **동일 상품 통합 매핑 테이블(`canonical_products`, `product_offer_links`)**을 둡니다.

### 2-1. `dailyshot_items` (데일리샷 원본 스냅샷)
```sql
CREATE TABLE IF NOT EXISTS dailyshot_items (
    id INTEGER PRIMARY KEY,
    top_product_id INTEGER,
    top_product_name TEXT,
    name TEXT NOT NULL,
    en_name TEXT,
    category TEXT,
    subcategory TEXT,
    service_type INTEGER,
    expose_service INTEGER,
    status INTEGER,
    stock INTEGER,
    price INTEGER,
    benefit_price INTEGER,
    discount_percent INTEGER,
    price_usd REAL,
    vivino_score REAL,
    review_rate REAL,
    review_count INTEGER,
    sales_count INTEGER,
    volume_text TEXT,
    thumbnail_image TEXT,
    tags_json TEXT,
    raw_json TEXT,
    updated_at TEXT NOT NULL
);

CREATE INDEX IF NOT EXISTS idx_ds_top_product ON dailyshot_items(top_product_id);
CREATE INDEX IF NOT EXISTS idx_ds_category ON dailyshot_items(category, subcategory);
CREATE INDEX IF NOT EXISTS idx_ds_status_price ON dailyshot_items(status, price);
```

### 2-2. `pickup_offers` & `product_offer_links` (다중 채널 통합 & 동일 상품 판별)
```sql
CREATE TABLE IF NOT EXISTS pickup_offers (
    offer_id TEXT PRIMARY KEY,        -- 'bb-official-1001016300', 'bb-jamsil-643693', 'ds-470756', 'kihya-...'
    source TEXT NOT NULL,             -- 'bottlebunker' | 'jamsil' | 'dailyshot' | 'kihya' | 'winenara'
    source_label TEXT NOT NULL,       -- '보틀벙커' | '보틀벙커 잠실' | '데일리샷 픽업' | '전통주 택배' 등
    name TEXT NOT NULL,
    en_name TEXT,
    category TEXT NOT NULL,           -- 'wine' | 'whisky' | 'spirits' | 'sake' | 'beer' | 'etc'
    kind TEXT,
    pickup_type TEXT NOT NULL,        -- 'pickup' | 'delivery' | 'overseas' | 'dutyfree'
    price INTEGER NOT NULL,
    base_price INTEGER,
    discount_pct INTEGER,
    stock_status TEXT NOT NULL,       -- 'in' | 'out' | 'unknown'
    rating REAL,
    rating_count INTEGER,
    rating_source TEXT,               -- 'Vivino' | '데일리샷'
    volume_ml INTEGER,
    age_years INTEGER,                -- 위스키 숙성 연수 (12, 15, 18 등 / NAS는 NULL)
    img TEXT,
    url TEXT,
    updated_at TEXT NOT NULL
);

CREATE TABLE IF NOT EXISTS product_offer_links (
    offer_id TEXT PRIMARY KEY,
    canonical_id TEXT NOT NULL,       -- 통합 상품 대표 ID (예: 보틀벙커 기존 ID 유지 또는 'ds-{top_product_id}')
    match_method TEXT NOT NULL,       -- 'exact_link' | 'normalized_name' | 'en_name' | 'singleton'
    match_score REAL NOT NULL,
    updated_at TEXT NOT NULL
);

CREATE INDEX IF NOT EXISTS idx_links_canonical ON product_offer_links(canonical_id);
```

### 2-3. 동일 상품 판별(Entity Resolution) 규칙
같은 와인/위스키를 1개의 통합 상품으로 묶되 **오매칭을 원천 차단**하기 위한 3단계 가드:
1. **1차 확정 매칭 (100% 신뢰)**:
   - 기존 `liquor_rating.ds_top_id`로 이미 연결된 보틀벙커 ↔ 데일리샷 페어
   - 데일리샷 내부 동일 `top_product_id` 그룹 (지점/판매자별 최저가 1건 대표 추출)
2. **2차 엄격한 속성 가드 (불일치 시 무조건 분리)**:
   - `category` 불일치 (`wine` ≠ `whisky` ≠ `spirits` ≠ `sake`)
   - 와인 세부 주종 불일치 (`레드` ≠ `화이트` ≠ `로제` ≠ `스파클링`)
   - 위스키 숙성 연수 불일치 (`12년` ≠ `15년` ≠ `18년` ≠ `NAS`)
   - 용량 불일치 (`375ml` ≠ `700ml/750ml` ≠ `1500ml`, 미니어처 분리)
   - 패키지/전용잔/선물세트 여부 구분 (단품끼리 우선 매칭)
3. **3차 정규화 이름·영문명 토큰 유사도 매칭**:
   - 노이즈 제거(`[특가]`, `EA`, 용량/도수, 괄호 설명) 후 한글명 + 영문명 토큰 자카드/포함 유사도 임계치(`>= 0.86`) 통과 시 동일 `canonical_id`로 통합.
   - 기존 보틀벙커 상품 ID(`official-...`, `liquor-...`)를 `canonical_id`로 우선 보존하여 **기존 사용자의 시음 기록·찜 목록과 100% 호환** 유지.

---

## 3. 수집 파이프라인 설계 (`scripts/`)

### 3-1. 수집 스크립트 구조
```text
scripts/
├── collectors/
│   ├── __init__.py
│   ├── dailyshot.py        # 1차: 데일리샷 376페이지 전체 수집 (체크포인트·재시도·정중한 rate limit)
│   ├── kihya.py            # 2차: 키햐 공개 카탈로그 수집 (확장 슬롯)
│   └── winenara.py         # 3차: 와인나라 공개 카탈로그 수집 (확장 슬롯)
└── build_pickup_catalog.py # 동일 상품 매칭 + 최저가/채널 오퍼(최대 3개) 병합 -> dist/ 번들 빌드
```

### 3-2. 안정적 수집 정책 (Rate Limit & Resumability)
- `page_size=100`, 동시성 최대 **3~4 워커**, 요청 간 **0.25~0.4초 지터(jitter)** 적용 → 약 1~2분 내 전체 37,535건 수집 완료.
- 페이지 단위 트랜잭션 커밋 + `--resume` 옵션 지원으로 중간에 끊겨도 이어받기 가능.
- `429 / 5xx` 응답 시 지수 백오프(exponential backoff) 적용.

### 3-3. 웹 번들 경량화 및 통합 오퍼 포맷
- 각 통합 상품은 `offers` 배열을 **가격 오름차순(재고 있음 우선, 동가격 시 공식 채널 우선)**으로 정렬해 보유합니다:
  ```js
  // 통합 상품 예시 (dist/offers.js 또는 카탈로그 내장)
  // [sourceLabel, price, basePrice, stockStatus, url, pickupType]
  window.OFFERS = {
    "official-1000575440": [
      ["데일리샷 픽업", 109000, 125000, "in", "https://dailyshot.co/m/item/3190?item=133729", "pickup"],
      ["보틀벙커",      115000, 115000, "in", "https://www.bottlebunker.co.kr/product?item_cd=1000575440", "pickup"],
      ["키햐 픽업",     119000, 129000, "in", "https://kihya.com/...", "pickup"]
    ]
  };
  ```
- 상품의 대표 가격(`w.price`)은 **유효 최저가**로 자동 계산되며, 가성비(Z-Score)와 예산 구간 필터도 이 최저가 기준으로 동작합니다.

---

## 4. 프론트엔드(`dist/`) 통합 UX 설계

### 4-1. 기본 탭 및 채널 필터 개편
- 동일 상품이 1개의 통합 카드로 합쳐지므로, 상단 탭은 **채널 필터** 역할로 단순화합니다:
  - **`전체 통합`** (기본 — 모든 채널 통합 + 최저가 기준 정렬)
  - **`보틀벙커`** (보틀벙커 취급 상품만)
  - **`잠실점`** (잠실점 등재 상품만)
  - **`데일리샷`** (데일리샷 픽업/전통주 취급 상품만)

### 4-2. 가격 표기 개편 (최저가 + 줄 단위 가격 순위 최대 3개)
- **카탈로그 카드**:
  - 2곳 이상 채널이 매칭된 상품은 `최저 24,900원` + 미세 배지(`2곳 비교` / `3곳 비교`)로 깔끔하게 표시.
  - 단일 채널 상품은 기존 가격 + 출처 표기(`데일리샷` 등).
- **상품 상세 모달 (설명 영역)**:
  - 상단에 **대표 최저가**를 크게 강조 표기 (`최저가 24,900원`).
  - 바로 아래에 **가격 오름차순(예: `B → C → A`)으로 최대 3개 채널을 작게 1줄씩** 표시:
    ```text
    최저가  24,900원
    ─────────────────────────────────────────
    1  데일리샷 픽업     24,900원  · 재고 있음  ↗
    2  키햐 픽업         26,500원  · 재고 있음  ↗
    3  보틀벙커 잠실     28,000원  · 재고 있음  ↗
    ```
  - 1위(최저가) 행에는 은은한 `최저` 칩 강조, 각 행 클릭 시 해당 구매/픽업 페이지로 바로 이동.
  - 매칭 채널이 4개 이상인 경우 하단에 `판매처 N곳 더보기` 토글 제공.

---

## 5. 단계별 구현 로드맵

| 단계 | 작업 내용 | 산출물 |
| :---: | :--- | :--- |
| **Phase 1** | 데일리샷 전체 수집기 구현 및 1차 전수 수집 (`data/stock.sqlite`) + `service_type` 전수 분석 | `scripts/collectors/dailyshot.py` |
| **Phase 2** | 동일 상품 매칭 엔진(Entity Resolution) + `dist/dailyshot_catalog.js` & `dist/offers.js` 빌더 구현 | `scripts/build_pickup_catalog.py` |
| **Phase 3** | `dist/app.js` · `dist/theme-porcelain.css` 통합 카탈로그, 최저가 표기, 상세 모달 3줄 가격 순위 UI 구현 및 E2E 검증 | `dist/app.js`, `dist/theme-porcelain.css` |
| **Phase 4** | GitHub Actions 자동 갱신 연동 및 2차 픽업 소스(키햐 · 와인나라) 확장 | `.github/workflows/refresh-stock.yml`, `scripts/collectors/kihya.py` |
