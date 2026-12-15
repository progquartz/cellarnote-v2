"""Per-kind flavor palette routing, synonym dictionaries, and 100%-coverage taste/aroma inference
for all 11 specialized CellarNote profiles:
  wine, whisky, vodka, gin, rum, tequila, brandy, liqueur, sake, beer, korean.
"""
import re

ALL_PROFILES = (
    'wine', 'whisky', 'vodka', 'gin', 'rum', 'tequila',
    'brandy', 'liqueur', 'sake', 'beer', 'korean',
)

PROFILE_SHORT = {
    'wine': 'w',
    'whisky': 'k',
    'vodka': 'v',
    'gin': 'g',
    'rum': 'r',
    'tequila': 't',
    'brandy': 'b',
    'liqueur': 'l',
    'sake': 'j',
    'beer': 'e',
    'korean': 'c',
}

NON_DRINK_KINDS = {'시음권', '음료', '시럽'}

WHISKY_HINTS = (
    '위스키', 'whisky', 'whiskey', '조니워커', 'johnnie', '발베니', 'balvenie', '맥캘란', 'macallan',
    '글렌피딕', 'glenfiddich', '글렌리벳', 'glenlivet', '글렌알라키', '글렌드로낙', '잭다니엘', 'jack daniel',
    '짐빔', 'jim beam', '와일드터키', '와일드 터키', '메이커스', '제임슨', 'jameson', '산토리', 'suntory',
    '히비키', 'hibiki', '야마자키', '하쿠슈', '탈리스커', '라가불린', '아드벡', '라프로익', '시바스', '발렌타인',
    '로얄살루트', '몽키숄더', '버팔로', '듀어스', '에반 윌리엄스', '우드포드', '노브크릭', '싱글몰트', '버번',
)
VODKA_HINTS = (
    '보드카', 'vodka', '앱솔루트', 'absolut', '스미노프', 'smirnoff', '그레이구스', 'grey goose',
    '벨베디어', 'belvedere', '시락', 'ciroc', '케텔원', 'ketel one', '스톨리', 'stoli',
    '핀란디아', 'finlandia', '티토스', 'tito',
)
GIN_HINTS = (
    '진 ', ' 진', 'gin', '핸드릭스', 'hendrick', '봄베이', 'bombay', '탱커레이', 'tanqueray',
    '비피터', 'beefeater', '고든스', 'gordon', '로쿠', 'roku', '몽키 47', 'monkey 47',
    '보타니스트', 'botanist', '키노비', 'ki no bi', '말피', 'malfy',
)
RUM_HINTS = (
    '럼', 'rum', '바카디', 'bacardi', '캡틴모건', 'captain morgan', '하바나', 'havana',
    '말리부', 'malibu', '디플로마티코', 'diplomatico', '자카파', 'zacapa', '플랜테이션', 'plantation',
    '마이어스', 'myers', '크라켄', 'kraken', '애플턴', 'appleton', '카샤사', 'cachaca',
)
TEQUILA_HINTS = (
    '데킬라', '테킬라', '데낄라', 'tequila', '메즈칼', '메스칼', 'mezcal', '호세쿠엘보', '호세 쿠엘보',
    'cuervo', '패트론', 'patron', '돈훌리오', '돈 훌리오', 'don julio', '1800', '에스폴론', 'espolon',
    '카사미고스', 'casamigos', '클라세 아줄', 'clase azul', '올메카', 'olmeca', '사우자', 'sauza',
)
BRANDY_HINTS = (
    '브랜디', 'brandy', '꼬냑', '코냑', 'cognac', '아르마냑', 'armagnac', '깔바도스', '칼바도스', 'calvados',
    '헤네시', 'hennessy', '레미마틴', '레미 마틴', 'remy martin', '마르텔', 'martell', '까뮤', 'camus',
    '쿠르부아지에', 'courvoisier', '피스코', 'pisco', '그라파', 'grappa',
)
SAKE_HINTS = (
    '사케', '일본술', '중국술', '백주', '고량주', '마오타이', '우량예', '연태', '수정방',
    'sake', 'baijiu', '준마이', '다이긴조', '긴조', '혼조조',
)
BEER_KINDS = {'라거', '에일', '사워', '맥주', '사이더', '발포주', '논알콜'}
KOREAN_KINDS = {
    '증류주', '발효주', '약주', '청주', '우리술', '미드', '일본식 소주',
    '화이트', '레드', '로제', '과일', '허브', '디저트',
}
BEER_RE = re.compile(r'맥주|라거|에일|ipa|스타우트|필스너|바이젠|사이더|발포주|beer|lager|ale|stout|cider', re.I)
KOREAN_RE = re.compile(r'소주|막걸리|탁주|약주|청주|복분자|오미자|문배주|안동소주|화요|일품진로|원소주|미드', re.I)


def clamp_1_5(val):
    if val is None:
        return 3
    return max(1, min(5, int(round(val))))


def is_non_drink(item):
    kind = str(item.get('kind') or '').strip()
    if kind in NON_DRINK_KINDS:
        return True
    name = str(item.get('name') or '')
    if '시음권' in name or '글라스' in name and kind == '기타':
        return True
    return False


def profile_for_item(item):
    cat = item.get('category') or 'wine'
    kind = str(item.get('kind') or '').strip()
    txt = f"{kind} {item.get('name') or ''} {item.get('en') or ''}".lower()

    if kind == '보드카':
        return 'vodka'
    if kind == '진':
        return 'gin'
    if kind == '럼':
        return 'rum'
    if kind in ('데킬라', '메즈칼'):
        return 'tequila'
    if kind == '브랜디':
        return 'brandy'
    if kind in ('리큐르', '버무스', '하이볼'):
        return 'liqueur'
    if kind in ('일본술', '중국술', '백주(고량주)', '사케(청주)'):
        return 'sake'
    if kind in ('싱글몰트위스키', '블렌디드위스키', '버번위스키', '일본위스키', '아메리칸(버번)', '라이', '싱글몰트'):
        return 'whisky'
    if kind in BEER_KINDS:
        return 'beer'
    if kind in ('증류주', '발효주', '약주', '청주', '우리술', '미드', '일본식 소주'):
        return 'korean'

    if cat == 'wine':
        return 'wine'
    if cat == 'whisky':
        return 'whisky'
    if cat == 'sake':
        return 'sake'
    if cat == 'beer':
        if kind in KOREAN_KINDS:
            return 'beer' if BEER_RE.search(txt) else 'korean'
        return 'beer'

    if any(k in txt for k in WHISKY_HINTS):
        return 'whisky'
    if any(k in txt for k in VODKA_HINTS):
        return 'vodka'
    if any(k in txt for k in TEQUILA_HINTS):
        return 'tequila'
    if any(k in txt for k in BRANDY_HINTS):
        return 'brandy'
    if any(k in txt for k in RUM_HINTS):
        return 'rum'
    if any(k in txt for k in GIN_HINTS):
        return 'gin'
    if any(k in txt for k in SAKE_HINTS):
        return 'sake'
    if BEER_RE.search(txt):
        return 'beer'
    if KOREAN_RE.search(txt):
        return 'korean'

    if cat in ('spirits', 'etc') or item.get('itemTp') == 'LIQUOR':
        return 'liqueur'
    return 'wine'


# ─── Synonym Dictionaries for the 8 New Specialized Palettes ───

VODKA_SYNONYMS = {
    '미네랄·청량': [r'미네랄', r'청량', r'깔끔', r'깨끗', r'크리스탈', r'순수', r'빙하', r'샘물', r'\bclean\b', r'\bcrisp\b', r'\bmineral\b', r'\bpure\b'],
    '레몬': [r'레몬', r'시트론', r'시트러스', r'\blemon\b', r'\bcitron\b', r'\bcitrus\b'],
    '라임': [r'라임', r'\blime\b'],
    '자몽': [r'자몽', r'\bgrapefruit\b'],
    '오렌지': [r'오렌지', r'만다린', r'귤', r'유자', r'\borange\b', r'\bmandarin\b'],
    '사과·배': [r'사과', r'청사과', r'그린애플', r'서양배', r'\bapple\b', r'\bpear\b'],
    '복숭아': [r'복숭아', r'피치', r'살구', r'아프리콧', r'\bpeach\b', r'\bapricot\b'],
    '베리·라즈베리': [r'라즈베리', r'라즈베리', r'딸기', r'베리', r'크랜베리', r'블루베리', r'체리', r'카시스', r'커런트', r'\braspberr', r'\bberry\b', r'\bcranberr', r'\bcherry\b', r'\bcurrant\b'],
    '밀·곡물': [r'밀', r'휘트', r'곡물', r'그레인', r'옥수수', r'보리', r'\bwheat\b', r'\bgrain\b', r'\bcorn\b'],
    '호밀·빵': [r'호밀', r'라이', r'빵', r'토스트', r'\brye\b', r'\bbread\b'],
    '감자·크리미': [r'감자', r'포테이토', r'크리미', r'크림', r'실키', r'부드러', r'\bpotato\b', r'\bcream', r'\bsilky\b'],
    '바닐라': [r'바닐라', r'바니', r'\bvanilla\b'],
    '꿀·아몬드': [r'꿀', r'허니', r'아몬드', r'견과', r'\bhoney\b', r'\balmond\b'],
    '민트·허브': [r'민트', r'허브', r'바이슨', r'오이', r'주브로브카', r'\bmint\b', r'\bherb\b', r'\bcucumber\b'],
    '후추': [r'후추', r'페퍼', r'칠리', r'스파이시', r'\bpepper\b', r'\bspic'],
    '흰 꽃': [r'꽃', r'플로럴', r'엘더', r'장미', r'포도', r'\bfloral\b', r'\bgrape\b'],
}

GIN_SYNONYMS = {
    '주니퍼': [r'주니퍼', r'노간주', r'\bjuniper\b'],
    '솔잎·유칼립투스': [r'솔잎', r'소나무', r'파인', r'유칼립투스', r'히노끼', r'편백', r'\bpine\b', r'\beucalyptus\b'],
    '오이': [r'오이', r'\bcucumber\b'],
    '로즈마리': [r'로즈마리', r'허브', r'세이지', r'올리브', r'\brosemary\b', r'\bherb'],
    '민트': [r'민트', r'박하', r'\bmint\b'],
    '바질·타임': [r'바질', r'타임', r'오레가노', r'\bbasil\b', r'\bthyme\b'],
    '고수(코리앤더)': [r'고수', r'코리앤더', r'코리안더', r'\bcoriander\b'],
    '레몬': [r'레몬', r'시트러스', r'\blemon\b', r'\bcitrus\b'],
    '라임': [r'라임', r'\blime\b'],
    '자몽': [r'자몽', r'\bgrapefruit\b'],
    '오렌지': [r'오렌지', r'블러드오렌지', r'만다린', r'감귤', r'\borange\b', r'\bmandarin\b'],
    '유자': [r'유자', r'\byuzu\b'],
    '장미': [r'장미', r'로즈', r'핑크', r'딸기', r'라즈베리', r'\brose\b', r'\bpink\b'],
    '엘더플라워': [r'엘더플라워', r'흰\s*꽃', r'벚꽃', r'사쿠라', r'카모마일', r'\belderflower\b', r'\bsakura\b', r'\bfloral\b'],
    '라벤더': [r'라벤더', r'바이올렛', r'제비꽃', r'히비스커스', r'\blavender\b', r'\bviolet\b'],
    '녹차·산초': [r'녹차', r'말차', r'홍차', r'얼그레이', r'산초', r'센차', r'\btea\b', r'\bsansho\b', r'\bmatcha\b'],
    '카다멈·정향': [r'카다멈', r'카다몬', r'정향', r'계피', r'시나몬', r'팔각', r'\bcardamom\b', r'\bclove\b', r'\bcinnamon\b'],
    '후추': [r'후추', r'페퍼', r'스파이시', r'\bpepper\b', r'\bspice\b'],
    '생강': [r'생강', r'진저', r'\bginger\b'],
    '안젤리카·뿌리': [r'안젤리카', r'오리스', r'감초', r'뿌리', r'어시', r'\bangelica\b', r'\borris\b', r'\blicorice\b'],
}

RUM_SYNONYMS = {
    '사탕수수·당밀': [r'사탕수수', r'당밀', r'몰라세스', r'아그리콜', r'\bsugarcane\b', r'\bmolasses\b', r'\bcane\b'],
    '바닐라': [r'바닐라', r'\bvanilla\b'],
    '카라멜·토피': [r'카라멜', r'캐러멜', r'토피', r'버터스카치', r'\bcaramel\b', r'\btoffee\b'],
    '꿀': [r'벌꿀', r'꿀\s*향', r'꿀맛', r'허니', r'\bhoney\b'],
    '흑설탕': [r'흑설탕', r'브라운슈가', r'메이플', r'당도', r'\bbrown\s*sugar\b', r'\bmaple\b'],
    '코코넛': [r'코코넛', r'말리부', r'\bcoconut\b'],
    '바나나': [r'바나나', r'\bbanana\b'],
    '파인애플': [r'파인애플', r'열대', r'\bpineapple\b', r'\btropical\b'],
    '망고': [r'망고', r'파파야', r'구아바', r'패션프루트', r'\bmango\b', r'\bpassion'],
    '라임·시트러스': [r'라임', r'레몬', r'오렌지', r'시트러스', r'\blime\b', r'\bcitrus\b', r'\borange\b'],
    '건포도·건과일': [r'건포도', r'건과일', r'무화과', r'자두', r'체리', r'대추', r'\braisin\b', r'\bdried\s*fruit\b', r'\bfig\b'],
    '시나몬': [r'시나몬', r'계피', r'\bcinnamon\b'],
    '정향·육두구': [r'정향', r'육두구', r'넛맥', r'스파이스', r'향신료', r'올스파이스', r'\bclove\b', r'\bnutmeg\b', r'\bspice'],
    '생강': [r'생강', r'진저', r'\bginger\b'],
    '오크·나무': [r'오크', r'나무', r'우디', r'배럴', r'캐스크', r'\boak\b', r'\bwood\b'],
    '초콜릿·카카오': [r'초콜릿', r'초코', r'카카오', r'코코아', r'\bchocolate\b', r'\bcocoa\b'],
    '커피': [r'커피', r'에스프레소', r'모카', r'\bcoffee\b', r'\bespresso\b'],
    '스모크·구운향': [r'스모크', r'스모키', r'훈연', r'구운', r'토스트', r'\bsmok', r'\btoast'],
}

TEQUILA_SYNONYMS = {
    '구운 아가베': [r'아가베', r'용설란', r'\bagave\b'],
    '허브·민트': [r'허브', r'민트', r'풀', r'식물', r'그린', r'\bherb', r'\bmint\b', r'\bvegetal\b'],
    '미네랄·소금': [r'미네랄', r'소금', r'짠맛', r'돌', r'청량', r'\bmineral\b', r'\bsalt\b', r'\bbrine\b'],
    '흙·어시': [r'흙', r'어시', r'토양', r'\bearth'],
    '라임': [r'라임', r'레몬', r'시트러스', r'\blime\b', r'\blemon\b', r'\bcitrus\b'],
    '자몽': [r'자몽', r'\bgrapefruit\b'],
    '오렌지': [r'오렌지', r'감귤', r'\borange\b'],
    '파인애플·열대': [r'파인애플', r'망고', r'열대', r'복숭아', r'배', r'사과', r'\bpineapple\b', r'\btropical\b'],
    '스모크·화덕': [r'스모크', r'스모키', r'훈연', r'메즈칼', r'메스칼', r'화덕', r'재', r'\bsmok', r'\bmezcal\b'],
    '후추·칠리': [r'후추', r'페퍼', r'칠리', r'할라피뇨', r'매운', r'스파이시', r'\bpepper\b', r'\bchili\b', r'\bjalapeno\b'],
    '시나몬·스파이스': [r'시나몬', r'계피', r'정향', r'향신료', r'\bcinnamon\b', r'\bspice'],
    '바닐라': [r'바닐라', r'\bvanilla\b'],
    '카라멜': [r'카라멜', r'캐러멜', r'토피', r'버터스카치', r'\bcaramel\b', r'\btoffee\b'],
    '꿀': [r'벌꿀', r'꿀\s*향', r'꿀맛', r'허니', r'\bhoney\b'],
    '오크·나무': [r'오크', r'나무', r'우디', r'배럴', r'\boak\b', r'\bwood\b'],
    '초콜릿·커피': [r'초콜릿', r'카카오', r'커피', r'카페', r'\bchocolate\b', r'\bcoffee\b'],
}

BRANDY_SYNONYMS = {
    '건포도·건과일': [r'건포도', r'건과일', r'말린\s*과일', r'무화과', r'대추', r'\braisin\b', r'\bdried\s*fruit\b', r'\bfig\b'],
    '자두·프룬': [r'자두', r'프룬', r'플럼', r'\bplum\b', r'\bprune\b'],
    '살구·복숭아': [r'살구', r'복숭아', r'아프리콧', r'\bapricot\b', r'\bpeach\b'],
    '사과·배': [r'사과', r'깔바도스', r'칼바도스', r'서양배', r'\bapple\b', r'\bpear\b', r'\bcalvados\b'],
    '포도·머스캣': [r'포도', r'머스캣', r'청포도', r'피스코', r'그라파', r'\bgrape\b', r'\bmuscat\b'],
    '오렌지필': [r'오렌지', r'감귤', r'시트러스', r'마멀레이드', r'\borange\b', r'\bcitrus\b'],
    '흰 꽃': [r'흰\s*꽃', r'자스민', r'아카시아', r'플로럴', r'꽃향', r'\bfloral\b', r'\bjasmine\b'],
    '바이올렛·제비꽃': [r'바이올렛', r'제비꽃', r'장미', r'라벤더', r'\bviolet\b', r'\brose\b'],
    '바닐라': [r'바닐라', r'\bvanilla\b'],
    '카라멜·토피': [r'카라멜', r'캐러멜', r'토피', r'버터스카치', r'\bcaramel\b', r'\btoffee\b'],
    '꿀': [r'벌꿀', r'꿀\s*향', r'꿀맛', r'허니', r'\bhoney\b'],
    '토스트 오크': [r'오크', r'나무', r'우디', r'삼나무', r'토스트', r'\boak\b', r'\bwood\b', r'\bcedar\b'],
    '아몬드·견과류': [r'아몬드', r'호두', r'헤이즐넛', r'견과', r'너티', r'\balmond\b', r'\bwalnut\b', r'\bhazelnut\b', r'\bnut'],
    '초콜릿·커피': [r'초콜릿', r'카카오', r'커피', r'모카', r'\bchocolate\b', r'\bcoffee\b'],
    '시나몬': [r'시나몬', r'계피', r'\bcinnamon\b'],
    '정향·후추': [r'정향', r'후추', r'육두구', r'스파이스', r'향신료', r'생강', r'\bclove\b', r'\bpepper\b', r'\bspice'],
    '가죽': [r'가죽', r'\bleather\b'],
    '시가·란시오': [r'시가', r'담배', r'란시오', r'타바코', r'\bcigar\b', r'\btobacco\b', r'\brancio\b'],
}

LIQUEUR_SYNONYMS = {
    '오렌지': [r'오렌지', r'쿠앵트로', r'트리플섹', r'그랑마니에', r'아페롤', r'큐라소', r'감귤', r'\borange\b', r'\bcointreau\b', r'\bcuracao\b', r'\baperol\b'],
    '레몬·라임': [r'레몬', r'리몬첼로', r'라임', r'시트러스', r'\blemon\b', r'\blimoncello\b', r'\blime\b', r'\bcitrus\b'],
    '자몽': [r'자몽', r'\bgrapefruit\b'],
    '유자': [r'유자', r'\byuzu\b'],
    '복숭아': [r'복숭아', r'피치', r'\bpeach\b'],
    '살구': [r'살구', r'아프리콧', r'\bapricot\b'],
    '사과·배': [r'사과', r'애플', r'서양배', r'\bapple\b', r'\bpear\b'],
    '멜론': [r'멜론', r'메론', r'미도리', r'수박', r'\bmelon\b', r'\bmidori\b'],
    '체리': [r'체리', r'마라스키노', r'키르쉬', r'\bcherry\b', r'\bmaraschino\b'],
    '딸기·라즈베리': [r'딸기', r'스트로베리', r'라즈베리', r'석류', r'크랜베리', r'\bstrawberr', r'\braspberr', r'\bcranberr'],
    '카시스·베리': [r'카시스', r'까시스', r'블랙베리', r'블루베리', r'샹보르', r'자두', r'\bcassis\b', r'\bblackberr', r'\bblueberr'],
    '파인애플·망고': [r'파인애플', r'망고', r'바나나', r'열대', r'\bpineapple\b', r'\bmango\b', r'\bbanana\b', r'\btropical\b'],
    '코코넛': [r'코코넛', r'말리부', r'\bcoconut\b', r'\bmalibu\b'],
    '리치·패션프루트': [r'리치', r'패션프루트', r'파쏘아', r'디타', r'키위', r'\blychee\b', r'\bpassion'],
    '약초·비터': [r'약초', r'비터', r'아마로', r'예거', r'캄파리', r'샤르트뢰즈', r'버무스', r'베르무트', r'쑥', r'\bbitter\b', r'\bamaro\b', r'\bjager', r'\bcampari\b', r'\bchartreuse\b', r'\bvermouth\b'],
    '아니스·감초': [r'아니스', r'감초', r'팔각', r'압생트', r'삼부카', r'파스티스', r'우조', r'\banise\b', r'\blicorice\b', r'\babsinthe\b', r'\bsambuca\b'],
    '민트·허브': [r'민트', r'박하', r'허브', r'로즈마리', r'바질', r'\bmint\b', r'\bherb'],
    '녹차·홍차': [r'녹차', r'말차', r'홍차', r'얼그레이', r'티', r'우롱', r'\btea\b', r'\bmatcha\b'],
    '엘더플라워·꽃': [r'엘더플라워', r'생제르맹', r'흰\s*꽃', r'자스민', r'벚꽃', r'꽃', r'\belderflower\b', r'\bst[\s-]*germain\b', r'\bfloral\b'],
    '장미·라벤더': [r'장미', r'로즈', r'라벤더', r'바이올렛', r'히비스커스', r'\brose\b', r'\blavender\b', r'\bviolet\b'],
    '크림·우유': [r'크림', r'우유', r'밀크', r'베일리스', r'요거트', r'버터', r'\bcream\b', r'\bmilk\b', r'\bbaileys\b', r'\byogurt\b'],
    '커피·에스프레소': [r'커피', r'에스프레소', r'깔루아', r'칼루아', r'티아마리아', r'모카', r'\bcoffee\b', r'\bespresso\b', r'\bkahlua\b'],
    '초콜릿·카카오': [r'초콜릿', r'초코', r'카카오', r'코코아', r'모차르트', r'고디바', r'\bchocolate\b', r'\bcacao\b', r'\bcocoa\b'],
    '바닐라': [r'바닐라', r'갈리아노', r'\bvanilla\b'],
    '카라멜·꿀': [r'카라멜', r'캐러멜', r'토피', r'꿀', r'허니', r'드람부이', r'\bcaramel\b', r'\bhoney\b'],
    '아몬드·헤이즐넛': [r'아몬드', r'아마레또', r'디사론노', r'헤이즐넛', r'프란젤리코', r'피스타치오', r'견과', r'\balmond\b', r'\bamaretto\b', r'\bhazelnut\b', r'\bfrangelico\b'],
    '시나몬·생강': [r'시나몬', r'계피', r'생강', r'진저', r'파이어볼', r'\bcinnamon\b', r'\bginger\b'],
    '오크·스파이스': [r'오크', r'스파이스', r'향신료', r'후추', r'정향', r'\boak\b', r'\bspice'],
}

BEER_SYNONYMS = {
    '자몽·시트러스': [r'자몽', r'시트러스', r'레몬', r'오렌지', r'라임', r'감귤', r'유자', r'홉', r'\bgrapefruit\b', r'\bcitrus\b', r'\bhop'],
    '망고·열대과일': [r'망고', r'열대', r'패션프루트', r'구아바', r'복숭아', r'\bmango\b', r'\btropical\b', r'\bpassion'],
    '파인애플': [r'파인애플', r'\bpineapple\b'],
    '솔잎·허브': [r'솔잎', r'소나무', r'파인', r'허브', r'풀', r'레진', r'\bpine\b', r'\bherb', r'\bresin\b'],
    '꽃·플로럴': [r'꽃', r'플로럴', r'엘더', r'장미', r'\bfloral\b'],
    '몰트·곡물': [r'몰트', r'맥아', r'곡물', r'보리', r'밀', r'고소', r'\bmalt\b', r'\bgrain\b', r'\bwheat\b'],
    '빵·비스킷': [r'빵', r'비스킷', r'크래커', r'토스트', r'브리오슈', r'\bbread\b', r'\bbiscuit\b', r'\btoast\b'],
    '카라멜·토피': [r'카라멜', r'캐러멜', r'토피', r'흑설탕', r'\bcaramel\b', r'\btoffee\b'],
    '꿀': [r'벌꿀', r'꿀\s*향', r'꿀맛', r'허니', r'\bhoney\b'],
    '커피·에스프레소': [r'커피', r'에스프레소', r'로스트', r'로스팅', r'모카', r'스타우트', r'포터', r'\bcoffee\b', r'\broast', r'\bstout\b', r'\bporter\b'],
    '초콜릿·카카오': [r'초콜릿', r'초코', r'카카오', r'코코아', r'\bchocolate\b', r'\bcocoa\b'],
    '바나나': [r'바나나', r'바이젠', r'헤페', r'\bbanana\b', r'\bweizen\b'],
    '정향·스파이스': [r'정향', r'클로브', r'스파이스', r'고수', r'코리앤더', r'후추', r'\bclove\b', r'\bspice', r'\bcoriander\b'],
    '사과·배': [r'사과', r'애플', r'사이더', r'서양배', r'\bapple\b', r'\bcider\b', r'\bpear\b'],
    '베리·체리': [r'체리', r'크릭', r'라즈베리', r'딸기', r'베리', r'블루베리', r'자두', r'포도', r'\bcherry\b', r'\bberry\b', r'\bkriek\b'],
    '오크·바닐라': [r'오크', r'바닐라', r'배럴', r'버번', r'\boak\b', r'\bvanilla\b', r'\bbarrel\b'],
}

KOREAN_SYNONYMS = {
    '갓 지은 밥': [r'쌀', r'밥', r'고두밥', r'곡물', r'누룽지', r'구수', r'\brice\b'],
    '누룩': [r'누룩', r'발효', r'효모', r'막걸리', r'탁주', r'\bnuruk\b'],
    '요거트·유산균': [r'요거트', r'요구르트', r'유산균', r'크리미', r'우유', r'\byogurt\b'],
    '견과류·밤': [r'밤', r'땅콩', r'잣', r'견과', r'호두', r'아몬드', r'고소', r'\bchestnut\b', r'\bnut'],
    '배·사과': [r'사과', r'서양배', r'배\s*향', r'청배', r'나주배', r'\bapple\b', r'\bpear\b'],
    '참외·멜론': [r'참외', r'멜론', r'메론', r'바나나', r'\bmelon\b', r'\bbanana\b'],
    '복숭아·자두': [r'복숭아', r'자두', r'살구', r'매실', r'\bpeach\b', r'\bplum\b'],
    '유자·감귤': [r'유자', r'감귤', r'귤', r'한라봉', r'오렌지', r'레몬', r'시트러스', r'\byuzu\b', r'\bcitrus\b'],
    '베리·복분자': [r'복분자', r'오미자', r'산머루', r'딸기', r'베리', r'포도', r'블루베리', r'\bberry\b'],
    '꿀': [r'벌꿀', r'꿀', r'허니', r'미드', r'\bhoney\b', r'\bmead\b'],
    '국화·흰 꽃': [r'국화', r'진달래', r'연꽃', r'매화', r'꽃', r'흰\s*꽃', r'\bfloral\b'],
    '솔잎·허브': [r'솔잎', r'송순', r'대나무', r'약초', r'허브', r'인삼', r'민트', r'\bpine\b', r'\bherb'],
    '오크·바닐라': [r'오크', r'바닐라', r'숙성', r'배럴', r'캐스크', r'카라멜', r'\boak\b', r'\bvanilla\b'],
    '스파이스·생강': [r'생강', r'계피', r'시나몬', r'후추', r'스파이스', r'알싸', r'\bginger\b', r'\bspice'],
    '미네랄': [r'미네랄', r'깔끔', r'청량', r'깨끗', r'맑', r'\bmineral\b', r'\bclean\b'],
    '흙·항아리': [r'항아리', r'옹기', r'흙', r'고구마', r'\bearth'],
}

EXTRA_PROFILE_SYNONYMS = {
    'vodka': VODKA_SYNONYMS,
    'gin': GIN_SYNONYMS,
    'rum': RUM_SYNONYMS,
    'tequila': TEQUILA_SYNONYMS,
    'brandy': BRANDY_SYNONYMS,
    'liqueur': LIQUEUR_SYNONYMS,
    'beer': BEER_SYNONYMS,
    'korean': KOREAN_SYNONYMS,
}


def _add_aromas(aroma_pairs, canon, names_with_inten):
    """Fill default/inferred aromas if extracted list is sparse."""
    idx_map = {n: i for i, n in enumerate(canon)}
    existing = {p[0] for p in aroma_pairs}
    out = list(aroma_pairs)
    for name, inten in names_with_inten:
        idx = idx_map.get(name)
        if idx is not None and idx not in existing:
            out.append([idx, inten])
            existing.add(idx)
    return out[:10]


# ─── Wine Grape / Appellation / Style Fallback Inference (100% Wine Coverage) ───

WINE_STYLE_RULES = [
    # (regex, [sweet, acid, tannin, body, finish], [(aroma_name, intensity), ...])
    (r'카베르네\s*소비뇽|까베르네\s*소비뇽|cabernet\s*sauvignon|나파|napa|보르도|bordeaux|뽀이약|pauillac|생줄리앙|마고|margaux',
     [1, 3, 4, 4, 4], [('블랙베리', 3), ('오크', 2), ('바닐라', 2), ('자두', 2)]),
    (r'피노\s*누아|피노누아|pinot\s*noir|부르고뉴|bourgogne|burgundy|샹볼|제브레|본\s*로마네',
     [1, 4, 2, 2, 4], [('체리', 3), ('딸기', 2), ('흙', 2), ('장미', 1)]),
    (r'쉬라즈|시라\b|syrah|shiraz|바로사|barossa|코트\s*로티|에르미타주',
     [1, 3, 4, 5, 4], [('블랙베리', 3), ('향신료', 3), ('자두', 2), ('오크', 2)]),
    (r'메를로|멜롯|merlot|생떼밀리옹|뽀므롤|pomerol',
     [1, 3, 3, 4, 3], [('자두', 3), ('체리', 2), ('초콜릿', 2), ('바닐라', 2)]),
    (r'말벡|malbec|멘도사|mendoza|까오르',
     [1, 3, 4, 4, 3], [('블랙베리', 3), ('자두', 3), ('초콜릿', 2), ('오크', 2)]),
    (r'네비올로|nebbiolo|바롤로|barolo|바르바레스코|barbaresco',
     [1, 4, 5, 4, 5], [('체리', 3), ('장미', 3), ('가죽', 2), ('흙', 2)]),
    (r'산지오베제|sangiovese|키안티|chianti|브루넬로|brunello|토스카나|toscana',
     [1, 4, 4, 4, 4], [('체리', 3), ('허브', 2), ('오크', 2), ('가죽', 1)]),
    (r'템프라니요|tempranillo|리오하|rioja|리베라\s*델\s*두에로',
     [1, 3, 4, 4, 4], [('체리', 3), ('바닐라', 2), ('오크', 2), ('가죽', 2)]),
    (r'진판델|프리미티보|zinfandel|primitivo|아마로네|amarone',
     [2, 3, 3, 5, 4], [('잼', 3), ('블랙베리', 3), ('자두', 2), ('바닐라', 2)]),
    (r'그르나슈|가르나차|grenache|garnacha|샤또뇌프|chateauneuf|프리오랏',
     [1, 3, 3, 4, 4], [('딸기', 3), ('체리', 2), ('향신료', 2), ('허브', 2)]),
    (r'카르메네르|carmenere',
     [1, 3, 3, 4, 3], [('블랙베리', 3), ('채소', 2), ('향신료', 2), ('초콜릿', 2)]),
    (r'보졸레|beaujolais|가메|gamay',
     [1, 4, 2, 2, 3], [('딸기', 3), ('체리', 3), ('바나나', 1)]),
    # Whites
    (r'샤블리|chablis',
     [1, 5, 1, 2, 4], [('레몬', 3), ('사과', 3), ('미네랄', 3), ('돌·자갈', 2)]),
    (r'샤르도네|샤도네이|chardonnay|뫼르소|샤샤뉴|퓔리니|몽라셰',
     [1, 3, 1, 4, 4], [('사과', 3), ('바닐라', 2), ('오크', 2), ('레몬', 2)]),
    (r'소비뇽\s*블랑|쇼비뇽\s*블랑|sauvignon\s*blanc|말보로|marlborough|상세르|산세르|sancerre|푸이\s*퓌메',
     [1, 5, 1, 2, 3], [('자몽', 3), ('라임', 3), ('풀', 2), ('파인애플', 2)]),
    (r'리슬링|riesling|모젤|mosel|라인가우|알자스|alsace',
     [2, 5, 1, 2, 4], [('사과', 3), ('복숭아', 3), ('레몬', 2), ('미네랄', 2)]),
    (r'모스카토|모스까또|moscato|머스캣|뮈스까|muscat|아스티|asti|빌라\s*엠',
     [5, 3, 1, 2, 2], [('청포도', 3), ('복숭아', 3), ('흰 꽃', 2), ('꿀', 2)]),
    (r'피노\s*그리|pinot\s*grigio|pinot\s*gris',
     [1, 4, 1, 2, 3], [('배', 3), ('사과', 2), ('레몬', 2), ('미네랄', 2)]),
    (r'게뷔르츠|gewurz|비오니에|viognier|토론테스',
     [2, 3, 1, 3, 4], [('망고', 3), ('장미', 3), ('복숭아', 2), ('향신료', 2)]),
    (r'슈냉\s*블랑|chenin\s*blanc|세미용|semillon|알바리뇨|albarino',
     [1, 4, 1, 3, 3], [('사과', 3), ('복숭아', 2), ('꿀', 2), ('미네랄', 2)]),
    # Sparkling
    (r'샴페인|샹파뉴|champagne|크뤼그|돔\s*페리뇽|볼랭저|루이\s*로드레|뵈브\s*클리코|모엣|파이퍼',
     [1, 5, 1, 3, 5], [('레몬', 3), ('사과', 3), ('빵', 3), ('아몬드', 2)]),
    (r'크레망|cremant|프란차코르타|franciacorta|까바|카바|cava',
     [1, 4, 1, 2, 3], [('사과', 3), ('레몬', 3), ('빵', 2), ('배', 2)]),
    (r'프로세코|prosecco',
     [2, 4, 1, 2, 2], [('배', 3), ('사과', 3), ('복숭아', 2), ('흰 꽃', 2)]),
    # Fortified / Dessert
    (r'포트|port\b|porto|타우니|루비\s*포트|마데이라',
     [5, 3, 3, 5, 5], [('포도', 3), ('자두', 3), ('초콜릿', 2), ('카라멜', 2)]),
    (r'소테른|sauternes|토카이|tokaji|아이스\s*와인|ice\s*wine|귀부|디저트',
     [5, 4, 1, 4, 5], [('꿀', 3), ('복숭아', 3), ('오렌지', 2), ('파인애플', 2)]),
    (r'셰리|쉐리|sherry|페드로\s*히메네스|올로로소|피노\s*셰리',
     [3, 3, 1, 4, 5], [('아몬드', 3), ('포도', 3), ('카라멜', 2), ('오크', 2)]),
]


def infer_wine_fallback(item, existing_aromas, existing_taste, canon):
    """Fill missing taste axes and sparse aromas for ANY wine using grapes, kind, country, and name."""
    txt = f"{item.get('kind') or ''} {item.get('grapes') or ''} {item.get('region') or ''} {item.get('name') or ''} {item.get('en') or ''}".lower()
    kind = str(item.get('kind') or '')

    matched_vec = None
    matched_aromas = None
    for pat, vec, ar in WINE_STYLE_RULES:
        if re.search(pat, txt, re.I):
            matched_vec = list(vec)
            matched_aromas = ar
            break

    if matched_vec is None:
        if '화이트' in kind:
            matched_vec = [1, 4, 1, 2, 3]
            matched_aromas = [('레몬', 2), ('사과', 2), ('복숭아', 2), ('미네랄', 1)]
        elif '스파클링' in kind:
            matched_vec = [2, 4, 1, 2, 3]
            matched_aromas = [('사과', 2), ('레몬', 2), ('빵', 2), ('흰 꽃', 1)]
        elif '로제' in kind:
            matched_vec = [2, 4, 1, 2, 3]
            matched_aromas = [('딸기', 3), ('복숭아', 2), ('장미', 2), ('자몽', 1)]
        elif '주정강화' in kind or '디저트' in kind:
            matched_vec = [5, 3, 2, 5, 4]
            matched_aromas = [('포도', 3), ('꿀', 2), ('카라멜', 2), ('자두', 2)]
        elif '내츄럴' in kind or '오렌지' in kind:
            matched_vec = [1, 4, 2, 3, 3]
            matched_aromas = [('오렌지', 2), ('사과', 2), ('허브', 2), ('흙', 2)]
        elif '논알콜' in kind:
            matched_vec = [3, 3, 1, 2, 2]
            matched_aromas = [('포도', 3), ('사과', 2), ('딸기', 2)]
        else:  # 레드와인 / 선물세트
            matched_vec = [1, 3, 3, 4, 3]
            matched_aromas = [('체리', 2), ('블랙베리', 2), ('자두', 2), ('오크', 1)]

    # Fine-tune sweetness / oak / reserve cues
    if re.search(r'스위트|sweet|돌체|dolce|세미스위트|드미섹|demi[\s-]*sec', txt, re.I):
        matched_vec[0] = max(matched_vec[0], 4)
    if re.search(r'브륏|브뤼|brut|엑스트라\s*드라이|드라이|dry', txt, re.I):
        matched_vec[0] = min(matched_vec[0], 2)
    if re.search(r'리제르바|리저브|riserva|reserva|그랑\s*크뤼|grand\s*cru|오크|oak|배럴', txt, re.I):
        matched_vec[3] = min(5, matched_vec[3] + 1)
        matched_vec[4] = min(5, matched_vec[4] + 1)

    taste = list(existing_taste) if existing_taste and len(existing_taste) == 5 else [0, 0, 0, 0, 0]
    for i in range(5):
        if not taste[i]:
            taste[i] = matched_vec[i]

    aromas = list(existing_aromas) if existing_aromas else []
    if len(aromas) < 2:
        aromas = _add_aromas(aromas, canon, matched_aromas)

    return aromas, taste


# ─── Dedicated 6-Axis Inference for the 8 New Palettes ───

def infer_vodka(aroma_pairs, canon, combined_text, name_text, abv=None):
    # Axes: [깔끔함, 부드러움, 곡물·감자, 단맛, 알코올감, 여운]
    txt = f'{combined_text} {name_text}'.lower()
    names = {canon[i]: inten for i, inten in aroma_pairs}

    clean = 4.5
    smooth = 3.5
    grain = 2.0
    sweet = 1.2
    alc = 3.5
    finish = 2.5

    flavored = bool(re.search(
        r'시트론|레몬|라임|자몽|오렌지|만다린|복숭아|피치|사과|애플|라즈베리|베리|바닐라|바니|망고|파인애플|체리|수박|배|에스프레소|카카오|citron|peach|raspberr|vanilia|apple|mango|orange|lime|berry|flavored|플레이버',
        txt,
    ))
    if flavored:
        clean -= 1.0
        sweet += 2.0
        finish += 0.8
    if re.search(r'감자|포테이토|쇼팽|룩수소바|potato|chopin', txt):
        smooth += 1.0
        grain += 1.8
        finish += 0.5
    elif re.search(r'호밀|라이|벨베디어|소비에스키|rye|belvedere', txt):
        grain += 1.5
        alc += 0.4
        finish += 0.6
    elif re.search(r'포도|시락|ciroc|grape', txt):
        smooth += 0.8
        sweet += 0.8
        grain -= 0.5
    elif re.search(r'그레이\s*구스|grey\s*goose|케텔\s*원|ketel|앱솔루트|absolut|벨루가|beluga|밀|wheat', txt):
        smooth += 0.7
        grain += 0.8

    if re.search(r'페퍼|후추|칠리|pepper|chili', txt):
        alc += 0.8
        clean -= 0.5
        finish += 0.8
    if abv and abv >= 45:
        alc += 0.8
    elif abv and abv <= 35:
        alc -= 1.0

    aromas = list(aroma_pairs)
    if len(aromas) < 2:
        defaults = [('미네랄·청량', 3), ('밀·곡물', 2)]
        if re.search(r'감자|포테이토|쇼팽|potato', txt):
            defaults = [('감자·크리미', 3), ('미네랄·청량', 2)]
        elif re.search(r'호밀|라이|벨베디어|rye|belvedere', txt):
            defaults = [('호밀·빵', 3), ('미네랄·청량', 2), ('후추', 1)]
        elif flavored:
            defaults = [('레몬', 2), ('미네랄·청량', 2)]
        aromas = _add_aromas(aromas, canon, defaults)

    return aromas, [clamp_1_5(x) for x in (clean, smooth, grain, sweet, alc, finish)]


def infer_gin(aroma_pairs, canon, combined_text, name_text, abv=None):
    # Axes: [주니퍼, 시트러스, 플로럴, 허브·스파이스, 드라이, 여운]
    txt = f'{combined_text} {name_text}'.lower()
    names = {canon[i]: inten for i, inten in aroma_pairs}

    juniper = 4.0
    citrus = 2.8
    floral = 2.0
    herb = 3.0
    dry = 4.2
    finish = 3.2

    if re.search(r'런던\s*드라이|london\s*dry|탱커레이|비피터|고든스|tanqueray|beefeater|gordon', txt):
        juniper += 0.8
        dry += 0.6
    if re.search(r'핸드릭스|hendrick|오이|장미|cucumber|rose', txt):
        floral += 1.8
        juniper -= 0.5
        herb += 0.6
    if re.search(r'로쿠|roku|키노비|ki\s*no\s*bi|유자|녹차|산초|벚꽃|사쿠라|일본', txt):
        citrus += 1.2
        floral += 1.0
        herb += 0.8
    if re.search(r'말피|malfy|블러드\s*오렌지|레몬|자몽|시트러스|citrus|orange|lemon|grapefruit', txt):
        citrus += 1.5
    if re.search(r'슬로|sloe|핑크|pink|올드\s*톰|old\s*tom|베리|딸기|라즈베리', txt):
        dry -= 2.0
        floral += 1.0
    if re.search(r'몽키\s*47|monkey\s*47|보타니스트|botanist|크래프트', txt):
        herb += 1.4
        floral += 0.8
        finish += 1.0
    if re.search(r'네이비|navy|57%', txt) or (abv and abv >= 47):
        juniper += 0.6
        finish += 0.8

    for k in ('레몬', '라임', '자몽', '오렌지', '유자'):
        if k in names:
            citrus += 0.4
    for k in ('장미', '엘더플라워', '라벤더', '녹차·산초'):
        if k in names:
            floral += 0.5
    for k in ('로즈마리', '민트', '바질·타임', '고수(코리앤더)', '카다멈·정향', '후추', '생강'):
        if k in names:
            herb += 0.3

    aromas = list(aroma_pairs)
    if len(aromas) < 2:
        defaults = [('주니퍼', 3), ('레몬', 2), ('고수(코리앤더)', 2)]
        if re.search(r'핸드릭스|hendrick', txt):
            defaults = [('오이', 3), ('장미', 3), ('주니퍼', 2)]
        elif re.search(r'로쿠|roku|키노비|ki\s*no\s*bi', txt):
            defaults = [('유자', 3), ('녹차·산초', 2), ('주니퍼', 2)]
        aromas = _add_aromas(aromas, canon, defaults)

    return aromas, [clamp_1_5(x) for x in (juniper, citrus, floral, herb, dry, finish)]


def infer_rum(aroma_pairs, canon, combined_text, name_text, abv=None):
    # Axes: [단맛, 열대과일, 바닐라·카라멜, 스파이스, 오크·숙성, 바디]
    txt = f'{combined_text} {name_text}'.lower()
    names = {canon[i]: inten for i, inten in aroma_pairs}

    sweet = 3.0
    tropical = 2.6
    vanilla = 2.8
    spice = 2.2
    oak = 2.6
    body = 3.0

    if re.search(r'화이트|실버|블랑카|블랑코|white|silver|carta\s*blanca|3\s*anos', txt):
        sweet -= 0.6
        oak = 1.0
        body = 2.0
        vanilla = 1.8
        tropical += 0.6
    if re.search(r'다크|블랙|dark|black|마이어스|크라켄|kraken|네그라', txt):
        sweet += 0.8
        oak += 1.4
        body += 1.4
        vanilla += 1.0
    if re.search(r'스파이스|spiced|캡틴\s*모건|captain\s*morgan|세일러\s*제리', txt):
        spice += 2.0
        vanilla += 1.2
        sweet += 0.8
    if re.search(r'디플로마티코|diplomatico|자카파|zacapa|돈\s*파파|don\s*papa|솔레라|solera|xo|12년|15년|18년|21년|23년|리제르바', txt):
        sweet += 1.2
        vanilla += 1.4
        oak += 1.6
        body += 1.2
    if re.search(r'자메이카|jamaica|애플턴|appleton|햄든|hampden|워시파크|오버프루프|overproof|151', txt):
        tropical += 1.8
        body += 1.0
        spice += 0.8
    if re.search(r'말리부|malibu|코코넛|파인애플', txt):
        sweet += 1.6
        tropical += 1.8
        oak = 1.0
    if re.search(r'아그리콜|agricole|카샤사|cachaca|클레망', txt):
        sweet -= 0.8
        tropical += 1.0
        spice += 0.6

    for k in ('바닐라', '카라멜·토피', '흑설탕', '꿀'):
        if k in names:
            vanilla += 0.4
    for k in ('바나나', '파인애플', '코코넛', '망고'):
        if k in names:
            tropical += 0.5
    for k in ('시나몬', '정향·육두구', '생강'):
        if k in names:
            spice += 0.5

    aromas = list(aroma_pairs)
    if len(aromas) < 2:
        defaults = [('사탕수수·당밀', 3), ('바닐라', 2), ('카라멜·토피', 2)]
        if oak >= 4:
            defaults = [('오크·나무', 3), ('카라멜·토피', 3), ('바닐라', 2), ('건포도·건과일', 2)]
        elif oak <= 1.5:
            defaults = [('사탕수수·당밀', 3), ('라임·시트러스', 2), ('바나나', 1)]
        aromas = _add_aromas(aromas, canon, defaults)

    return aromas, [clamp_1_5(x) for x in (sweet, tropical, vanilla, spice, oak, body)]


def infer_tequila(aroma_pairs, canon, combined_text, name_text, abv=None):
    # Axes: [아가베, 시트러스, 스모크, 스파이시, 오크·바닐라, 여운]
    txt = f'{combined_text} {name_text}'.lower()
    names = {canon[i]: inten for i, inten in aroma_pairs}

    agave = 4.2
    citrus = 3.0
    smoke = 1.4
    spicy = 2.8
    oak = 1.8
    finish = 3.2

    is_mezcal = bool(re.search(r'메즈칼|메스칼|mezcal|에스파딘|espadin|토발라', txt))
    if is_mezcal:
        smoke = 4.4
        agave = 4.4
        spicy += 0.6
        finish += 1.0
    if re.search(r'블랑코|실버|플라타|blanco|silver|plata', txt):
        agave = 4.6
        citrus += 1.0
        oak = 1.0
    elif re.search(r'레포사도|reposado|골드|gold', txt):
        oak = 3.0
        agave = 4.0
        finish += 0.4
    elif re.search(r'엑스트라\s*아녜호|extra\s*anejo', txt):
        oak = 4.8
        agave = 3.4
        citrus -= 0.8
        finish = 4.6
    elif re.search(r'아녜호|아네호|anejo|añejo', txt):
        oak = 4.2
        agave = 3.6
        finish += 0.8
    if re.search(r'크리스탈리노|cristalino', txt):
        oak = 3.4
        citrus += 0.4
        spicy -= 0.4

    if '스모크·화덕' in names:
        smoke = max(smoke, 3.8)
    if '바닐라' in names or '카라멜' in names or '오크·나무' in names:
        oak += 0.5
    if '후추·칠리' in names:
        spicy += 0.6

    aromas = list(aroma_pairs)
    if len(aromas) < 2:
        if is_mezcal:
            defaults = [('스모크·화덕', 3), ('구운 아가베', 3), ('미네랄·소금', 2)]
        elif oak >= 3.5:
            defaults = [('구운 아가베', 3), ('바닐라', 3), ('오크·나무', 2), ('카라멜', 2)]
        elif oak >= 2.5:
            defaults = [('구운 아가베', 3), ('바닐라', 2), ('라임', 2)]
        else:
            defaults = [('구운 아가베', 3), ('라임', 3), ('후추·칠리', 2)]
        aromas = _add_aromas(aromas, canon, defaults)

    return aromas, [clamp_1_5(x) for x in (agave, citrus, smoke, spicy, oak, finish)]


def infer_brandy(aroma_pairs, canon, combined_text, name_text, abv=None):
    # Axes: [건과일, 플로럴, 오크·바닐라, 스파이스, 바디, 여운]
    txt = f'{combined_text} {name_text}'.lower()
    names = {canon[i]: inten for i, inten in aroma_pairs}

    fruit = 3.5
    floral = 2.6
    oak = 3.2
    spice = 2.8
    body = 3.4
    finish = 3.6

    is_calvados = bool(re.search(r'깔바도스|칼바도스|calvados|사과\s*브랜디', txt))
    is_clear = bool(re.search(r'피스코|pisco|그라파|grappa|오드비|eau\s*de\s*vie', txt))

    if is_clear:
        floral += 1.2
        oak = 1.2
        body = 2.4
        fruit = 3.2
    elif is_calvados:
        fruit = 4.2
        floral += 0.6
    if re.search(r'\bxo\b|엑스오|엑스트라|extra|파라디|paradis|루이\s*13|hors|20년|25년|30년', txt):
        fruit += 1.0
        oak += 1.3
        spice += 1.4
        body += 1.2
        finish = 5.0
    elif re.search(r'vsop|나폴레옹|napoleon|리제르바|12년|15년', txt):
        fruit += 0.5
        oak += 0.6
        spice += 0.6
        body += 0.5
        finish += 0.6
    elif re.search(r'\bvs\b|브이에스', txt):
        floral += 0.6
        oak -= 0.4
        body -= 0.4

    if '건포도·건과일' in names or '자두·프룬' in names:
        fruit += 0.4
    if '가죽' in names or '시가·란시오' in names:
        spice += 0.7

    aromas = list(aroma_pairs)
    if len(aromas) < 2:
        if is_calvados:
            defaults = [('사과·배', 3), ('바닐라', 2), ('토스트 오크', 2), ('시나몬', 2)]
        elif is_clear:
            defaults = [('포도·머스캣', 3), ('흰 꽃', 2), ('오렌지필', 2)]
        elif finish >= 4.5:
            defaults = [('건포도·건과일', 3), ('토스트 오크', 3), ('바닐라', 2), ('시가·란시오', 2)]
        else:
            defaults = [('건포도·건과일', 3), ('바닐라', 2), ('토스트 오크', 2), ('오렌지필', 2)]
        aromas = _add_aromas(aromas, canon, defaults)

    return aromas, [clamp_1_5(x) for x in (fruit, floral, oak, spice, body, finish)]


def infer_liqueur(aroma_pairs, canon, combined_text, name_text, abv=None):
    # Axes: [당도, 과일·꽃, 허브·비터, 크림·디저트, 알코올감, 여운]
    txt = f'{combined_text} {name_text}'.lower()
    names = {canon[i]: inten for i, inten in aroma_pairs}

    sweet = 3.8
    fruit = 2.8
    bitter = 1.6
    dessert = 1.8
    alc = 2.2
    finish = 2.8

    if re.search(r'캄파리|아페롤|예거|샤르트뢰즈|페르넷|아마로|베네딕틴|압생트|버무스|베르무트|비터|campari|aperol|jager|chartreuse|amaro|vermouth|bitter|absinthe', txt):
        bitter = 4.4
        sweet = 2.4 if '아페롤' not in txt else 3.2
        alc = 3.4
        finish = 4.0
    elif re.search(r'베일리스|깔루아|칼루아|아마레또|디사론노|프란젤리코|모차르트|고디바|크림|커피|에스프레소|초콜릿|카카오|우유|밀크|baileys|kahlua|amaretto|frangelico|cream|coffee|chocolate', txt):
        dessert = 4.6
        sweet = 4.5
        fruit = 1.4
        finish = 3.6
    elif re.search(r'복숭아|피치|오렌지|쿠앵트로|트리플섹|그랑마니에|미도리|멜론|리몬첼로|레몬|유자|카시스|딸기|체리|리치|말리부|코코넛|자몽|사과|망고|엘더플라워|생제르맹', txt):
        fruit = 4.5
        sweet = 4.2
    elif re.search(r'하이볼|highball|짐빔\s*하이볼|산토리\s*하이볼|캔|rtd', txt):
        sweet = 2.4
        alc = 1.6
        finish = 2.2

    if abv is not None:
        if abv >= 40:
            alc = max(alc, 4.2)
        elif abv >= 30:
            alc = max(alc, 3.2)
        elif abv <= 15:
            alc = min(alc, 1.8)

    aromas = list(aroma_pairs)
    if len(aromas) < 2:
        if bitter >= 4:
            defaults = [('약초·비터', 3), ('오렌지', 2), ('아니스·감초', 2)]
        elif dessert >= 4:
            defaults = [('크림·우유', 3), ('바닐라', 2), ('초콜릿·카카오', 2)]
        else:
            defaults = [('오렌지', 2), ('복숭아', 2), ('바닐라', 1)]
        aromas = _add_aromas(aromas, canon, defaults)

    return aromas, [clamp_1_5(x) for x in (sweet, fruit, bitter, dessert, alc, finish)]


def infer_beer(aroma_pairs, canon, combined_text, name_text, kind_text='', abv=None):
    # Axes: [홉·향, 쓴맛, 몰트·고소함, 산미, 탄산·청량, 바디]
    txt = f'{kind_text} {combined_text} {name_text}'.lower()

    hop = 2.4
    bitter = 2.2
    malt = 2.8
    sour = 1.2
    fizz = 3.8
    body = 2.4

    if re.search(r'ipa|인디아\s*페일|네이파|neipa|헤이지|hazy|더블\s*ipa|dipa', txt):
        hop = 4.8
        bitter = 4.2 if '헤이지' not in txt and 'neipa' not in txt else 3.0
        body = 3.4
        fizz = 3.2
    elif re.search(r'페일\s*에일|pale\s*ale|에일|ale', txt):
        hop = 3.6
        bitter = 3.2
        malt = 3.2
        body = 3.0
    elif re.search(r'스타우트|포터|stout|porter|기네스|guinness|흑맥주|임페리얼|다크|둔켈|슈바르츠', txt):
        hop = 2.0
        bitter = 3.4
        malt = 4.8
        fizz = 2.4
        body = 4.6
    elif re.search(r'바이젠|밀맥주|윗비어|블랑|블랑쉬|호가든|에델바이스|파울라너|weizen|wheat|witbier|blanc|hefe', txt):
        hop = 2.8
        bitter = 1.6
        malt = 3.4
        sour = 2.0
        fizz = 4.0
        body = 3.0
    elif re.search(r'사워|고제|람빅|크릭|괴즈|sour|gose|lambic|kriek|프루트|베리', txt):
        hop = 2.2
        bitter = 1.4
        malt = 2.0
        sour = 4.6
        fizz = 4.0
        body = 2.2
    elif re.search(r'사이더|시드르|cider|cidre|애플', txt):
        hop = 1.4
        bitter = 1.2
        malt = 1.4
        sour = 3.6
        fizz = 4.4
        body = 2.0
    elif re.search(r'벨지안|트리펠|두벨|쿼드루펠|트래피스트|세종|belgian|tripel|dubbel|quad|saison', txt):
        hop = 3.0
        bitter = 2.6
        malt = 4.2
        body = 4.2
        fizz = 3.8
    elif re.search(r'필스너|pilsner|pils|우르켈', txt):
        hop = 3.2
        bitter = 3.2
        malt = 3.0
        fizz = 4.4
        body = 2.2
    else:  # 라거 / 발포주 / 논알콜
        hop = 2.0
        bitter = 2.0
        malt = 2.6
        fizz = 4.6
        body = 2.0

    aromas = list(aroma_pairs)
    if len(aromas) < 2:
        if hop >= 4:
            defaults = [('자몽·시트러스', 3), ('망고·열대과일', 3), ('솔잎·허브', 2)]
        elif malt >= 4.5:
            defaults = [('커피·에스프레소', 3), ('초콜릿·카카오', 3), ('카라멜·토피', 2)]
        elif sour >= 4:
            defaults = [('베리·체리', 3), ('자몽·시트러스', 2)]
        elif re.search(r'사이더|cider|cidre', txt):
            defaults = [('사과·배', 3), ('꿀', 2)]
        elif re.search(r'바이젠|밀맥주|윗비어|블랑|호가든|weizen|wheat|blanc', txt):
            defaults = [('바나나', 3), ('정향·스파이스', 2), ('자몽·시트러스', 2)]
        else:
            defaults = [('몰트·곡물', 3), ('빵·비스킷', 2), ('꽃·플로럴', 1)]
        aromas = _add_aromas(aromas, canon, defaults)

    return aromas, [clamp_1_5(x) for x in (hop, bitter, malt, sour, fizz, body)]


def infer_korean(aroma_pairs, canon, combined_text, name_text, kind_text='', abv=None):
    # Axes: [단맛, 산미, 곡물·누룩, 깔끔함, 바디, 여운]
    txt = f'{kind_text} {combined_text} {name_text}'.lower()

    sweet = 2.6
    acid = 2.4
    grain = 3.4
    clean = 3.4
    body = 2.8
    finish = 3.0

    if re.search(r'증류|소주|화요|일품진로|안동소주|문배주|원소주|이강주|고구마\s*소주|보리\s*소주|soju', txt) or kind_text in ('증류주', '일본식 소주'):
        sweet = 1.8
        acid = 1.4
        grain = 3.2
        clean = 4.4
        body = 2.8
        finish = 3.6
        if re.search(r'오크|배럴|숙성|xp|oak|41|53', txt):
            grain += 0.6
            body += 1.0
            finish += 1.0
            clean -= 0.6
    elif re.search(r'막걸리|탁주|생막걸리|동동주|발효주', txt) or kind_text == '발효주':
        sweet = 3.4
        acid = 3.4
        grain = 4.4
        clean = 2.2
        body = 4.0
        finish = 3.0
    elif re.search(r'약주|청주|백세주|법주|한산소곡주|면천두견주', txt) or kind_text in ('약주', '청주'):
        sweet = 2.8
        acid = 2.6
        grain = 3.8
        clean = 3.8
        body = 2.8
        finish = 3.4
    elif re.search(r'미드|벌꿀|꿀술|mead', txt) or kind_text == '미드':
        sweet = 4.4
        acid = 2.8
        grain = 1.4
        clean = 3.4
        body = 3.4
        finish = 3.8
    elif re.search(r'복분자|오미자|매실|유자|사과|복숭아|자두|머루|과실', txt) or kind_text == '과일':
        sweet = 4.0
        acid = 3.6
        grain = 1.6
        clean = 3.4
        body = 3.0
        finish = 3.2

    aromas = list(aroma_pairs)
    if len(aromas) < 2:
        if kind_text in ('증류주', '일본식 소주') or re.search(r'소주|화요|안동|문배|원소주', txt):
            if re.search(r'오크|배럴|숙성|xp|oak', txt):
                defaults = [('오크·바닐라', 3), ('갓 지은 밥', 2), ('견과류·밤', 2)]
            else:
                defaults = [('갓 지은 밥', 3), ('미네랄', 2), ('배·사과', 2)]
        elif kind_text == '발효주' or re.search(r'막걸리|탁주', txt):
            defaults = [('갓 지은 밥', 3), ('누룩', 3), ('요거트·유산균', 2)]
        elif kind_text == '미드' or '미드' in txt:
            defaults = [('꿀', 3), ('국화·흰 꽃', 2), ('배·사과', 2)]
        elif kind_text in ('약주', '청주'):
            defaults = [('갓 지은 밥', 3), ('누룩', 2), ('배·사과', 2), ('국화·흰 꽃', 1)]
        else:
            defaults = [('갓 지은 밥', 2), ('배·사과', 2), ('꿀', 2)]
        aromas = _add_aromas(aromas, canon, defaults)

    return aromas, [clamp_1_5(x) for x in (sweet, acid, grain, clean, body, finish)]


def ensure_whisky_aromas(aroma_pairs, canon, name_text):
    if len(aroma_pairs) >= 2:
        return aroma_pairs
    txt = (name_text or '').lower()
    if re.search(r'피트|아일라|라프로익|아드벡|라가불린|탈리스커|스모키|peat|islay|laphroaig|ardbeg|lagavulin', txt):
        defaults = [('피트 스모크', 3), ('요오드·정로환', 2), ('바다소금', 2)]
    elif re.search(r'셰리|쉐리|올로로소|px|맥캘란|글렌드로낙|글렌알라키|sherry|macallan', txt):
        defaults = [('건포도·셰리', 3), ('초콜릿', 2), ('토스트 오크', 2), ('시나몬', 2)]
    elif re.search(r'버번|라이|메이커스|버팔로|와일드\s*터키|짐빔|잭\s*다니엘|우드포드|노브크릭|bourbon|rye', txt):
        defaults = [('바닐라', 3), ('카라멜', 3), ('토스트 오크', 2), ('시나몬', 2)]
    else:
        defaults = [('몰트·곡물', 2), ('바닐라', 2), ('꿀', 2), ('사과·배', 2)]
    return _add_aromas(aroma_pairs, canon, defaults)


def ensure_sake_aromas(aroma_pairs, canon, name_text, kind_text=''):
    if len(aroma_pairs) >= 2:
        return aroma_pairs
    txt = f'{kind_text} {name_text}'.lower()
    if re.search(r'중국술|백주|고량주|마오타이|우량예|연태|수정방|baijiu', txt):
        defaults = [('파인애플', 3), ('배', 2), ('향신료', 2), ('갓 지은 밥', 2)]
    elif re.search(r'다이긴조|다이긴죠|긴조|긴죠|daiginjo|ginjo', txt):
        defaults = [('멜론', 3), ('청사과', 3), ('배', 2), ('흰 꽃', 2)]
    elif re.search(r'니고리|nigori', txt):
        defaults = [('요거트', 3), ('갓 지은 밥', 2), ('멜론', 2)]
    else:
        defaults = [('갓 지은 밥', 3), ('누룩(코지)', 2), ('청사과', 2)]
    return _add_aromas(aroma_pairs, canon, defaults)
