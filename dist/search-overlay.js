/**
 * Dedicated Naver-style Search Overlay with:
 * - Real-time autocomplete (products, food pairings, drink kinds)
 * - Recent search history (with individual × delete & clear all)
 * - 3 empty-state recommendation hubs:
 *     a. 음식 따라 추천 (8 major -> 32+ sub pairings, soft-boost scoring)
 *     b. 먹고 싶은 술 종류 기반 추천 (8 major -> sub kinds, soft-boost scoring)
 *     c. 내가 좋아할만한 술 추천 (personal taste profile / quick mood)
 */

const esc = x => String(x ?? '').replace(/[&<>"']/g, c => ({ '&': '&amp;', '<': '&lt;', '>': '&gt;', '"': '&quot;', "'": '&#39;' }[c]));

const RECENT_SEARCH_KEY = 'cellarnote-recent-searches-v1';
const RECENT_SEARCH_MAX = 8;

export const FOOD_TREE = [
  {
    id: 'meat',
    label: '고기 · 구이',
    icon: '🥩',
    subs: [
      { id: 'steak', label: '소고기 · 스테이크', icon: '🥩', desc: '묵직한 레드 · 버번 · 셰리 싱글몰트',
        kinds: ['레드와인', '싱글몰트위스키', '버번위스키'],
        keywords: ['스테이크', '소고기', '비프', '한우', '육류', '바비큐', '그릴'],
        taste: { 바디: [4, 5], 타닌: [3, 5], '오크·바디': [4, 5] } },
      { id: 'pork', label: '삼겹살 · 돼지구이', icon: '🥓', desc: '상큼한 화이트 · 소주 · 라거 · 레드',
        kinds: ['레드와인', '화이트와인', '증류주', '라거', '스파클링와인'],
        keywords: ['돼지', '삼겹', '바비큐', '구이', '육류'],
        taste: { 산도: [3, 5], '탄산·청량': [4, 5], 깔끔함: [4, 5] } },
      { id: 'lamb', label: '양고기 · 갈비', icon: '🍖', desc: '쉬라즈 · 까베르네 · 피트 위스키',
        kinds: ['레드와인', '싱글몰트위스키'],
        keywords: ['양고기', '램', '갈비', '육류', '스테이크', '향신료'],
        taste: { 바디: [4, 5], 타닌: [4, 5], 스파이시: [3, 5] } },
      { id: 'chicken', label: '치킨 · 닭요리', icon: '🍗', desc: '스파클링 · 라거 · IPA · 소비뇽 블랑',
        kinds: ['스파클링와인', '라거', '에일', '화이트와인', '로제와인'],
        keywords: ['치킨', '닭', '가금류', '튀김'],
        taste: { 산도: [4, 5], '탄산·청량': [4, 5], '홉·향': [3, 5] } },
      { id: 'charcuterie', label: '샤퀴테리 · 하몽', icon: '🧀', desc: '피노누아 · 리오하 · 스파클링 · 진',
        kinds: ['레드와인', '스파클링와인', '로제와인', '주정강화와인', '진'],
        keywords: ['하몽', '샤퀴테리', '살라미', '햄', '치즈'],
        taste: { 산도: [3, 5], 바디: [2, 4] } },
    ],
  },
  {
    id: 'japanese',
    label: '일식 · 회',
    icon: '🍣',
    subs: [
      { id: 'sashimi', label: '사시미 · 초밥', icon: '🍣', desc: '사케 · 샤블리/화이트 · 샴페인 · 증류식 소주',
        kinds: ['일본술', '화이트와인', '스파클링와인', '증류주', '약주'],
        keywords: ['회', '사시미', '스시', '초밥', '해산물', '생선'],
        taste: { 산도: [4, 5], 당도: [1, 2], 깔끔함: [4, 5], 향화려함: [3, 5] } },
      { id: 'yakitori', label: '야키토리 · 꼬치', icon: '🍢', desc: '하이볼용 위스키 · 사케 · 피노누아 · 에일',
        kinds: ['블렌디드위스키', '일본위스키', '일본술', '에일', '레드와인'],
        keywords: ['야키토리', '꼬치', '구이', '닭', '가금류'],
        taste: { 바디: [2, 4], 감칠맛: [3, 5] } },
      { id: 'tempura', label: '튀김 · 덴푸라', icon: '🍤', desc: '스파클링 · 드라이 화이트 · 라거 · 진',
        kinds: ['스파클링와인', '화이트와인', '라거', '진', '일본술'],
        keywords: ['튀김', '덴푸라', '해산물', '치킨'],
        taste: { 산도: [4, 5], '탄산·청량': [4, 5], 드라이: [4, 5] } },
      { id: 'nabe', label: '나베 · 전골', icon: '🍲', desc: '감칠맛 준마이 사케 · 약주 · 부드러운 화이트',
        kinds: ['일본술', '약주', '청주', '화이트와인', '증류주'],
        keywords: ['나베', '전골', '국물', '해산물', '일식'],
        taste: { 감칠맛: [3, 5], 바디: [2, 4] } },
    ],
  },
  {
    id: 'korean',
    label: '한식 · 안주',
    icon: '🥘',
    subs: [
      { id: 'jeon', label: '전 · 부침개', icon: '🥞', desc: '막걸리 · 약주 · 드라이 스파클링',
        kinds: ['발효주', '약주', '청주', '스파클링와인', '화이트와인'],
        keywords: ['전', '부침', '튀김', '한식'],
        taste: { '곡물·누룩': [3, 5], 산미: [3, 5], 산도: [4, 5] } },
      { id: 'bossam', label: '보쌈 · 수육', icon: '🍖', desc: '증류식 소주 · 막걸리 · 피노누아 · 로제',
        kinds: ['증류주', '발효주', '약주', '레드와인', '로제와인'],
        keywords: ['보쌈', '수육', '돼지', '한식'],
        taste: { 깔끔함: [3, 5], 산도: [3, 5] } },
      { id: 'spicy_kr', label: '매콤한 볶음 · 찜', icon: '🌶️', desc: '달콤한 리슬링 · 모스카토 · 막걸리 · 라거',
        kinds: ['화이트와인', '발효주', '라거', '로제와인', '스파클링와인'],
        keywords: ['매운', '한식', '아시안', '스파이시', '돼지'],
        taste: { 당도: [2, 5], 산도: [3, 5], 단맛: [3, 5] } },
      { id: 'bulgogi', label: '불고기 · 갈비찜', icon: '🥘', desc: '부드러운 메를로 · 말벡 · 오크 소주 · 버번',
        kinds: ['레드와인', '증류주', '버번위스키', '약주'],
        keywords: ['불고기', '갈비', '소고기', '한식', '육류'],
        taste: { 바디: [3, 5], 당도: [1, 3] } },
    ],
  },
  {
    id: 'chinese',
    label: '중식 · 아시안',
    icon: '🥟',
    subs: [
      { id: 'mala', label: '마라 · 사천요리', icon: '🌶️', desc: '백주(고량주) · 오프드라이 화이트 · IPA · 라거',
        kinds: ['중국술', '화이트와인', '에일', '라거', '스파클링와인'],
        keywords: ['중식', '마라', '아시안', '향신료', '매운'],
        taste: { 향화려함: [4, 5], 당도: [2, 4], '홉·향': [3, 5] } },
      { id: 'tangsuyuk', label: '탕수육 · 깐풍기', icon: '🍗', desc: '연태고량주 · 스파클링 · 라거 · 리슬링',
        kinds: ['중국술', '스파클링와인', '라거', '화이트와인'],
        keywords: ['중식', '튀김', '돼지', '치킨', '아시안'],
        taste: { 산도: [4, 5], '탄산·청량': [4, 5] } },
      { id: 'lamb_skewer', label: '양꼬치 · 향신료', icon: '🍢', desc: '중국술(백주) · 라거 · 쉬라즈 · 스파이시 럼',
        kinds: ['중국술', '라거', '레드와인', '에일'],
        keywords: ['양고기', '중식', '향신료', '구이'],
        taste: { 스파이시: [3, 5], '탄산·청량': [4, 5], 바디: [3, 5] } },
      { id: 'asian', label: '태국 · 베트남 요리', icon: '🍜', desc: '소비뇽 블랑 · 리슬링 · 로제 · 라거 · 진',
        kinds: ['화이트와인', '로제와인', '라거', '진'],
        keywords: ['아시안', '태국', '베트남', '해산물', '향신료'],
        taste: { 산도: [4, 5], 시트러스: [4, 5] } },
    ],
  },
  {
    id: 'cheese',
    label: '치즈 · 파스타',
    icon: '🧀',
    subs: [
      { id: 'soft_cheese', label: '브리 · 까망베르', icon: '🧀', desc: '샤르도네 · 샴페인 · 피노누아',
        kinds: ['화이트와인', '스파클링와인', '레드와인'],
        keywords: ['치즈', '브리', '크림'],
        taste: { 산도: [3, 5], 바디: [2, 4] } },
      { id: 'hard_cheese', label: '숙성 치즈 · 파르미지아노', icon: '🧀', desc: '바롤로 · 까베르네 · 싱글몰트 · 꼬냑',
        kinds: ['레드와인', '싱글몰트위스키', '브랜디', '주정강화와인'],
        keywords: ['치즈', '숙성', '견과'],
        taste: { 바디: [4, 5], 여운: [4, 5], 타닌: [3, 5] } },
      { id: 'blue_cheese', label: '블루치즈 · 고르곤졸라', icon: '🧀', desc: '포트와인 · 소테른/디저트 · 셰리 위스키 · 꼬냑',
        kinds: ['주정강화와인', '디저트와인', '싱글몰트위스키', '브랜디'],
        keywords: ['블루치즈', '치즈', '디저트', '꿀'],
        taste: { 당도: [4, 5], 단맛: [4, 5], 바디: [4, 5] } },
      { id: 'tomato_pasta', label: '토마토 파스타 · 피자', icon: '🍕', desc: '산지오베제/이탈리아 레드 · 로제 · 라거',
        kinds: ['레드와인', '로제와인', '스파클링와인', '라거'],
        keywords: ['파스타', '피자', '토마토', '이탈리'],
        taste: { 산도: [4, 5], 바디: [3, 4] } },
      { id: 'cream_pasta', label: '크림 · 오일 파스타', icon: '🍝', desc: '오크 샤르도네 · 피노그리지오 · 스파클링',
        kinds: ['화이트와인', '스파클링와인'],
        keywords: ['파스타', '크림', '리조또', '해산물'],
        taste: { 산도: [3, 5], 바디: [3, 4], 당도: [1, 2] } },
    ],
  },
  {
    id: 'seafood',
    label: '해산물',
    icon: '🦐',
    subs: [
      { id: 'oyster', label: '생굴 · 조개 · 갑각류', icon: '🦪', desc: '샤블리 · 소비뇽 블랑 · 샴페인 · 진',
        kinds: ['화이트와인', '스파클링와인', '일본술', '진'],
        keywords: ['굴', '조개', '해산물', '새우', '갑각류'],
        taste: { 산도: [4, 5], 당도: [1, 2], 드라이: [4, 5] } },
      { id: 'salmon', label: '연어 · 참치', icon: '🐟', desc: '피노누아 · 로제 · 샤르도네 · 사케 · 보드카',
        kinds: ['화이트와인', '로제와인', '레드와인', '일본술', '보드카'],
        keywords: ['연어', '참치', '생선', '해산물'],
        taste: { 산도: [3, 5], 바디: [2, 3], 깔끔함: [4, 5] } },
      { id: 'grilled_fish', label: '구운 생선 · 해물찜', icon: '🐟', desc: '바디감 있는 화이트 · 준마이 · 증류식 소주',
        kinds: ['화이트와인', '일본술', '증류주', '약주'],
        keywords: ['생선', '해산물', '구이'],
        taste: { 산도: [3, 5], 바디: [3, 4] } },
    ],
  },
  {
    id: 'snack',
    label: '과자 · 스낵',
    icon: '🥨',
    subs: [
      { id: 'chips', label: '감자칩 · 나초 · 프레첼', icon: '🥨', desc: '스파클링 · 라거 · 하이볼 · 데킬라',
        kinds: ['스파클링와인', '라거', '에일', '데킬라', '하이볼'],
        keywords: ['스낵', '타파스', '튀김', '피자'],
        taste: { '탄산·청량': [4, 5], 산도: [4, 5], 시트러스: [3, 5] } },
      { id: 'nuts', label: '견과류 · 올리브', icon: '🥜', desc: '위스키 · 브랜디 · 진 · 드라이 화이트',
        kinds: ['싱글몰트위스키', '블렌디드위스키', '버번위스키', '브랜디', '진', '주정강화와인'],
        keywords: ['견과', '올리브', '치즈', '아몬드'],
        taste: { '오크·바디': [3, 5], 여운: [4, 5] } },
      { id: 'jerky', label: '육포 · 건어물', icon: '🦑', desc: '버번 · 블렌디드 위스키 · 라거 · 증류식 소주',
        kinds: ['버번위스키', '블렌디드위스키', '라거', '증류주'],
        keywords: ['육포', '건어물', '안주', '바비큐'],
        taste: { 스파이시: [3, 5], '탄산·청량': [4, 5] } },
    ],
  },
  {
    id: 'dessert',
    label: '과일 · 디저트',
    icon: '🍰',
    subs: [
      { id: 'chocolate', label: '다크 초콜릿', icon: '🍫', desc: '셰리 싱글몰트 · 포트와인 · 다크 럼 · 꼬냑 · 스타우트',
        kinds: ['싱글몰트위스키', '주정강화와인', '럼', '브랜디', '에일'],
        keywords: ['초콜릿', '디저트', '카카오', '커피'],
        taste: { 바디: [4, 5], 단맛: [3, 5], '오크·바디': [4, 5], '오크·숙성': [4, 5] } },
      { id: 'cake', label: '케이크 · 타르트', icon: '🍰', desc: '모스카토 · 디저트와인 · 크림/커피 리큐르 · 로제',
        kinds: ['디저트와인', '스파클링와인', '리큐르', '로제와인', '주정강화와인'],
        keywords: ['디저트', '케이크', '과일', '크림'],
        taste: { 당도: [4, 5], '크림·디저트': [3, 5] } },
      { id: 'fruit', label: '생과일 · 베리', icon: '🍓', desc: '스파클링 · 모스카토 · 화이트 · 과일 리큐르 · 사이더',
        kinds: ['스파클링와인', '화이트와인', '로제와인', '리큐르', '사이더'],
        keywords: ['과일', '디저트', '샐러드'],
        taste: { 당도: [3, 5], '과일·꽃': [4, 5] } },
    ],
  },
];

export const DRINK_TREE = [
  {
    id: 'wine',
    label: '와인',
    icon: '🍷',
    category: 'wine',
    subs: [
      { kind: '레드와인', label: '레드와인', icon: '🍷', desc: '풍부한 타닌과 과실미' },
      { kind: '화이트와인', label: '화이트와인', icon: '🥂', desc: '산뜻한 산미와 시트러스' },
      { kind: '스파클링와인', label: '스파클링 · 샴페인', icon: '🍾', desc: '청량한 버블과 브리오슈' },
      { kind: '로제와인', label: '로제와인', icon: '🌸', desc: '화사한 베리와 가벼운 바디' },
      { kind: '내츄럴와인', label: '내츄럴와인', icon: '🌿', desc: '자연 발효의 개성 있는 풍미' },
      { kind: '주정강화와인', label: '포트 · 셰리', icon: '🏺', desc: '농밀한 건과일과 깊은 여운' },
      { kind: '디저트와인', label: '디저트와인', icon: '🍯', desc: '꿀·복숭아처럼 달콤한 한 잔' },
      { kind: '논알콜와인', label: '논알콜와인', icon: '🍇', desc: '부담 없이 즐기는 무알콜' },
    ],
  },
  {
    id: 'whisky',
    label: '위스키',
    icon: '🥃',
    category: 'whisky',
    subs: [
      { kind: '싱글몰트위스키', label: '싱글몰트', icon: '🥃', desc: '증류소 고유의 몰트·셰리·피트' },
      { kind: '블렌디드위스키', label: '블렌디드', icon: '🧊', desc: '부드러운 밸런스와 하이볼' },
      { kind: '버번위스키', label: '버번 · 라이', icon: '🌽', desc: '바닐라·카라멜·오크 스파이스' },
      { kind: '일본위스키', label: '재패니즈 위스키', icon: '🗾', desc: '섬세하고 우아한 밸런스' },
    ],
  },
  {
    id: 'gin_vodka',
    label: '진 · 보드카',
    icon: '🍸',
    category: 'spirits',
    subs: [
      { kind: '진', label: '진 (Gin)', icon: '🌿', desc: '주니퍼·시트러스 보태니컬' },
      { kind: '보드카', label: '보드카 (Vodka)', icon: '❄️', desc: '잡미 없이 깔끔·크리미한 순수함' },
    ],
  },
  {
    id: 'rum_tequila',
    label: '럼 · 데킬라',
    icon: '🏝️',
    category: 'spirits',
    subs: [
      { kind: '럼', label: '럼 (Rum)', icon: '🥥', desc: '사탕수수·당밀·열대과일·바닐라' },
      { kind: '데킬라', label: '데킬라', icon: '🌵', desc: '100% 블루 아가베와 라임' },
      { kind: '메즈칼', label: '메즈칼', icon: '🔥', desc: '화덕에 구운 스모키 아가베' },
    ],
  },
  {
    id: 'brandy_liqueur',
    label: '브랜디 · 리큐르',
    icon: '🍹',
    category: 'spirits',
    subs: [
      { kind: '브랜디', label: '브랜디 · 꼬냑', icon: '🍇', desc: '우아한 건과일과 란시오 여운' },
      { kind: '리큐르', label: '리큐르', icon: '🍊', desc: '과일·허브·크림·커피 홈텐딩' },
      { kind: '버무스', label: '버무스 · 식전주', icon: '🫒', desc: '허브·비터 아페리티프' },
      { kind: '하이볼', label: '하이볼 · RTD', icon: '🍋', desc: '바로 따서 마시는 청량감' },
    ],
  },
  {
    id: 'sake_baijiu',
    label: '사케 · 중국술',
    icon: '🍶',
    category: 'sake',
    subs: [
      { kind: '일본술', label: '사케 (일본술)', icon: '🍶', desc: '화려한 긴죠향과 깔끔한 키레' },
      { kind: '중국술', label: '백주 · 고량주', icon: '🐉', desc: '파인애플·곡물의 진한 여운' },
    ],
  },
  {
    id: 'beer',
    label: '맥주 · 사이더',
    icon: '🍺',
    category: 'beer',
    subs: [
      { kind: '라거', label: '라거 · 필스너', icon: '🍺', desc: '시원한 탄산과 깔끔한 목넘김' },
      { kind: '에일', label: 'IPA · 에일 · 스타우트', icon: '🌾', desc: '화사한 홉향부터 진한 흑맥주' },
      { kind: '사워', label: '사워 · 프루트', icon: '🍒', desc: '상큼·짜릿한 과일 산미' },
      { kind: '사이더', label: '사이더', icon: '🍏', desc: '사과 발효의 상쾌한 청량감' },
    ],
  },
  {
    id: 'korean',
    label: '전통주 · 우리술',
    icon: '🏺',
    category: 'beer',
    subs: [
      { kind: '증류주', label: '증류식 소주', icon: '🥃', desc: '깔끔한 쌀 증류 · 오크 숙성' },
      { kind: '발효주', label: '막걸리 · 탁주', icon: '🥣', desc: '구수한 누룩과 부드러운 바디' },
      { kind: '약주', label: '약주 · 청주', icon: '🍶', desc: '맑고 은은한 곡물 감칠맛' },
      { kind: '미드', label: '미드 (벌꿀술)', icon: '🍯', desc: '천연 벌꿀의 화사한 달콤함' },
    ],
  },
];

export const FAVORITE_AROMAS = [
  { id: 'citrus', label: '상큼 시트러스', icon: '🍋', sub: '레몬 · 라임 · 자몽 · 유자',
    match: ['레몬', '라임', '자몽', '오렌지', '유자', '시트러스', '레몬·라임', '라임·시트러스', '자몽·시트러스', '유자·감귤', '오렌지필'] },
  { id: 'stone_fruit', label: '복숭아 · 살구', icon: '🍑', sub: '달큰하고 부드러운 핵과향',
    match: ['복숭아', '살구', '살구·복숭아', '복숭아·자두'] },
  { id: 'orchard', label: '사과 · 배', icon: '🍏', sub: '청량한 과수원 과실향',
    match: ['사과', '청사과', '배', '사과·배', '배·사과', '청포도', '포도·머스캣', '참외·멜론', '멜론'] },
  { id: 'red_berry', label: '딸기 · 체리', icon: '🍓', sub: '화사한 붉은 베리향',
    match: ['딸기', '체리', '라즈베리', '딸기·라즈베리', '베리·라즈베리', '베리·체리', '석류·크랜베리'] },
  { id: 'dark_berry', label: '블랙베리 · 자두', icon: '🫐', sub: '진하고 농축된 검은 과실',
    match: ['블랙베리', '자두', '자두·프룬', '카시스·베리', '카시스·블루베리', '베리·복분자', '건포도·셰리', '건포도·건과일', '잼', '포도'] },
  { id: 'tropical', label: '열대과일', icon: '🍍', sub: '파인애플 · 망고 · 코코넛',
    match: ['파인애플', '망고', '바나나', '코코넛', '망고·열대과일', '파인애플·망고', '파인애플·열대', '리치·패션프루트'] },
  { id: 'floral', label: '꽃 · 플로럴', icon: '🌸', sub: '흰 꽃 · 장미 · 엘더플라워',
    match: ['흰 꽃', '장미', '아카시아', '엘더플라워', '라벤더', '바이올렛', '바이올렛·제비꽃', '꽃·헤더', '꽃·플로럴', '엘더플라워·꽃', '장미·라벤더', '국화·흰 꽃'] },
  { id: 'herb', label: '허브 · 주니퍼', icon: '🌿', sub: '민트 · 솔잎 · 보태니컬',
    match: ['허브', '주니퍼', '민트', '로즈마리', '솔잎·유칼립투스', '솔잎·허브', '민트·허브', '허브·민트', '바질·타임', '오이', '풀', '약초·비터', '녹차·홍차', '녹차·산초', '구운 아가베'] },
  { id: 'vanilla', label: '바닐라 · 크림', icon: '🍦', sub: '부드럽고 크리미한 달콤함',
    match: ['바닐라', '우유', '크림·우유', '크림·치즈', '요거트', '요거트·유산균', '감자·크리미', '오크·바닐라'] },
  { id: 'honey', label: '꿀 · 카라멜', icon: '🍯', sub: '달콤한 꿀 · 토피 · 흑설탕',
    match: ['꿀', '카라멜', '카라멜·토피', '카라멜·꿀', '꿀·아몬드', '흑설탕', '사탕수수·당밀'] },
  { id: 'oak', label: '오크 · 우디', icon: '🪵', sub: '숙성된 오크통 · 나무향',
    match: ['오크', '토스트 오크', '오크·나무', '오크·바닐라', '오크·스파이스', '나무', '삼나무(다루)'] },
  { id: 'choco', label: '초콜릿 · 커피', icon: '🍫', sub: '진한 카카오 · 에스프레소',
    match: ['초콜릿', '초콜릿·카카오', '초콜릿·커피', '커피', '커피·에스프레소'] },
  { id: 'nutty', label: '견과 · 곡물', icon: '🥜', sub: '아몬드 · 몰트 · 쌀 · 브리오슈',
    match: ['아몬드', '견과류', '아몬드·견과류', '아몬드·헤이즐넛', '견과류·밤', '빵', '빵·비스킷', '몰트·곡물', '밀·곡물', '호밀·빵', '갓 지은 밥', '누룩', '누룩(코지)'] },
  { id: 'spice', label: '스파이스 · 후추', icon: '🌶️', sub: '시나몬 · 후추 · 생강 · 정향',
    match: ['향신료', '시나몬', '후추', '생강', '정향·후추', '정향·육두구', '정향·스파이스', '카다멈·정향', '후추·칠리', '시나몬·스파이스', '시나몬·생강', '스파이스·생강', '아니스·감초'] },
  { id: 'smoke', label: '스모크 · 피트', icon: '🔥', sub: '피트 훈연 · 가죽 · 미네랄',
    match: ['피트 스모크', '요오드·정로환', '스모크·화덕', '스모크·구운향', '가죽', '시가', '시가·란시오', '바다소금', '미네랄', '미네랄·청량', '미네랄·소금', '돌·자갈', '흙', '흙·어시'] },
];

export function loadRecentSearches(safeGet) {
  try {
    const raw = JSON.parse(safeGet(RECENT_SEARCH_KEY, '[]'));
    return Array.isArray(raw) ? raw.filter(x => typeof x === 'string' && x.trim()).slice(0, RECENT_SEARCH_MAX) : [];
  } catch {
    return [];
  }
}

export function saveRecentSearch(q, safeGet, safeSet) {
  const clean = String(q || '').trim();
  if (!clean) return loadRecentSearches(safeGet);
  const next = [clean, ...loadRecentSearches(safeGet).filter(x => x !== clean)].slice(0, RECENT_SEARCH_MAX);
  safeSet(RECENT_SEARCH_KEY, JSON.stringify(next));
  return next;
}

export function removeRecentSearch(q, safeGet, safeSet) {
  const next = loadRecentSearches(safeGet).filter(x => x !== q);
  safeSet(RECENT_SEARCH_KEY, JSON.stringify(next));
  return next;
}

export function clearRecentSearches(safeSet) {
  safeSet(RECENT_SEARCH_KEY, '[]');
  return [];
}

/**
 * Compute soft priority boost score (0..48) for an item given an active recommendation boost.
 * Never excludes items — lets users freely combine budget slider, value sort, rating sort, etc.
 */
export function computeBoostScore(w, boost, { getMergedFlavor, bunkerTaste, getTasteBonus, userTasteProfile }) {
  if (!boost) return 0;

  if (boost.type === 'kind') {
    const k = String(w.kind || '');
    if (boost.kind && k === boost.kind) return 44;
    if (boost.kinds && boost.kinds.includes(k)) return 38;
    if (boost.category && (w.category || 'wine') === boost.category) return 18;
    return 0;
  }

  if (boost.type === 'personal') {
    if (boost.aroma) {
      const flav = getMergedFlavor(w, null, true);
      if (!flav?.aromas?.size) return 0;
      let maxInten = 0;
      let hitCount = 0;
      for (const name of boost.aroma.match || []) {
        const info = flav.aromas.get(name);
        if (info && info.intensity > 0) {
          hitCount += 1;
          if (info.intensity > maxInten) maxInten = info.intensity;
        }
      }
      if (maxInten === 0) return 0;
      const base = maxInten === 3 ? 38 : maxInten === 2 ? 28 : 16;
      return Math.min(48, base + Math.min(10, (hitCount - 1) * 5));
    }
    if (userTasteProfile?.totalNotes > 0) {
      const { bonus, signalCount } = getTasteBonus(w);
      return Math.max(0, Math.round(bonus * 1.8 + Math.min(8, signalCount * 2)));
    }
    return 0;
  }

  if (boost.type === 'food') {
    const sub = boost.sub;
    if (!sub) return 0;
    let score = 0;
    const k = String(w.kind || '');
    if (sub.kinds && sub.kinds.includes(k)) score += 20;

    const pairingText = `${w.pairings || ''} ${bunkerTaste(w)?.pairings || ''} ${w.notes || ''}`.toLowerCase();
    if (pairingText.trim() && sub.keywords) {
      let kwHits = 0;
      for (const kw of sub.keywords) {
        if (pairingText.includes(kw)) kwHits += 1;
      }
      if (kwHits > 0) score += Math.min(18, 10 + kwHits * 4);
    }

    const flav = getMergedFlavor(w, null, true);
    if (flav?.taste && sub.taste) {
      let axHits = 0, axChecked = 0;
      for (const [ax, [lo, hi]] of Object.entries(sub.taste)) {
        const v = Number(flav.taste[ax]?.val || 0);
        if (v > 0) {
          axChecked += 1;
          if (v >= lo && v <= hi) axHits += 1;
        }
      }
      if (axChecked > 0) score += Math.round((axHits / axChecked) * 14);
    }
    return Math.min(48, score);
  }

  return 0;
}

/**
 * Mount and control the Naver-style Search Overlay dialog.
 */
export function createSearchOverlay({
  dialogEl,
  getPool,
  img,
  money,
  compileSearchQuery,
  matchesCompiledQuery,
  scoreSearchRelevance,
  safeGet,
  safeSet,
  getUserTasteProfile,
  onSelectQuery,
  onSelectProduct,
  onSelectBoost,
}) {
  let activeTab = 'food'; // 'food' | 'drink' | 'personal'
  let selectedFoodMajor = null;
  let selectedDrinkMajor = null;
  let currentText = '';

  function renderAutocomplete(q) {
    const pool = getPool();
    const compiled = compileSearchQuery(q);
    if (!compiled) return '';

    // 1. Quick matching food / drink tags
    const ql = q.toLowerCase();
    const quickTags = [];
    for (const maj of FOOD_TREE) {
      for (const sub of maj.subs) {
        if (sub.label.toLowerCase().includes(ql) || maj.label.toLowerCase().includes(ql) || sub.keywords.some(k => k.includes(ql))) {
          quickTags.push({ kind: 'food', majId: maj.id, subId: sub.id, icon: sub.icon, label: sub.label });
        }
      }
    }
    for (const maj of DRINK_TREE) {
      for (const sub of maj.subs) {
        if (sub.label.toLowerCase().includes(ql) || sub.kind.toLowerCase().includes(ql) || maj.label.toLowerCase().includes(ql)) {
          quickTags.push({ kind: 'drink', majId: maj.id, subKind: sub.kind, icon: sub.icon, label: sub.label });
        }
      }
    }

    // 2. Top matching products
    const hits = [];
    for (const w of pool) {
      if (matchesCompiledQuery(w, compiled)) {
        hits.push({ w, s: scoreSearchRelevance(w, q, compiled) });
      }
    }
    hits.sort((a, b) => b.s - a.s || (b.w.rating || 0) - (a.w.rating || 0));
    const topHits = hits.slice(0, 7);

    const tagHtml = quickTags.length
      ? '<div class="so-ac-sec"><div class="so-sec-label">추천 바로가기</div><div class="so-ac-tags">'
        + quickTags.slice(0, 6).map(t =>
          t.kind === 'food'
            ? `<button type="button" class="so-ac-pill" data-ac-food="${esc(t.majId)}:${esc(t.subId)}">${t.icon} ${esc(t.label)} 추천</button>`
            : `<button type="button" class="so-ac-pill" data-ac-drink="${esc(t.majId)}:${esc(t.subKind)}">${t.icon} ${esc(t.label)}</button>`
        ).join('')
        + '</div></div>'
      : '';

    const prodHtml = topHits.length
      ? '<div class="so-ac-sec"><div class="so-sec-label">자동완성 상품 (' + hits.length.toLocaleString() + '건)</div><div class="so-ac-list">'
        + topHits.map(({ w }) => `
          <button type="button" class="so-ac-item" data-ac-item="${esc(w.id)}">
            <span class="so-ac-thumb">${img(w)}</span>
            <span class="so-ac-info">
              <strong>${esc(w.name)}</strong>
              <small>${esc(w.kind || '')}${w.country && w.country !== '미확인' ? ' · ' + esc(w.country) : ''}</small>
            </span>
            <span class="so-ac-price">${money(w.price)}</span>
          </button>
        `).join('')
        + '</div></div>'
      : '<div class="so-ac-empty">일치하는 상품이 없어요. 엔터를 누르면 오타 보정 검색을 시도합니다.</div>';

    return `
      <div class="so-ac-wrap">
        <button type="button" class="so-ac-submit-row" data-ac-submit="1">
          <span class="so-ac-qicon">🔍</span>
          <span><strong>"${esc(q)}"</strong> 전체 검색 결과 보기</span>
          <span class="so-ac-enter">Enter ↵</span>
        </button>
        ${tagHtml}
        ${prodHtml}
      </div>
    `;
  }

  function renderEmptyState() {
    const recents = loadRecentSearches(safeGet);
    const recentHtml = recents.length
      ? `<div class="so-recent">
          <div class="so-recent-head">
            <span>최근 검색어</span>
            <button type="button" class="so-recent-clear" data-so-clear-recent="1">전체삭제</button>
          </div>
          <div class="so-recent-chips">
            ${recents.map(r => `
              <span class="so-recent-chip">
                <button type="button" class="so-rc-text" data-so-recent="${esc(r)}">${esc(r)}</button>
                <button type="button" class="so-rc-del" data-so-del-recent="${esc(r)}" aria-label="삭제">×</button>
              </span>
            `).join('')}
          </div>
        </div>`
      : '';

    let panelHtml = '';
    if (activeTab === 'food') {
      if (!selectedFoodMajor) {
        panelHtml = `
          <div class="so-grid-head">
            <strong>어떤 음식과 함께 드시나요?</strong>
            <span>음식을 고르면 잘 어울리는 술에 우선 가점을 드려요</span>
          </div>
          <div class="so-tile-grid">
            ${FOOD_TREE.map(m => `
              <button type="button" class="so-tile" data-food-major="${esc(m.id)}">
                <span class="so-tile-icon">${m.icon}</span>
                <span class="so-tile-name">${esc(m.label)}</span>
                <span class="so-tile-sub">${m.subs.length}가지 메뉴</span>
              </button>
            `).join('')}
          </div>
        `;
      } else {
        const maj = FOOD_TREE.find(x => x.id === selectedFoodMajor);
        panelHtml = `
          <div class="so-sub-head">
            <button type="button" class="so-back-btn" data-food-back="1">← 음식 분류</button>
            <strong>${maj.icon} ${esc(maj.label)}</strong>
          </div>
          <div class="so-sub-grid">
            ${maj.subs.map(s => `
              <button type="button" class="so-sub-tile" data-food-sub="${esc(maj.id)}:${esc(s.id)}">
                <span class="so-sub-icon">${s.icon}</span>
                <span class="so-sub-body">
                  <strong>${esc(s.label)}</strong>
                  <small>${esc(s.desc)}</small>
                </span>
              </button>
            `).join('')}
          </div>
        `;
      }
    } else if (activeTab === 'drink') {
      if (!selectedDrinkMajor) {
        panelHtml = `
          <div class="so-grid-head">
            <strong>어떤 종류의 술이 끌리시나요?</strong>
            <span>대분류를 고르면 세부 주종을 선택할 수 있어요</span>
          </div>
          <div class="so-tile-grid">
            ${DRINK_TREE.map(m => `
              <button type="button" class="so-tile" data-drink-major="${esc(m.id)}">
                <span class="so-tile-icon">${m.icon}</span>
                <span class="so-tile-name">${esc(m.label)}</span>
                <span class="so-tile-sub">${m.subs.length}가지 세부</span>
              </button>
            `).join('')}
          </div>
        `;
      } else {
        const maj = DRINK_TREE.find(x => x.id === selectedDrinkMajor);
        panelHtml = `
          <div class="so-sub-head">
            <button type="button" class="so-back-btn" data-drink-back="1">← 술 대분류</button>
            <strong>${maj.icon} ${esc(maj.label)}</strong>
            <button type="button" class="so-all-major-btn" data-drink-all="${esc(maj.id)}">${esc(maj.label)} 전체 우선 추천</button>
          </div>
          <div class="so-sub-grid">
            ${maj.subs.map(s => `
              <button type="button" class="so-sub-tile" data-drink-sub="${esc(maj.id)}:${esc(s.kind)}">
                <span class="so-sub-icon">${s.icon}</span>
                <span class="so-sub-body">
                  <strong>${esc(s.label)}</strong>
                  <small>${esc(s.desc)}</small>
                </span>
              </button>
            `).join('')}
          </div>
        `;
      }
    } else {
      const prof = getUserTasteProfile?.();
      const hasNotes = Boolean(prof && prof.totalNotes > 0);
      panelHtml = `
        <div class="so-grid-head">
          <strong>좋아하는 향이 있나요?</strong>
          <span>끌리는 향을 고르면 그 향이 풍부한 술에 우선 가점을 드려요</span>
        </div>
        ${hasNotes ? `
          <button type="button" class="so-personal-cta" data-personal-go="1">
            <span class="so-pcta-icon">✨</span>
            <span class="so-pcta-body">
              <strong>내 시음 기록(${prof.totalNotes}건) 기반 맞춤 추천</strong>
              <small>자주 높게 평가한 향 · 맛 · 주종에 우선 가점을 부여해요</small>
            </span>
            <span class="so-pcta-arrow">적용 →</span>
          </button>
        ` : ''}
        <div class="so-aroma-grid">
          ${FAVORITE_AROMAS.map(a => `
            <button type="button" class="so-aroma-tile" data-aroma-pick="${esc(a.id)}">
              <span class="so-aroma-icon">${a.icon}</span>
              <span class="so-aroma-name">${esc(a.label)}</span>
              <span class="so-aroma-sub">${esc(a.sub)}</span>
            </button>
          `).join('')}
        </div>
      `;
    }

    return `
      ${recentHtml}
      <div class="so-mode-tabs" role="tablist" aria-label="추천 방식 선택">
        <button type="button" role="tab" class="so-mode-tab ${activeTab === 'food' ? 'is-active' : ''}" data-so-tab="food" aria-selected="${activeTab === 'food'}">🍽️ 음식 따라 추천</button>
        <button type="button" role="tab" class="so-mode-tab ${activeTab === 'drink' ? 'is-active' : ''}" data-so-tab="drink" aria-selected="${activeTab === 'drink'}">🍾 술 종류 기반 추천</button>
        <button type="button" role="tab" class="so-mode-tab ${activeTab === 'personal' ? 'is-active' : ''}" data-so-tab="personal" aria-selected="${activeTab === 'personal'}">✨ 좋아할만한 술 추천</button>
      </div>
      <div class="so-panel">${panelHtml}</div>
    `;
  }

  function renderBody() {
    const body = dialogEl.querySelector('#soBody');
    const clearBtn = dialogEl.querySelector('#soClear');
    if (clearBtn) clearBtn.hidden = !currentText.trim();
    if (!body) return;
    body.innerHTML = currentText.trim() ? renderAutocomplete(currentText.trim()) : renderEmptyState();
  }

  function open(initialQuery = '') {
    currentText = initialQuery || '';
    selectedFoodMajor = null;
    selectedDrinkMajor = null;
    const inp = dialogEl.querySelector('#soInput');
    if (inp) inp.value = currentText;
    renderBody();
    if (!dialogEl.open) dialogEl.showModal();
    requestAnimationFrame(() => {
      inp?.focus();
      if (inp && currentText) inp.setSelectionRange(currentText.length, currentText.length);
    });
  }

  function close() {
    if (dialogEl.open) dialogEl.close();
  }

  // Bind events once
  const inp = dialogEl.querySelector('#soInput');
  const clearBtn = dialogEl.querySelector('#soClear');
  const closeBtn = dialogEl.querySelector('#soClose');
  const submitBtn = dialogEl.querySelector('#soSubmit');

  let acTimer = 0;
  inp?.addEventListener('input', () => {
    currentText = inp.value;
    if (clearBtn) clearBtn.hidden = !currentText.trim();
    if (acTimer) clearTimeout(acTimer);
    acTimer = setTimeout(renderBody, 60);
  });

  inp?.addEventListener('keydown', e => {
    if (e.key === 'Enter') {
      e.preventDefault();
      const q = inp.value.trim();
      if (q) saveRecentSearch(q, safeGet, safeSet);
      close();
      onSelectQuery(q);
    }
  });

  clearBtn?.addEventListener('click', () => {
    currentText = '';
    if (inp) inp.value = '';
    renderBody();
    inp?.focus();
  });

  closeBtn?.addEventListener('click', close);

  submitBtn?.addEventListener('click', () => {
    const q = (inp?.value || '').trim();
    if (q) saveRecentSearch(q, safeGet, safeSet);
    close();
    onSelectQuery(q);
  });

  dialogEl.addEventListener('click', e => {
    if (e.target === dialogEl) { close(); return; }
    const tabBtn = e.target.closest('[data-so-tab]');
    if (tabBtn) {
      activeTab = tabBtn.dataset.soTab;
      selectedFoodMajor = null;
      selectedDrinkMajor = null;
      renderBody();
      return;
    }
    const foodMaj = e.target.closest('[data-food-major]');
    if (foodMaj) { selectedFoodMajor = foodMaj.dataset.foodMajor; renderBody(); return; }
    if (e.target.closest('[data-food-back]')) { selectedFoodMajor = null; renderBody(); return; }

    const foodSub = e.target.closest('[data-food-sub]') || e.target.closest('[data-ac-food]');
    if (foodSub) {
      const [mId, sId] = (foodSub.dataset.foodSub || foodSub.dataset.acFood).split(':');
      const maj = FOOD_TREE.find(x => x.id === mId);
      const sub = maj?.subs.find(x => x.id === sId);
      if (sub) {
        close();
        onSelectBoost({ type: 'food', label: `${sub.icon} ${sub.label} 추천`, badge: `${sub.icon} ${sub.label}`, sub });
      }
      return;
    }

    const drinkMaj = e.target.closest('[data-drink-major]');
    if (drinkMaj) { selectedDrinkMajor = drinkMaj.dataset.drinkMajor; renderBody(); return; }
    if (e.target.closest('[data-drink-back]')) { selectedDrinkMajor = null; renderBody(); return; }

    const drinkAll = e.target.closest('[data-drink-all]');
    if (drinkAll) {
      const maj = DRINK_TREE.find(x => x.id === drinkAll.dataset.drinkAll);
      if (maj) {
        close();
        onSelectBoost({
          type: 'kind',
          label: `${maj.icon} ${maj.label} 우선 추천`,
          badge: `${maj.icon} ${maj.label}`,
          category: maj.category,
          kinds: maj.subs.map(s => s.kind),
        });
      }
      return;
    }

    const drinkSub = e.target.closest('[data-drink-sub]') || e.target.closest('[data-ac-drink]');
    if (drinkSub) {
      const [mId, kind] = (drinkSub.dataset.drinkSub || drinkSub.dataset.acDrink).split(':');
      const maj = DRINK_TREE.find(x => x.id === mId);
      const sub = maj?.subs.find(x => x.kind === kind);
      if (sub) {
        close();
        onSelectBoost({
          type: 'kind',
          label: `${sub.icon} ${sub.label} 추천`,
          badge: `${sub.icon} ${sub.label}`,
          category: maj.category,
          kind: sub.kind,
        });
      }
      return;
    }

    if (e.target.closest('[data-personal-go]')) {
      close();
      onSelectBoost({ type: 'personal', label: '✨ 내가 좋아할만한 술 추천', badge: '✨ 취향 추천' });
      return;
    }

    const aromaBtn = e.target.closest('[data-aroma-pick]');
    if (aromaBtn) {
      const aroma = FAVORITE_AROMAS.find(x => x.id === aromaBtn.dataset.aromaPick);
      if (aroma) {
        close();
        onSelectBoost({ type: 'personal', label: `${aroma.icon} ${aroma.label} 향 추천`, badge: `${aroma.icon} ${aroma.label}`, aroma });
      }
      return;
    }

    const acItem = e.target.closest('[data-ac-item]');
    if (acItem) {
      const q = (inp?.value || '').trim();
      if (q) saveRecentSearch(q, safeGet, safeSet);
      close();
      onSelectProduct(acItem.dataset.acItem);
      return;
    }

    if (e.target.closest('[data-ac-submit]')) {
      const q = (inp?.value || '').trim();
      if (q) saveRecentSearch(q, safeGet, safeSet);
      close();
      onSelectQuery(q);
      return;
    }

    const recText = e.target.closest('[data-so-recent]');
    if (recText) {
      const q = recText.dataset.soRecent;
      close();
      onSelectQuery(q);
      return;
    }

    const recDel = e.target.closest('[data-so-del-recent]');
    if (recDel) {
      removeRecentSearch(recDel.dataset.soDelRecent, safeGet, safeSet);
      renderBody();
      return;
    }

    if (e.target.closest('[data-so-clear-recent]')) {
      clearRecentSearches(safeSet);
      renderBody();
    }
  });

  return { open, close };
}
