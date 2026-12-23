"""Build lightweight offline/static pickup store master DB (dist/stores.js).

Exports:
  - window.STORES        : Canonical store directory keyed by store ID (e.g. 'bb-2361', 'wn-*', 'hp-*')
  - window.REGION_COORDS : Seoul 25 districts + major KR province/city centroids for store-only Dailyshot fallback pins
"""
import json
from pathlib import Path

ROOT = Path(__file__).resolve().parents[1]
OUT = ROOT / 'dist' / 'stores.js'

STORES = {
    'bb-2361': {
        'id': 'bb-2361',
        'ch': 'bottlebunker',
        'chLabel': '보틀벙커',
        'code': '2361',
        'n': '보틀벙커 잠실점',
        'short': '잠실점',
        'lat': 37.5117,
        'lng': 127.0959,
        'addr': '서울 송파구 올림픽로 240 롯데마트 제타플렉스 잠실점 1층',
        'hours': '10:00 ~ 22:00 (매월 2, 4주 일요일 휴무)',
        'tel': '02-411-8000',
        'url': 'https://www.bottlebunker.co.kr/',
    },
    'bb-2201': {
        'id': 'bb-2201',
        'ch': 'bottlebunker',
        'chLabel': '보틀벙커',
        'code': '2201',
        'n': '보틀벙커 서울역점',
        'short': '서울역점',
        'lat': 37.5565,
        'lng': 126.9696,
        'addr': '서울 중구 한강대로 405 롯데마트 제타플렉스 서울역점 3층',
        'hours': '10:00 ~ 22:00 (매월 2, 4주 수요일 휴무)',
        'tel': '02-390-2595',
        'url': 'https://www.bottlebunker.co.kr/',
    },
    'bb-2726': {
        'id': 'bb-2726',
        'ch': 'bottlebunker',
        'chLabel': '보틀벙커',
        'code': '2726',
        'n': '보틀벙커 상무점',
        'short': '상무점',
        'lat': 35.1544,
        'lng': 126.8515,
        'addr': '광주 서구 시청로 40 롯데마트 맥스 상무점 1층',
        'hours': '10:00 ~ 22:00 (매월 2, 4주 일요일 휴무)',
        'tel': '062-601-2500',
        'url': 'https://www.bottlebunker.co.kr/',
    },
    # Winenara 8 Direct Pickup Stores
    'wn-bonjeom': {
        'id': 'wn-bonjeom',
        'ch': 'winenara',
        'chLabel': '와인나라',
        'n': '와인나라 본점 (충무로)',
        'short': '와인나라 본점',
        'lat': 37.5612,
        'lng': 126.9968,
        'addr': '서울 중구 퇴계로46길 23 1층',
        'hours': '11:00 ~ 21:00',
        'url': 'https://www.winenara.com/shop/company/store',
    },
    'wn-seorae': {
        'id': 'wn-seorae',
        'ch': 'winenara',
        'chLabel': '와인나라',
        'n': '와인나라 서래마을점',
        'short': '와인나라 서래',
        'lat': 37.4979,
        'lng': 126.9966,
        'addr': '서울 서초구 서래로8길 1 1층',
        'hours': '11:00 ~ 21:00',
        'url': 'https://www.winenara.com/shop/company/store',
    },
    'wn-seongsu': {
        'id': 'wn-seongsu',
        'ch': 'winenara',
        'chLabel': '와인나라',
        'n': '와인나라 성수점',
        'short': '와인나라 성수',
        'lat': 37.5471,
        'lng': 127.0439,
        'addr': '서울 성동구 뚝섬로1길 25 111~112호',
        'hours': '11:00 ~ 21:00',
        'url': 'https://www.winenara.com/shop/company/store',
    },
    'wn-songdo': {
        'id': 'wn-songdo',
        'ch': 'winenara',
        'chLabel': '와인나라',
        'n': '와인나라 송도점',
        'short': '와인나라 송도',
        'lat': 37.3926,
        'lng': 126.6406,
        'addr': '인천 연수구 센트럴로 160 1층 101~102호',
        'hours': '11:00 ~ 21:00',
        'url': 'https://www.winenara.com/shop/company/store',
    },
    'wn-cityhall': {
        'id': 'wn-cityhall',
        'ch': 'winenara',
        'chLabel': '와인나라',
        'n': '와인나라 시청점',
        'short': '와인나라 시청',
        'lat': 37.5621,
        'lng': 126.9765,
        'addr': '서울 중구 세종대로 55 부영태평빌딩 지하2층',
        'hours': '11:00 ~ 21:00',
        'url': 'https://www.winenara.com/shop/company/store',
    },
    'wn-yongsan': {
        'id': 'wn-yongsan',
        'ch': 'winenara',
        'chLabel': '와인나라',
        'n': '와인나라 신용산점',
        'short': '와인나라 신용산',
        'lat': 37.5287,
        'lng': 126.9686,
        'addr': '서울 용산구 한강대로 100 아모레퍼시픽 지하1층',
        'hours': '11:00 ~ 21:00',
        'url': 'https://www.winenara.com/shop/company/store',
    },
    'wn-apgujeong': {
        'id': 'wn-apgujeong',
        'ch': 'winenara',
        'chLabel': '와인나라',
        'n': '와인나라 압구정점',
        'short': '와인나라 압구정',
        'lat': 37.5256,
        'lng': 127.0282,
        'addr': '서울 강남구 논현로175길 6 1층',
        'hours': '11:00 ~ 21:00',
        'url': 'https://www.winenara.com/shop/company/store',
    },
    'wn-coex': {
        'id': 'wn-coex',
        'ch': 'winenara',
        'chLabel': '와인나라',
        'n': '와인나라 코엑스점',
        'short': '와인나라 코엑스',
        'lat': 37.5103,
        'lng': 127.0588,
        'addr': '서울 강남구 테헤란로87길 46 오크우드호텔 컨벤션별관 지하1층',
        'hours': '11:00 ~ 21:00',
        'url': 'https://www.winenara.com/shop/company/store',
    },
}

REGION_COORDS = {
    # Seoul 25 districts
    '서울 강남구': [37.5172, 127.0473],
    '서울 강동구': [37.5301, 127.1238],
    '서울 강북구': [37.6396, 127.0257],
    '서울 강서구': [37.5509, 126.8495],
    '서울 관악구': [37.4784, 126.9516],
    '서울 광진구': [37.5385, 127.0823],
    '서울 구로구': [37.4954, 126.8874],
    '서울 금천구': [37.4569, 126.8955],
    '서울 노원구': [37.6542, 127.0568],
    '서울 도봉구': [37.6688, 127.0471],
    '서울 동대문구': [37.5744, 127.0396],
    '서울 동작구': [37.5124, 126.9393],
    '서울 마포구': [37.5663, 126.9019],
    '서울 서대문구': [37.5791, 126.9368],
    '서울 서초구': [37.4837, 127.0324],
    '서울 성동구': [37.5633, 127.0369],
    '서울 성북구': [37.5894, 127.0167],
    '서울 송파구': [37.5145, 127.1059],
    '서울 양천구': [37.5169, 126.8664],
    '서울 영등포구': [37.5264, 126.8962],
    '서울 용산구': [37.5326, 126.9906],
    '서울 은평구': [37.6027, 126.9291],
    '서울 종로구': [37.5730, 126.9794],
    '서울 중구': [37.5641, 126.9979],
    '서울 중랑구': [37.6066, 127.0927],
    # Major regions / cities
    '서울': [37.5665, 126.9780],
    '경기': [37.4138, 127.5183],
    '인천': [37.4563, 126.7052],
    '부산': [35.1796, 129.0756],
    '대구': [35.8714, 128.6014],
    '대전': [36.3504, 127.3845],
    '광주': [35.1595, 126.8526],
    '울산': [35.5384, 129.3114],
    '세종': [36.4800, 127.2890],
    '강원': [37.8228, 128.1555],
    '충북': [36.6357, 127.4917],
    '충남': [36.5184, 126.8000],
    '전북': [35.7175, 127.1530],
    '전남': [34.8679, 126.9910],
    '경북': [36.4919, 128.8889],
    '경남': [35.4606, 128.2132],
    '제주': [33.4996, 126.5312],
}


def build():
    content = (
        'window.STORES=' + json.dumps(STORES, ensure_ascii=False, separators=(',', ':')) + ';\n'
        'window.REGION_COORDS=' + json.dumps(REGION_COORDS, ensure_ascii=False, separators=(',', ':')) + ';\n'
    )
    OUT.write_text(content, encoding='utf-8')
    print(f'Wrote {OUT} ({len(content)} bytes, {len(STORES)} stores, {len(REGION_COORDS)} regions)')


if __name__ == '__main__':
    build()
