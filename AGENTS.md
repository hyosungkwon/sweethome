# AGENTS.md — SweetHome 작업 규칙

이 저장소에서 작업하는 **모든 AI 에이전트(Antigravity `agy`, Gemini, Claude 등)** 는 아래 규칙을 매 작업마다 예외 없이 따릅니다.

---

## 0. 작업 시작 전 필수 독서

파일을 열거나 수정하기 전에 **이 순서로** 읽습니다.

1. `README.md` — 현재 구현된 기능, 구조, 실행 방법
2. `ROADMAP.md` — 마스터 기획서 및 단계별 작업 우선순위
3. `AGENTS.md` (이 문서) — 버전·검증·보안·커밋 규칙

- **공유 아이디어·도구 문서**: 새 자동화·AI 도구·공통 규칙을 참고하거나 추가할 때는 비공개 저장소 `hyosungkwon/n8n-backup`의 `ideas/`를 읽습니다
  (로컬 사본이 없으면 `git clone https://github.com/hyosungkwon/n8n-backup`, 있으면 `git pull`).
  - **`ideas/master-role-and-architecture.md`** — 피클(최소화)·PC Gemini/24시간 PC(최대화)·NAS n8n·효성님 4주체 역할 구분과 프로젝트별 적용 맵. **"이 일은 누가 하지?"가 헷갈리면 이 문서가 기준**입니다.
  - **`ideas/ai-tools-and-automation.md`** — AI 도구·자동화 아이디어 카탈로그와 적용 방안(어느 기계에 올릴지).
  - **`ideas/README.md`** — 위 둘의 색인·상태 표. 적용 결과와 새 아이디어는 그 문서 §3 규칙대로 반영합니다.
- **UI(`frontend/src/`)를 바꾸면 커밋 전에 `npx impeccable detect`를 돌립니다** (`GEMINI_NEXT_TASKS.md` 작업 8).
- 다음 작업은 `ROADMAP.md` §3(Phase 8~10)에서 순차적으로 진행합니다.
- 지역 규제/LTV 규칙 등 핵심 도메인 상수는 중복 정의하지 않고 단일 소스(`backend/services/region_rules.py` 등)에서 관리합니다.

---

## 1. 작업 시작 전 (필수)

```bash
git pull --rebase
```

- 작업 트리가 깨끗한 상태에서 시작하는 것이 원칙입니다.

---

## 2. 보안 및 금지 사항 (절대 준수)

- **절대 커밋 금지**: `backend/.env`, `backend/database.db`, 실제 API 키(`MOLIT_API_KEY`), 텔레그램 봇 토큰/Chat ID, `venv/`, `node_modules/`
- 새 환경변수가 필요하면 반드시 `backend/.env.example`에 예시 키만 추가합니다.
- 공개 저장소이므로 개인 정보(전화번호, 개인 서버 주소, 하드코딩된 토큰)를 코드·문서·테스트에 남기지 않습니다.

---

## 3. 작업 → 검증 → 커밋 · 푸시

### ① 버전 관리
- 버그 수정·문구·스타일: 패치 (`1.0.0` → `1.0.1`)
- 새 기능·Phase 단위 개선: 마이너 (`1.0.x` → `1.1.0`)
- 구조 개편: 메이저
- 백엔드 `backend/main.py`의 `version` 및 `README.md` 변경 이력을 함께 갱신합니다.
- 문서(`ROADMAP.md`, `AGENTS.md`, `GEMINI.md`)만 수정한 경우에는 버전을 올리지 않아도 됩니다.

### ② 검증
- **Backend 변경 시**: Python 구문/임포트 검사 및 핵심 서비스 단위 테스트(또는 직접 호출 검증) 통과 확인
- **Frontend 변경 시**: `npm run build` 성공 및 에러 0건 확인 (필요 시 `vite` 프리뷰로 화면/콘솔 에러 0건 확인)
- **Git 상태 점검**: `git status`로 `.env`나 `*.db` 파일이 스테이징되지 않았는지 반드시 확인

### ③ 커밋 · 푸시

```bash
git add -A
git commit -m "fix(v1.1.0): 변경 요약"
git push origin main
```

- 커밋 메시지 형식: `feat(vX.Y.Z): ...` / `fix(vX.Y.Z): ...` / `polish(vX.Y.Z): ...` / `docs: ...` / `chore: ...`
- 완료 보고에 **버전 / 검증 결과 / 커밋 해시**를 명시합니다.
