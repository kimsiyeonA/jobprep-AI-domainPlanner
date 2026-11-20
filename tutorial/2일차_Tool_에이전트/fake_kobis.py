"""연습용 KOBIS 응답 — 키 · 네트워크 없이 Tool 과 에이전트를 돌려 볼 때 쓴다

    python step2_tools.py --fake     처럼 --fake 를 붙이면 install() 이 불린다

requests.get 을 가로채 영화 세 편(영화 A · B · C)만 돌려준다.
영화 C 는 러닝타임이 비어 있다 (NO_RUNTIME 을 보려고 일부러 비웠다).
진짜 KOBIS 응답의 모양만 흉내 낸 소품이다. 과제 코드에는 넣지 않는다.
"""
import os

import requests

FAKE_KEY = "SECRETKEY123"
MOVIES = {"20112207": ("영화 A", "132"), "20223278": ("영화 B", "141"), "20240001": ("영화 C", "")}


class _Response:
    def __init__(self, body, code=200):
        self.body, self.status_code = body, code

    def raise_for_status(self):
        if self.status_code >= 400:
            raise requests.HTTPError(f"{self.status_code} Error for url: http://x/?key={FAKE_KEY}&d=1")

    def json(self):
        return self.body


def fake_get(url, params=None, timeout=None):
    params = params or {}
    if params.get("key") != FAKE_KEY:
        return _Response({"faultInfo": {"message": "유효하지않은 키값입니다."}})
    if "searchMovieInfo" in url:
        m = MOVIES.get(params.get("movieCd"))
        return _Response({"movieInfoResult": {"movieInfo": {"movieNm": m[0], "showTm": m[1]} if m else {}}})
    if "searchDailyBoxOffice" in url:
        return _Response({"boxOfficeResult": {"dailyBoxOfficeList": [
            {"movieCd": c, "movieNm": v[0]} for c, v in MOVIES.items()]}})
    return _Response({}, 500)


def install():
    os.environ["KOBIS_API_KEY"] = FAKE_KEY      # 진짜 키 대신 연습용 키
    requests.get = fake_get
