"""[강사용] 2일차 — Tool 만들기 (Movie Planner 축소판) 

실행:
    python step2_tools.py            .env 의 KOBIS_API_KEY 로 진짜 KOBIS 를 부른다
    python step2_tools.py --fake     키 · 네트워크 없이 연습용 응답으로 (fake_kobis.py)

이 파일의 순서 (슬라이드의 ① ~ ⑥ 과 같다)
    ①   ok / fail       — 성공도 실패도 같은 모양으로 돌려주는 약속
    ②   Tool            — 이름 · 설명 · 입력 규격 · 함수를 한 묶음으로 (명함)
    ③④ call_kobis · get_movie_detail · get_box_office — 외부 API Tool 의 함수
    ⑤   scrub           — 오류 문구에서 키 가리기
    ⑥   TOOLS · catalog — 등록과, 모델에게 넘기는 목록
    맨 아래             — 정상 하나, 실패 넷을 직접 불러 보기

■ 이 파일로 보여 줄 것
  1. Tool 은 실패해도 같은 모양의 값으로 돌려준다 — 서버는 멈추지 않는다 (NF3003)
  2. 확인할 수 없는 값(러닝타임)은 채우지 않고 실패 코드로 알린다 (F3003)
  3. 오류 문구에 키가 실려 나가지 않게 값 · 이름 두 번 가린다 (NF3002)

■ 수업 흐름 (PPT 쪽 · 시각)
  ┌ ①  ok / fail         13쪽 · 09:13~09:15   같이 친다 (5줄)
  ├ ②  Tool              14쪽 · 09:15~09:19   description 은 모델이 읽는다
  ├ ③  call_kobis        15쪽 · 09:19~09:24   키 확인 · 호출 · 오류 판별을 한 곳에
  ├ ④  get_movie_detail  16쪽 · 09:24~09:29   빈 러닝타임을 채우지 않는다
  ├ 맨 아래 실패 시험           17쪽 · 09:29~09:32   python step2_tools.py --fake
  ├ ⑤  scrub             18쪽 · 09:32~09:35   강사가 가짜 키로 시연
  └ ⑥  TOOLS · catalog   19쪽 · 09:35~09:38   나쁜 설명 / 좋은 설명

■ 시연 순서
  ① (전날) 진짜 KOBIS 키로 python step2_tools.py → 정상 줄에 실제 영화가 나오는지
  ② 수업: 키가 없는 학생은 python step2_tools.py --fake — 첫 성공을 네트워크에 맡기지 않는다
  ③ 실패 시험(17쪽)은 출력 다섯 줄을 슬라이드와 한 줄씩 맞춰 읽는다

■ 비유
  Tool 은 네 칸짜리 명함, ok/fail 은 반려 사유서까지 같은 서식으로 돌려주는 창구, 빈 러닝타임 채우기는 서류 빈칸에 찍은 도장.

■ 질문 거리
  Q. 왜 예외를 그냥 던지면 안 되죠?
     → Tool 하나의 실패가 서비스 전체를 멈춘다. 값으로 돌려주면 에이전트가 다음 행동을 고를 수 있다 (F3007)
  Q. --fake 는 과제에도 쓰나요?
     → 아니요. 연습용 소품입니다. 과제는 진짜 외부 API 3종

■ 막히면
  · TypeError 가 터진다  →  함수를 직접 불렀다 → 시험은 tool.run(...) 으로
  · KeyError: 'data'  →  실패 응답을 성공처럼 읽었다 → ok 부터 본다
  · INVALID_KEY 인데 키를 넣었다  →  .env 를 실행 폴더에 두었는지, 변수 이름 오타
"""
import os
import re
import sys
from dataclasses import dataclass
from datetime import date, timedelta
from typing import Callable

import requests
from dotenv import load_dotenv

load_dotenv()             # .env 의 키를 환경변수로 읽는다

# ── ① 약속: 성공도 실패도 같은 모양 ──────────────────────────
# [설명] 성공도 실패도 '값' 으로 — 예외를 밖으로 던지지 않는다. 부르는 쪽은 ok 한 칸만 본다.
# [연결] 3일차 체크리스트 1번 '실패 응답이 정상 응답과 구분된다' 가 이 약속이다.
def ok(data):
    return {"ok": True, "data": data}

def fail(code, message):
    return {"ok": False, "error": {"code": code, "message": message}}

# ── ② Tool 명함: 이름 · 설명 · 입력 규격 · 함수 ──────────────
# [설명] 네 칸 명함. description 은 사람이 아니라 모델이 읽는다. parameters 는 JSON Schema — 어제 Pydantic 과 같은 생각.
@dataclass
class Tool:
    name: str             # 이름표
    description: str      # 언제 쓰는지 (모델이 읽는다)
    parameters: dict      # 입력 규격 (JSON Schema)
    func: Callable        # 실제로 일하는 함수

    def run(self, **kwargs):
        try:
            return self.func(**kwargs)
        # [설명] 없는 인자 · 빠진 인자 = 규약 위반 → BAD_ARGUMENT. 어제 422 와 같은 자리.
        except TypeError:
            return fail("BAD_ARGUMENT", "입력값이 규약과 다릅니다.")
        # [설명] 그 밖의 예외는 원문을 내보내지 않는다 — 키가 섞여 있을 수 있다 (⑤).
        except Exception:
            return fail("UPSTREAM_ERROR", "Tool 실행 중 오류입니다.")

# ── ③ ④ 외부 API Tool: KOBIS 호출 · 영화 상세 · 박스오피스 ──────
BASE = "http://www.kobis.or.kr/kobisopenapi/webservice/rest"

# [설명] 키 확인 · 호출 · 오류 판별을 한 곳에 모으면 Tool 마다 같은 실패 코드가 나온다.
def call_kobis(path, params):
    """(본문, 실패) 둘 중 하나를 돌려준다."""
    key = os.getenv("KOBIS_API_KEY")
    if not key:
        return None, fail("INVALID_KEY", "KOBIS_API_KEY가 없습니다.")
    try:
        res = requests.get(f"{BASE}/{path}",
                           params={"key": key, **params}, timeout=10)
        res.raise_for_status()
        body = res.json()
    except requests.RequestException as e:
        # [설명] 원문은 기록에만(그것도 가려서), 사용자에게는 정해 둔 문장만.
        print("[log]", scrub(e))                    # 원문은 기록에만
        return None, fail("UPSTREAM_ERROR", "영화 정보를 가져오지 못했습니다.")
    # [설명] KOBIS 는 키가 틀려도 200 을 준다. 본문의 faultInfo 로 판별한다.
    if "faultInfo" in body:
        return None, fail("INVALID_KEY", "KOBIS 키를 확인하세요.")
    return body, None

def get_movie_detail(movie_cd: str):
    if not movie_cd:
        return fail("BAD_ARGUMENT", "movie_cd는 필수입니다.")
    body, error = call_kobis("movie/searchMovieInfo.json", {"movieCd": movie_cd})
    if error:
        return error
    info = body.get("movieInfoResult", {}).get("movieInfo") or {}
    if not info:
        return fail("NOT_FOUND", f"{movie_cd} 영화를 찾지 못했습니다.")
    runtime = (info.get("showTm") or "").strip()
    # [설명] 핵심 한 줄 — 빈 러닝타임을 0 이나 평균으로 채우지 않는다 (F3003).
    if not runtime.isdigit():                       # 빈 값을 채우지 않는다
        return fail("NO_RUNTIME", f"{info['movieNm']}의 러닝타임 정보가 없습니다.")
    return ok({"movie_cd": movie_cd, "movie_nm": info["movieNm"],
               "show_tm": int(runtime)})

def get_box_office(target_date: str = ""):
    target = date.fromisoformat(target_date) if target_date else date.today()
    # [설명] 오늘 · 미래 날짜는 집계가 없다 → 어제로 낮추고 is_estimated 로 밝힌다 (F3002, 24쪽).
    basis = min(target, date.today() - timedelta(days=1))   # 집계는 전일까지
    body, error = call_kobis("boxoffice/searchDailyBoxOfficeList.json",
                             {"targetDt": basis.strftime("%Y%m%d"), "itemPerPage": 3})
    if error:
        return error
    items = body.get("boxOfficeResult", {}).get("dailyBoxOfficeList", [])
    if not items:
        return fail("NO_DATA", f"{basis} 집계가 없습니다.")
    return ok({"basis_date": basis.isoformat(),
               "is_estimated": basis != target,             # 추정이면 밝힌다
               "movies": [{"movie_cd": m["movieCd"], "movie_nm": m["movieNm"]}
                          for m in items]})

# ── ⑤ 키 가리기: 오류 문구에 키가 실려 나가지 않게 ───────────
PARAM = re.compile(r"(?i)\b(key|apikey|token)=([^&\s'\"]+)")

# [설명] 값으로 한 번, 이름(key= · token=)으로 한 번. 하나만 하면 샌다 (NF3002 · 체크리스트 25번).
def scrub(text) -> str:
    text = str(text)
    for secret in [os.getenv("KOBIS_API_KEY", "")]:
        if secret:
            text = text.replace(secret, "***")     # 값으로 한 번
    return PARAM.sub(lambda m: f"{m.group(1)}=***", text)  # 이름으로 한 번

# ── ⑥ 등록: 이름으로 찾는 Tool 목록 ──────────────────────────
# [설명] 등록 = 이름으로 찾는 dict 에 넣기. description 문장이 모델의 선택을 바꾼다 (19쪽).
TOOLS = {t.name: t for t in [
    Tool(name="get_box_office",
         description="관람할 영화를 아직 정하지 않았을 때 후보 영화 목록을 얻는다. "
                     "날짜(YYYY-MM-DD)를 주지 않으면 오늘 기준이다.",
         parameters={"type": "object",
                     "properties": {"target_date": {"type": "string"}}},
         func=get_box_office),
    Tool(name="get_movie_detail",
         description="영화코드(movie_cd)로 러닝타임(분)을 확인해야 할 때 쓴다. "
                     "시간 안에 볼 수 있는지 판단하기 전에 부른다.",
         parameters={"type": "object",
                     "properties": {"movie_cd": {"type": "string"}},
                     "required": ["movie_cd"]},
         func=get_movie_detail),
]}

# [설명] 모델에게는 func 를 넘기지 않는다. 이름 · 설명 · 입력 규격만.
def catalog():
    """모델에게 넘기는 것은 이름 · 설명 · 입력 규격뿐"""
    return [{"name": t.name, "description": t.description,
             "parameters": t.parameters} for t in TOOLS.values()]

if __name__ == "__main__":
    if "--fake" in sys.argv:                     # 키 · 네트워크 없이 연습할 때
        import fake_kobis; fake_kobis.install()
    tool = TOOLS["get_movie_detail"]

    def trial(name, **args):
        r = tool.run(**args)
        print(f"{r['ok']!s:<5} {name} →", r["data"] if r["ok"] else r["error"]["code"])

    box = TOOLS["get_box_office"].run()          # 정상 시험에 쓸 영화코드 — 박스오피스 1위
    code = box["data"]["movies"][0]["movie_cd"] if box["ok"] else "20112207"
    trial("정상", movie_cd=code)
    trial("빈 코드", movie_cd="")
    trial("없는 코드", movie_cd="99999999")
    # [설명] 키 없음 시험 — .env 를 고치지 않고 잠깐 비웠다가 되돌린다.
    key = os.environ.pop("KOBIS_API_KEY", "")    # 키 없음: 잠깐 비우고 부른다
    trial("키 없음", movie_cd=code)
    os.environ["KOBIS_API_KEY"] = key
    trial("모르는 인자", foo=1)


# ── 직접 바꿔 보기 ─────────────────────────────────────────
#  · 정상 시험을 박스오피스 2위 영화코드로 바꿔 보세요 → movies[1]
#  · get_movie_detail 에서 NO_RUNTIME 두 줄을 지우고 영화 C(--fake)를 부르면? → int("") 에서 예외 → UPSTREAM_ERROR. 빈칸을 숨기면 엉뚱한 곳에서 터집니다
#  · get_movie_detail 의 description 을 "영화 상세 조회 Tool" 로 바꿔 보세요 → 모델이 언제 써야 할지 알 수 있을까요?
#  (강사) 언제 시킬지: 첫째는 실패 시험이 끝난 뒤 모두에게, 둘째는 'NO_RUNTIME 이 왜 필요한가' 를 물을 때, 셋째는 등록 장에서.
