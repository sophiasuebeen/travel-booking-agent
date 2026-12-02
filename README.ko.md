# arrival

[English](README.md) | **한국어**

미국 캠퍼스로 가는 유학생의 도착 일정을 **기숙사 입주일**에 맞춰 짜 주는 AI 에이전트예요. 항공편, 입주 전 호텔 숙박, 공항에서 학교까지의 이동을 항공권 가격이 아니라 **총비용**으로 비교해요.

> 항공권이 $510 더 비싸도, 입주일 아침에 도착해서 호텔 5박을 줄이면 전체로는 $102 더 싸질 수 있어요. 항공권 검색 사이트는 이걸 보여주지 않지만, 이 에이전트는 보여줘요.

![랜딩 페이지](docs/images/landing-ko.jpg)

## 해결하려는 문제

인천에서 미국으로 가는 학생들은 학교가 정한 날짜(입주일, 입주 가능 시간, 짐 보관 수령)에 맞춰 움직여야 해요. 그런데 항공권 사이트는 항공권 가격만 최적화하고, 도착부터 입주까지의 공백은 신경 쓰지 않아요. 그래서 학생들은 항공편, 호텔, 이동 수단을 직접 하나하나 맞춰야 해요.

## 하는 일

1. 학교와 입주일을 물어봐요. 한 단계씩 진행하는 짧은 폼이나, 한국어·영어 채팅 둘 다 돼요. 출발일은 기본으로 입주일까지 7일 범위이고, 캐리어 개수, 선호 항공사, 직항에 더 낼 수 있는 금액은 선택이에요.
2. 범위 안의 모든 날짜에 대해 실제 항공편(SerpApi를 통한 Google Flights)을 검색해요. 입주에 못 맞추는 항공편은 빼고, **항공권 + 호텔 숙박 + 이동** 총액으로 순위를 매겨요.
3. 상위 추천 옆에 선호 항공사(예: 대한항공, 에어프레미아)별 최선의 항공편과 추가 비용을 같이 보여줘요.

![총비용 기준 항공편 후보](docs/images/flights-ko.png)

4. 학교까지 걸어갈 수 있는 호텔을 찾고, 공항 이동 요금을 범위로 추정해요. 캠퍼스가 공항에서 멀면 공항 셔틀버스를 권해요.
5. 총비용이 들어간 일정을 만들고, 각 판매처 링크로 넘겨줘요. 예약이나 결제는 하지 않아요.

![도착 플랜](docs/images/plan-ko.png)

6. 확정한 플랜은 **내 일정**에 저장되고, Apple 캘린더 파일(항공편, 이동, 호텔, 입주와 알림 포함)이나 Google 캘린더 링크로 추가할 수 있어요.
7. **Google로 로그인**하면 일정이 계정에 저장돼서 다른 기기에서도 볼 수 있어요. 기존 접속 코드도 그대로 쓸 수 있어요.

| 내 일정 | 로그인 |
|---|---|
| ![내 일정](docs/images/my-trips.png) | ![로그인 창](docs/images/sign-in.png) |

## 동작 방식

```
브라우저 (React)
   │  /api/*  (HttpOnly 세션 쿠키 또는 X-Access-Code)
   ▼
FastAPI ── ADK Runner ── LlmAgent (Vertex AI의 Gemini)
   │                         │ 단계별 도구 호출
   │                         ▼
   │       set_trip_details → find_flights → choose_flight → confirm_plan
   │                         │ 테스트된 순수 Python
   │                         ▼
   │       search_flights · search_hotels · estimate_ride
   │                         │
   │                 SerpApi (Redis에 6시간 캐시)
   ▼
PostgreSQL: 사용자 · ADK 세션 · 여행 정보 · 검색 기록(쿼터) · 플랜
Redis: 검색 캐시 · 로그인 세션(토큰 해시)
```

**계산은 LLM이 하지 않아요.** LLM은 대화하고, 빠진 정보를 묻고, 다음 도구를 고르고, 결과를 설명해요. 필터링, 시간대, 순위, 총액, 그리고 "항공권은 $510 더 비싸지만 호텔 5박이 줄어서 전체로 $102 저렴" 같은 한 줄 이유까지 전부 Python이 계산하고 테스트로 검증해요. 모델은 그 결과를 전달만 해요.

**로그인 토큰은 JavaScript가 볼 수 없어요.** 브라우저는 Google Identity Services에서 받은 ID 토큰을 `/api/auth/google`로 한 번 보내요. 서버가 토큰을 검증하고 허용 이메일 목록을 확인한 뒤, HttpOnly·SameSite=Lax 세션 쿠키를 설정해요. Redis에는 토큰의 해시만 저장해요. POST 요청은 허용된 출처에서 왔거나 `X-Requested-With` 헤더가 있어야 통과해요. 플랜과 대화는 로그인한 계정에 속해요.

자세한 내용은 [docs/decisions.md](docs/decisions.md)와 [docs/google-login-backend.md](docs/google-login-backend.md)에 있어요.

## 기술 스택

| 영역 | 선택 |
|---|---|
| 에이전트 | Google ADK (`LlmAgent`, `Runner`, `DatabaseSessionService`) |
| 모델 | Vertex AI(`global`)의 Gemini 3.5 Flash, thinking 낮음, 20초 타임아웃 후 재시도, 실패 시 Flash-Lite |
| API | FastAPI |
| 인증 | Google Identity Services + Redis 서버 세션 |
| 데이터 | PostgreSQL + SQLAlchemy 2 + Alembic, Redis |
| 웹 | React + TypeScript (Vite), 한국어·영어 |
| 배포 | GCP Compute Engine VM에서 docker compose로 Docker 이미지 하나 실행, Tailscale Funnel로 HTTPS |
| 테스트 | pytest 176개: 도구, 순위, LLM 없이 에이전트 도구, 캐시, DB, 인증, API |

## 로컬에서 실행

```bash
docker compose up -d                 # Postgres + Redis
cd backend
cp .env.example .env                 # SERPAPI_API_KEY, GOOGLE_CLOUD_PROJECT 입력
gcloud auth application-default login
python -m venv .venv && .venv/bin/pip install -e ".[dev]"
.venv/bin/alembic upgrade head
.venv/bin/pytest
.venv/bin/uvicorn app.main:app --reload   # API :8000

cd ../web && npm install && npm run dev   # 화면 http://localhost:5173
```

Google 로그인은 로컬에서 선택 사항이에요. 켜려면 웹 애플리케이션 유형의 OAuth 클라이언트를 만들고 JavaScript 원본에 `http://localhost`와 `http://localhost:5173`을 넣은 뒤, `backend/.env`에 `GOOGLE_CLIENT_ID`, `ALLOWED_EMAILS`, `AUTH_SESSION_TTL_SECONDS`를 설정해요([docs/google-login-backend.md](docs/google-login-backend.md) 참고).

웹 화면 없이:

```bash
python scripts/chat.py      # 모든 도구 호출을 출력하는 터미널 채팅
adk web app                 # ADK 개발 UI ("agent" 선택)
```

`USE_FIXTURES`는 SerpApi 사용 방식을 정해요. `1`은 저장된 응답만, `auto`는 저장된 게 있으면 그걸 쓰고 없으면 실제 검색, `0`은 항상 실제 검색이에요. 테스트는 항상 저장된 응답을 써요.

## 배포 (GCP VM)

```bash
# VM에서, backend/.env와 .env(POSTGRES_PASSWORD)가 있는 상태로
docker compose -f docker-compose.prod.yml up -d --build   # 시작할 때 마이그레이션 실행
sudo tailscale funnel --bg 80                              # 앱의 공개 HTTPS 주소
```

- VM의 서비스 계정에는 `roles/aiplatform.user` 권한만 있어서, 서버에 Google 키가 없어요.
- Postgres와 Redis는 compose 네트워크 밖으로 열려 있지 않고, VM의 공개 80번 포트도 닫혀 있어요. 접속은 Funnel의 HTTPS 주소로만 들어와요.
- 운영 환경에서는 `AUTH_COOKIE_SECURE=true`, `CORS_ORIGINS`를 그 HTTPS 주소로 설정하고, 그 주소를 OAuth 클라이언트의 JavaScript 원본에 추가해요.

## 한계와 다음 단계

- 캠퍼스 39곳, 인천 출발만 지원해요. 학교 추가는 `app/schools.py`에 데이터를 넣으면 돼요. 이동 요금은 실시간 요금이 아니라 공식으로 낸 추정치예요.
- 순위는 비용 우선이에요. 편의성은 학습된 선호가 아니라 직항 예산, 선호 항공사, 6시간 경유 제한으로 반영해요.
- Google 앱이 테스트 상태라 로그인은 초대된 이메일(허용 목록)만 가능해요.
- 다음: 자체 도메인, 귀국 일정(퇴거), "아낀 돈" 화면, 에이전트를 기기 내 Apple Foundation Models로 이식(도구가 이미 짧고 작은 결과만 돌려줘요).
