# 실행 로그 샘플 (11/20 실제 API · GMS)

`backend/scripts/export_run_logs.py` 로 DB 에서 그대로 내보낸 것 — 한 실행마다 `<id>.md`(사람이 읽는 표 · 요약) · `<id>.json`(원본 이벤트, 키는 가린 값).
로그는 수정하지 않았다 (F3014). 어떤 화면에서 나온 실행인지는 [검증 결과](../검증_결과.md) 2장.

| 파일 (id) | 시나리오 | 요청 | 결과 |
|---|---|---|---|
| `run-1120-150945-75fe` | **S1 대표 요청 · 전체 실행 로그** | 정보통신 · 신입 · 정규직 · 마감 7일+ | 3건 통과 · Tool 6 · LLM 7 · 13.4초 |
| `run-1120-155010-8c10` | **S2 재계획 사례** | 정보통신 · 신입 · 부산 · 정규직 → 0건 → 지역 넓히기 | 재계획 1 (부산 → 전국) · 3건 통과 · Tool 7 · 13.7초 |
| `run-1120-151608-5af0` | S2 재계획 사례 | 정보통신 · 신입 · 전남 · 정규직 · 14일+ → 0건 → 지역 넓히기 | 재계획 1 (전남 → 전국) · 2건 통과 · Tool 5 |
| `run-1120-152321-85ff` | **S4 Tool 하나 실패** | 경영·회계·사무 · 신입 · 정규직 (`BIZ_KEY` 비움) | 4건 통과 · `get_institution_info` 3번 `API_KEY_MISSING` · 오류 3 |
| `run-1120-151132-d014` | **S5 Tool 불필요** | 공고 질문 (한국원자력안전기술원) | Tool 0 · 공고 자료만 근거로 답 |
| `run-1120-152204-47dd` | S6 키 누락 | 정보통신 · 신입 · 부산 · 정규직 (`RECRUITMENT_KEY` 비움) | `API_KEY_MISSING` · 재계획 없이 멈춤 · Tool 1 |
| `run-1120-151931-6280` | (예비) 결과 있는 공고 찾기 | 정보통신 · 신입 | 성공 · Tool 7 |

S3(상한 도달)은 `python scripts/run_agent.py --events` 의 '재계획' 출력을 [검증 결과](../검증_결과.md) 2-2 에 그대로 옮겼다 (스크립트 실행은 DB 에 저장하지 않음).

다시 내보내기 (backend 폴더):

```bash
python scripts/export_run_logs.py --list --limit 60        # id 찾기
python scripts/export_run_logs.py run-1120-150945-75fe …   # 고른 실행만
python scripts/export_run_logs.py --replan                 # 재계획이 있었던 실행만
```
