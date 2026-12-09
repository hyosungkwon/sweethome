# GEMINI.md — SweetHome (Gemini / Antigravity CLI 작업 지침)

> 이 파일은 Gemini CLI · Antigravity(`agy`)가 이 저장소에서 작업할 때 읽는 빠른 실행 지침입니다.
> 상세 규칙은 `AGENTS.md`와 동일합니다.

---

## 0. 시작하기 전에 — 이 순서로 읽기

```text
README.md   → 현재 기능 · 기술 스택 · 실행 방법
ROADMAP.md  → 구현 현황 · 다음 작업 (Phase 8~10)
AGENTS.md   → 보안 · 버전 · 검증 · 커밋 규칙
```

- **공유 아이디어·도구 문서**: 새 자동화·AI 도구·공통 규칙을 참고하거나 추가할 때는 비공개 저장소 `hyosungkwon/n8n-backup`의 `ideas/`를 읽는다
  (로컬 사본이 없으면 `git clone https://github.com/hyosungkwon/n8n-backup`, 있으면 `git pull`).
  - **`ideas/master-role-and-architecture.md`** — 피클(최소화) · PC Gemini/24시간 PC(최대화) · NAS n8n · 효성님 4주체 역할 구분표와 프로젝트별 적용 맵. **"이 일은 누가 하지?"가 헷갈리면 이 문서가 기준**이다.
  - **`ideas/ai-tools-and-automation.md`** — AI 도구·자동화 아이디어 카탈로그와 적용 방안(피클 / PC Gemini / 24시간 PC / NAS n8n 중 어디에 올릴지).
  - **`ideas/README.md`** — 위 둘의 색인·상태 표. 적용 결과와 새 아이디어는 그 문서 §3 규칙대로 반영한다.
- **UI(`frontend/src/`)를 바꾸면 커밋 전에 `npx impeccable detect`를 돌린다** (`GEMINI_NEXT_TASKS.md` 작업 8·9 완료 · **작업 10에서도 필수** — exit 0 · 390px 넘침 0).
- **지금 할 작업은 `GEMINI_NEXT_TASKS.md` 작업 10**이다(10-A 24단지 통합 스크리너 → 10-B 호가 변동 이력·알리미 고도화). 작업 1~9는 완료됐다 — 다시 구현하지 않는다.

---

## 1. 프로젝트 한 줄 요약

경기도 성남시·용인시 아파트 실거래가 수집 · Prophet AI 시세 예측 · 뉴스 감성 분석 · 종합 투자 점수 · 대출/예산 시뮬레이터 · 텔레그램 알림 웹 플랫폼.

- **저장소**: https://github.com/hyosungkwon/sweethome
- **라이브 (예정)**: https://hyosungkwon.github.io/sweethome/
- **백엔드**: FastAPI + SQLAlchemy(SQLite) + APScheduler + Prophet (`backend/`)
- **프론트엔드**: React 18 + Vite 6 + Tailwind CSS + Recharts (`frontend/`)

---

## 2. 매 작업 시작

```bash
git pull --rebase
```

---

## 3. 작업 → 검증 → 커밋/푸시

1. **보안 체크**: `.env`, `database.db`, 실제 API 키가 포함되지 않았는지 확인
2. **검증**:
   - Backend: Python 임포트·유닛 검증 (`python -m py_compile ...` 및 서비스 로직 실행 테스트)
   - Frontend: `cd frontend && npm run build` 에러 0건
3. **버전·문서 갱신**: `backend/main.py` 버전, `README.md` 변경 이력, `ROADMAP.md` 체크 상태 갱신
4. **커밋·푸시**:
   ```bash
   git add -A
   git commit -m "feat(vX.Y.Z): 변경 요약"
   git push origin main
   ```
   완료 보고에 **버전 / 검증 결과 / 커밋 해시**를 포함합니다.
