# CellarNote

보틀벙커 와인의 가격, Vivino 평점, 재고를 비교하고 시음 기록을 남기는 웹 앱입니다. 운영 버전 v9의 소스 커밋 `3d3cdfc944a60cbcccde7cf2426762b3c7c480c3`을 기반으로 합니다.

## 로컬 실행

Python 3.9 이상이 설치된 환경에서 프로젝트 루트의 `와인 셀러.command`를 더블클릭해 실행합니다.

- 서버가 닫혀 있으면 `http://127.0.0.1:8000` 로컬 서버를 띄우고 브라우저를 엽니다.
- 열어 둔 CellarNote 탭을 모두 닫으면 잠시 후(약 4초) 로컬 서버도 자동으로 종료됩니다.
- 서버가 이미 실행 중인 상태에서 `와인 셀러.command`를 다시 실행하면 기존 서버 창을 먼저 열고, 백그라운드에서 `scripts/refresh_stock.py`로 재고를 갱신한 뒤 완료 시 페이지를 자동 새로고침합니다.
- 개인 시음 기록은 프로젝트 루트의 `user_data/entries/` 폴더에 JSON 파일로 개별 보관되며 `.gitignore`에 의해 Git 커밋에서 제외됩니다. 외부 폴더에 보관하려면 환경변수 `CELLARNOTE_USER_DIR`로 경로를 지정할 수 있습니다. (정적 파일 서버만 단독 실행하거나 웹 호스팅 시에는 브라우저의 IndexedDB를 사용합니다.)

수동으로 정적 파일 서버만 실행하려면 아래 명령을 사용할 수도 있습니다.

```sh
python3 -m http.server 8000 --bind 127.0.0.1 --directory dist
```

브라우저에서 http://127.0.0.1:8000 을 엽니다. 기존 브라우저 IndexedDB에 작성해 둔 기록이 있으면 `와인 셀러.command` 최초 실행 시 `user_data/entries/`로 자동 이전됩니다.

## Git 저장소 시작

```sh
git init -b main
git add .
git commit -m "Import CellarNote v9"
```

## 데이터와 갱신

- `dist/`에는 바로 서비스할 수 있는 HTML, JavaScript, CSS, 상품 이미지와 카탈로그가 있습니다.
- `data/stock.sqlite`의 `stock` 테이블에 상품 ID, 공식 상품 코드, 재고 범위, 상태, 수량, 마지막 조회 시각을 저장합니다. 수량은 전 지점 합산 목록에서 제공됩니다.
- `dist/stock.js`는 웹 화면에서 읽는 재고 데이터입니다. 기본 필터는 ‘재고 있음만’입니다.
- `scripts/refresh_stock.py`는 보틀벙커 API를 조회해 SQLite와 웹 화면용 파일을 함께 갱신합니다. 잠실점은 공식 상품 코드가 연결된 상품을 개별 조회합니다.

```sh
python3 scripts/refresh_stock.py
```

스크립트가 끝나면 페이지를 새로고침합니다. 정적 호스팅을 이용하는 경우 갱신된 dist 폴더를 다시 배포합니다.


## 인터넷 배포 (GitHub Pages + 평일 자동 재고 갱신)

저장소에 GitHub Actions 워크플로우가 포함되어 있어 무료로 인터넷에 배포할 수 있습니다.

1. GitHub 저장소 **Settings → Pages → Build and deployment → Source**를 **`GitHub Actions`**로 선택합니다.
2. `main` 브랜치에 푸시되면 `.github/workflows/deploy.yml`이 자동으로 실행되어 `https://progquartz.github.io/jamsilcellar/` 주소로 배포됩니다.
3. 한국 시간 월~금 오전 11시에 로컬 Codex가 `python3 scripts/refresh_daily.py`를 실행합니다. Mac과 Codex가 실행 중이고 네트워크에 연결되어 있어야 합니다. 기존 GitHub Actions 재고 워크플로는 보틀벙커 수동 실행용으로만 남겨 둡니다.
4. 모바일 브라우저(Safari/Chrome)에서 접속한 뒤 **‘홈 화면에 추가’**를 누르면 앱처럼 실행할 수 있습니다(PWA 지원).

## Google 드라이브 동기화 & Gemini 연동

웹 앱 우측 상단 **‘기기 동기화 ↗ → Google 드라이브’**를 통해 개인 구글 드라이브와 시음 기록을 동기화할 수 있습니다.

- 각 사용자의 Google 드라이브 `CellarNote/entries/` 폴더에 시음 기록 JSON이 개별 저장되므로 다른 사람과 데이터가 섞이지 않습니다.
- 동기화 시 `CellarNote/나의_와인_시음기록.md` 요약 문서가 자동 갱신되어, **Gemini 앱(@Google Drive)**에서 *"내 드라이브의 `나의_와인_시음기록`을 보고 와인 취향을 분석해 추천해줘"*처럼 바로 활용할 수 있습니다.
- 최초 1회 [Google Cloud Console](https://console.cloud.google.com/apis/library/drive.googleapis.com)에서 무료 **웹 애플리케이션용 OAuth 2.0 클라이언트 ID**를 발급해 입력합니다. (`dist/gdrive.js`의 `DEFAULT_GOOGLE_CLIENT_ID`에 넣어두면 모든 방문자가 입력 없이 바로 로그인·동기화 가능)

## 평일 DB 갱신 운영 기준

- main과 origin/main이 일치하고 입력 데이터, 수집 코드에 미커밋 변경이 없을 때 시작합니다. 개인 기록과 UI 변경은 배포에서 제외합니다.
- 실행 전 SQLite를 `~/.local/share/cellarnote/backups/`에 백업합니다. 갱신 성공 시 최근 10개를 보관합니다. 임시 복사본에서 보틀벙커와 데일리샷을 수집하고 상품 매칭과 향·맛 색인을 다시 만듭니다.
- 보틀벙커는 공식 와인, 코드가 연결된 잠실 상품, 기타 주류별 조회 수가 직전의 98% 이상이고 재고 판정 수가 직전 조회 수의 95% 이상이어야 합니다. 행사 API에서 와인 9,000건, 기타 주류 1,800건 이상을 받고 가격표는 11,500건 이상 갱신해야 합니다.
- 데일리샷은 실패 페이지가 없고 이번 고유 ID 수가 API 표시 건수의 97% 이상, 직전 수집분의 95% 이상이어야 합니다. 미확인 ID는 이력을 남기고 판매 목록에서 제외합니다.
- SQLite 무결성, 웹 데이터 파싱, 재고 값과 색인 ID 일치 여부를 확인합니다. 각 채널의 재고 보유 건수, 주요 테이블, 상품·오퍼 목록이 직전보다 10% 넘게 줄면 중단합니다. 맛·평점의 요청 제한은 보고하고 기존 캐시와 성공한 결과를 사용합니다.
- 스크립트는 검증 후 DB와 생성된 JS만 교체합니다. Codex가 출력된 파일만 커밋하고 main에 푸시한 뒤 해당 커밋의 Pages 배포를 확인합니다. 검증 실패 시 게시하지 않습니다.
