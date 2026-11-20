"""공고 가져오기 (링크 · PDF → 직접 추가 양식) — 가짜 사이트 · 가짜 모델."""
import base64
import io
import json

import httpx
from fastapi.testclient import TestClient

import app.api.routes.postings as route
from app.main import app
from app.services import posting_import as pi

c = TestClient(app)
OK_HOST = lambda h: True        # noqa: E731  (테스트는 이름 풀이 없이)

LD = {"@context": "https://schema.org", "@type": "JobPosting", "title": "2026 백엔드 개발자 신입 채용",
      "hiringOrganization": {"@type": "Organization", "name": "(주)가나다소프트"}, "validThrough": "2026-12-05T23:59:59",
      "employmentType": "FULL_TIME", "jobLocation": {"address": {"addressRegion": "서울특별시"}},
      "description": "<p>자격요건</p><ul><li>Java · Spring 개발 경험</li><li>정보처리기사 소지자</li></ul><p>우대사항</p><ul><li>AWS 운영 경험</li></ul>"}
PAGE = f"""<html><head><title>백엔드 개발자 | 사람인</title><meta property="og:title" content="2026 백엔드 개발자 신입 채용">
<script type="application/ld+json">{json.dumps(LD, ensure_ascii=False)}</script><script>var x=1</script></head>
<body><nav>메뉴 로그인 회원가입</nav><h1>2026 백엔드 개발자 신입 채용</h1><div>(주)가나다소프트 · 서울 강남구</div>
<div>접수기간 2026.11.20 ~ 2026.12.05</div>{'<p>회사 소개 문단입니다. 우리는 공공 데이터 플랫폼을 만듭니다.</p>' * 5}</body></html>"""


def client(handler):
    return httpx.Client(transport=httpx.MockTransport(handler), follow_redirects=False)


def test_link_jsonld_fills_form_without_model():
    res = pi.from_url("https://www.saramin.co.kr/x", None, client=client(lambda r: httpx.Response(200, html=PAGE)), check_host=OK_HOST)
    f = res["data"]["form"]
    assert res["ok"] and res["data"]["source"] == "link"
    assert f["org"] == "(주)가나다소프트" and f["title"] == "2026 백엔드 개발자 신입 채용" and f["deadline"] == "2026-12-05"
    assert f["region"] == "서울" and f["hireType"] == "정규직" and f["srcUrl"] == "https://www.saramin.co.kr/x"
    assert f["qualification"] == "Java · Spring 개발 경험\n정보처리기사 소지자" and f["pref"] == "AWS 운영 경험"
    assert res["data"]["filledBy"]["org"] == "ld" and "메뉴 로그인" not in res["data"]["excerpt"]     # nav 는 버림


def test_blocked_and_empty_and_404():
    for status, code in ((403, "FETCH_BLOCKED"), (429, "FETCH_BLOCKED"), (404, "NOT_FOUND"), (500, "UPSTREAM_ERROR")):
        res = pi.from_url("https://www.jobkorea.co.kr/x", None, client=client(lambda r, s=status: httpx.Response(s)), check_host=OK_HOST)
        assert res["error"]["code"] == code
    assert "링크로는 읽을 수 없어요" in pi.MSG["FETCH_BLOCKED"]
    js_only = "<html><body><div id=app></div><script>render()</script></body></html>"
    res = pi.from_url("https://www.jobkorea.co.kr/x", None, client=client(lambda r: httpx.Response(200, html=js_only)), check_host=OK_HOST)
    assert res["error"]["code"] == "FETCH_EMPTY" and "링크로는 읽을 수 없어요" in res["error"]["message"]


def test_private_and_bad_urls_refused_even_after_redirect():
    assert pi.from_url("http://127.0.0.1:8000/api/cases", None)["error"]["code"] == "PRIVATE_URL"
    assert pi.from_url("http://localhost/x", None)["error"]["code"] == "PRIVATE_URL"
    assert pi.from_url("file:///etc/passwd", None)["error"]["code"] == "BAD_URL"
    hop = client(lambda r: httpx.Response(302, headers={"location": "http://169.254.169.254/latest"}))
    assert pi.from_url("https://ok.example.com/a", None, client=hop,
                       check_host=lambda h: h == "ok.example.com")["error"]["code"] == "PRIVATE_URL"


def test_timeout():
    def slow(r):
        raise httpx.ReadTimeout("slow")
    assert pi.from_url("https://x.example.com", None, client=client(slow), check_host=OK_HOST)["error"]["code"] == "TIMEOUT"


class FakeModel:
    """모델이 지어낸 말(원문에 없는 기관명 · 자격 줄)은 버려지는지."""
    def structured(self, schema, prompt):
        return schema(org="한국가짜공단", title="2026 백엔드 개발자 신입 채용", deadline="2026-12-05", region="서울",
                      career="신입", hire_type="정규직", ncs="정보통신",
                      qualification=["Java · Spring 개발 경험", "박사 학위 소지자"], preference=["AWS 운영 경험"])


def test_model_lines_must_exist_in_source():
    page = PAGE.replace('<script type="application/ld+json">', '<script type="x">').replace(
        "</body>", "<h2>자격요건</h2><ul><li>Java · Spring 개발 경험</li></ul><h2>우대</h2><ul><li>AWS 운영 경험</li></ul></body>")  # 구조 정보 없이
    res = pi.from_url("https://x.example.com", FakeModel(), client=client(lambda r: httpx.Response(200, html=page)), check_host=OK_HOST)
    f = res["data"]["form"]
    assert f["org"] == "" and "org" in res["data"]["missing"]                  # 원문에 없는 기관명은 버림
    assert f["qualification"] == "Java · Spring 개발 경험"                     # 지어낸 '박사 학위' 줄은 버림
    assert f["pref"] == "AWS 운영 경험" and f["career"] == "신입" and f["ncs"] == "R600020"


def _pdf(lines):
    """글자가 든 1쪽짜리 PDF 를 직접 만든다 (reportlab 같은 추가 설치 없이)."""
    text = "BT /F1 12 Tf 72 760 Td 18 TL " + " ".join(f"({t}) Tj T*" for t in lines) + " ET"
    objs = ["<< /Type /Catalog /Pages 2 0 R >>",
            "<< /Type /Pages /Kids [3 0 R] /Count 1 >>",
            "<< /Type /Page /Parent 2 0 R /MediaBox [0 0 612 792] /Contents 4 0 R /Resources << /Font << /F1 5 0 R >> >> >>",
            f"<< /Length {len(text)} >>\nstream\n{text}\nendstream",
            "<< /Type /Font /Subtype /Type1 /BaseFont /Helvetica >>"]
    out, offs = io.BytesIO(), []
    out.write(b"%PDF-1.4\n")
    for i, o in enumerate(objs, 1):
        offs.append(out.tell())
        out.write(f"{i} 0 obj\n{o}\nendobj\n".encode())
    xref = out.tell()
    out.write(f"xref\n0 {len(objs) + 1}\n0000000000 65535 f \n".encode())
    for o in offs:
        out.write(f"{o:010d} 00000 n \n".encode())
    out.write(f"trailer\n<< /Size {len(objs) + 1} /Root 1 0 R >>\nstartxref\n{xref}\n%%EOF\n".encode())
    return out.getvalue()


def test_pdf_and_bad_file_api():
    data = _pdf(["2026 Data Center Engineer Recruitment", "Korea Data Agency", "Deadline 2026-12-10",
                 "Qualification", "- Bachelor degree in computer science", "- Linux administration experience"] + ["Notice line"] * 10)
    d = c.post("/api/postings/import/pdf", json={"filename": "a.pdf", "data": base64.b64encode(data).decode()}).json()
    assert d["ok"] and d["data"]["source"] == "pdf" and d["data"]["form"]["title"].startswith("2026 Data Center")
    assert d["data"]["form"]["deadline"] == "2026-12-10" and d["data"]["form"]["srcUrl"] == ""
    bad = c.post("/api/postings/import/pdf", json={"filename": "a.pdf", "data": base64.b64encode(b"hello").decode()})
    assert bad.status_code == 422 and bad.json()["error"]["code"] == "BAD_FILE"


def test_url_api_and_save_pdf_without_link(monkeypatch):
    monkeypatch.setitem(route.DEPS, "import_client", client(lambda r: httpx.Response(403)))
    monkeypatch.setitem(route.DEPS, "check_host", OK_HOST)
    r = c.post("/api/postings/import/url", json={"url": "https://www.jobkorea.co.kr/Recruit/GI_Read/1"})
    assert r.status_code == 422 and r.json()["error"]["code"] == "FETCH_BLOCKED"
    form = {"org": "한국데이터원", "title": "PDF 공고", "deadline": "2026-12-10", "srcUrl": "", "importSource": "pdf"}
    assert c.post("/api/postings/manual", json=form).json()["ok"] is True                # PDF 는 링크 없어도 저장
    assert c.post("/api/postings/manual", json=form | {"importSource": ""}).json()["error"]["code"] == "INVALID_INPUT"


# ── 상세요강을 따로 불러오는 사이트 (11/20 잡코리아) ──
JK_MAIN = ("<html><head><title>Java 백엔드 SW 개발 및 시스템 운영 담당자 채용(신입/경력) | 잡코리아</title></head><body>"
           "<h1>Java 백엔드 SW 개발 및 시스템 운영 담당자 채용(신입/경력)</h1><dl><dt>경력</dt><dd>신입</dd><dt>학력</dt><dd>대졸이상(졸업예정자 가능)</dd>"
           "<dt>핵심역량</dt><dd>계획성, 성실성, 꼼꼼함</dd></dl>" + "<p>기업 정보 요약 문단입니다.</p>" * 12 + "</body></html>")
JK_DETAIL = ("<html><body><h3>자격요건</h3><ul><li>· 대학졸업(2,3년)이상, 졸업 예정자 지원 가능</li><li>· Java·Spring Boot로 웹 서비스를 만들어 본 경험</li></ul>"
             "<h3>우대사항</h3><ul><li>· 전자정부 표준프레임워크 사용 경험이 있는 자</li><li>· WebSocket 등 실시간 양방향 통신 구현 경험이 있는 자</li></ul>"
             "<h3>복리후생</h3><ul><li>· 4대 보험</li></ul></body></html>")


def test_jobkorea_reads_detail_page_too():
    seen = []

    def h(r):
        seen.append(str(r.url))
        return httpx.Response(200, html=JK_DETAIL if "GI_Read_Comt_Ifrm" in str(r.url) else JK_MAIN)
    res = pi.from_url("https://www.jobkorea.co.kr/Recruit/GI_Read/50374811", None, client=client(h), check_host=OK_HOST)
    f = res["data"]["form"]
    assert any("GI_Read_Comt_Ifrm?Gno=50374811" in u for u in seen)
    assert "Java·Spring Boot로 웹 서비스를 만들어 본 경험" in f["qualification"] and "4대 보험" not in f["qualification"]
    assert "전자정부 표준프레임워크" in f["pref"] and "계획성" not in f["pref"]           # 핵심역량은 우대사항이 아님
    assert res["data"]["detailRead"] is True and res["data"]["notes"] == []


def test_same_site_iframe_followed_and_note_when_missing():
    page = PAGE.replace('<script type="application/ld+json">', '<script type="x">').replace("</body>", '<iframe src="/detail/9"></iframe></body>')
    res = pi.from_url("https://jobs.example.co.kr/view/9", None, check_host=OK_HOST,
                      client=client(lambda r: httpx.Response(200, html=JK_DETAIL) if r.url.path == "/detail/9" else httpx.Response(200, html=page)))
    assert "Java·Spring Boot" in res["data"]["form"]["qualification"]
    only = pi.from_url("https://www.jobkorea.co.kr/Recruit/GI_Read/1", None, check_host=OK_HOST,
                       client=client(lambda r: httpx.Response(403) if "Comt" in str(r.url) else httpx.Response(200, html=JK_MAIN)))
    assert only["ok"] and only["data"]["detailRead"] is False and "PDF로 채우기" in only["data"]["notes"][0]
    evil = PAGE.replace("</body>", '<iframe src="http://169.254.169.254/x"></iframe></body>')
    calls = []
    pi.from_url("https://jobs.example.co.kr/v", None, check_host=OK_HOST,
                client=client(lambda r: calls.append(str(r.url)) or httpx.Response(200, html=evil)))
    assert not any("169.254" in u for u in calls)                                     # 다른 사이트 iframe 은 따라가지 않음
