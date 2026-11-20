"""공고 가져오기 — 링크(잡코리아 · 사람인 · 기관 채용 페이지 등)나 PDF 를 읽어 '직접 추가' 양식을 채운다.

흐름: 글 얻기(링크 → HTML / PDF → 글자) → 구조 정보(JSON-LD JobPosting) → 모델이 양식 칸 채우기 → 코드 검증 → 양식 초안
- 저장은 하지 않는다. 사용자가 양식에서 확인 · 수정한 뒤 [저장]하면 기존 직접 추가(save_manual)로 저장된다.
- 모델이 채운 칸도 **원문에 실제로 있는 말만** 남긴다 (기관명 · 공고명 · 자격 줄). 선택 칸(지역 · 고용형태 · 직무)은 목록에 있는 값만.
- 사이트가 막으면(403 · 로그인 · 화면을 띄워야 내용이 나오는 페이지) 돌아가지 않고 '링크로는 읽을 수 없어요'라고 알린다.
- 보안: http/https 만, 내부망(사설 IP · localhost) 주소는 거절, 크기 · 시간 · 리디렉트 제한 (SSRF 방지).
"""
from __future__ import annotations

import base64
import io
import ipaddress
import json
import re
import socket
from datetime import date
from html.parser import HTMLParser
from urllib.parse import urljoin, urlparse

import httpx
from pydantic import BaseModel, Field

from app.tools.codes import table

MAX_HTML = 3_000_000          # 3MB
MAX_PDF = 10_000_000          # 10MB
MIN_TEXT = 150                # 이보다 짧으면 '내용이 없는 페이지'(화면을 띄워야 나오는 페이지 · 로그인 벽)
TIMEOUT = 10.0
UA = "Mozilla/5.0 (compatible; JobPrepPlanner/1.0; +single page on user request)"

MSG = {
    "BAD_URL": "http:// 또는 https:// 로 시작하는 공고 주소를 넣어 주세요.",
    "PRIVATE_URL": "내부망 주소는 읽을 수 없어요. 공개된 공고 주소를 넣어 주세요.",
    "FETCH_BLOCKED": "이 사이트는 외부에서 읽는 걸 막아 두었어요. 링크로는 읽을 수 없어요 — [직접 쓰기]나 [PDF로 채우기]를 써 주세요.",
    "FETCH_EMPTY": "로그인하거나 화면을 띄워야 내용이 나오는 페이지라 링크로는 읽을 수 없어요 — [직접 쓰기]나 [PDF로 채우기]를 써 주세요.",
    "NOT_FOUND": "공고 페이지를 찾을 수 없어요 (마감되어 내려갔거나 주소가 틀렸어요).",
    "TIMEOUT": "사이트 응답이 너무 늦어요. 잠시 뒤 다시 해 보거나 [직접 쓰기]를 써 주세요.",
    "UPSTREAM_ERROR": "사이트에서 오류가 났어요. 잠시 뒤 다시 해 보거나 [직접 쓰기]를 써 주세요.",
    "BAD_FILE": "PDF 파일만 올릴 수 있어요 (10MB 이하).",
    "PDF_NO_TEXT": "글자를 읽을 수 없는 PDF예요 (스캔한 이미지일 수 있어요). [직접 쓰기]로 채워 주세요.",
    "NO_FIELDS": "글은 읽었는데 공고 정보(기관명 · 공고명)를 찾지 못했어요. [직접 쓰기]로 채워 주세요.",
}


def _err(code: str, status: int = 422) -> dict:
    return {"ok": False, "error": {"code": code, "message": MSG[code]}, "status": status}


# ── 링크 → HTML ─────────────────────────────

def _public_host(host: str) -> bool:
    """내부망(사설 · 루프백 · 링크로컬 · 예약) 주소면 False."""
    try:
        infos = socket.getaddrinfo(host, None)
    except socket.gaierror:
        return True                     # 이름을 못 찾으면 요청에서 실패하게 둔다
    for info in infos:
        ip = ipaddress.ip_address(info[4][0])
        if ip.is_private or ip.is_loopback or ip.is_link_local or ip.is_reserved or ip.is_multicast or ip.is_unspecified:
            return False
    return True


def fetch(url: str, *, client: httpx.Client | None = None, check_host=_public_host) -> dict:
    """{ok, data:{kind:'html'|'pdf', body, url}} 또는 {ok:False, error}. 리디렉트는 주소마다 다시 검사한다."""
    own = client is None
    client = client or httpx.Client(timeout=TIMEOUT, follow_redirects=False, headers={"User-Agent": UA, "Accept-Language": "ko,en;q=0.8"})
    try:
        for _ in range(4):                                           # 리디렉트 최대 3번
            u = urlparse(url)
            if u.scheme not in ("http", "https") or not u.hostname:
                return _err("BAD_URL")
            if not check_host(u.hostname):
                return _err("PRIVATE_URL")
            try:
                with client.stream("GET", url) as r:
                    if r.status_code in (301, 302, 303, 307, 308) and r.headers.get("location"):
                        url = urljoin(url, r.headers["location"])
                        continue
                    if r.status_code in (401, 403, 406, 429, 451):
                        return _err("FETCH_BLOCKED")
                    if r.status_code in (404, 410):
                        return _err("NOT_FOUND")
                    if r.status_code >= 400:
                        return _err("UPSTREAM_ERROR")
                    ctype = r.headers.get("content-type", "").lower()
                    limit = MAX_PDF if "pdf" in ctype else MAX_HTML
                    buf = b""
                    for chunk in r.iter_bytes():
                        buf += chunk
                        if len(buf) > limit:
                            break
                    if "pdf" in ctype or buf[:5] == b"%PDF-":
                        return {"ok": True, "data": {"kind": "pdf", "body": buf, "url": url}}
                    enc = r.encoding or "utf-8"
                    return {"ok": True, "data": {"kind": "html", "body": buf.decode(enc, errors="replace"), "url": url}}
            except httpx.TimeoutException:
                return _err("TIMEOUT")
            except httpx.HTTPError:
                return _err("UPSTREAM_ERROR")
        return _err("UPSTREAM_ERROR")
    finally:
        if own:
            client.close()


class _Html(HTMLParser):
    """본문 글자 · <title> · meta(og) · JSON-LD 를 모은다. script/style/nav/footer 안의 글은 버린다."""
    SKIP = {"script", "style", "noscript", "nav", "footer", "header", "svg", "form", "button"}
    BLOCK = {"p", "div", "li", "tr", "br", "h1", "h2", "h3", "h4", "h5", "dt", "dd", "section", "article", "table"}

    def __init__(self):
        super().__init__(convert_charrefs=True)
        self.out, self.meta, self.ld, self.title, self.frames = [], {}, [], "", []
        self._skip = 0
        self._in_ld = False
        self._in_title = False

    def handle_starttag(self, tag, attrs):
        a = dict(attrs)
        if tag == "script" and (a.get("type") or "").lower() == "application/ld+json":
            self._in_ld = True
            self.ld.append("")
            return
        if tag in self.SKIP:
            self._skip += 1
        if tag == "title":
            self._in_title = True
        if tag == "iframe" and a.get("src"):
            self.frames.append(a["src"])                # 상세요강을 iframe 으로 따로 불러오는 사이트가 많다
        if tag == "meta":
            k = (a.get("property") or a.get("name") or "").lower()
            if k in ("og:title", "og:site_name", "og:description", "description", "title"):
                self.meta[k] = a.get("content") or ""
        if tag in self.BLOCK:
            self.out.append("\n")

    def handle_endtag(self, tag):
        if tag == "script" and self._in_ld:
            self._in_ld = False
            return
        if tag in self.SKIP and self._skip:
            self._skip -= 1
        if tag == "title":
            self._in_title = False
        if tag in self.BLOCK:
            self.out.append("\n")

    def handle_data(self, data):
        if self._in_ld:
            self.ld[-1] += data
        elif self._in_title:
            self.title += data
        elif not self._skip:
            self.out.append(data)


def _clean(text: str) -> str:
    lines = [re.sub(r"[ \t ]+", " ", x).strip() for x in text.splitlines()]
    out, blank = [], 0
    for x in lines:
        if not x:
            blank += 1
            if blank == 1 and out:
                out.append("")
            continue
        blank = 0
        out.append(x)
    return "\n".join(out).strip()


def _job_ld(blocks: list[str]) -> dict:
    """schema.org JobPosting (많은 채용 사이트가 페이지에 넣어 둔다)."""
    def walk(v):
        if isinstance(v, list):
            for x in v:
                yield from walk(x)
        elif isinstance(v, dict):
            if "JobPosting" in str(v.get("@type", "")):
                yield v
            for x in v.get("@graph", []) if isinstance(v.get("@graph"), list) else []:
                yield from walk(x)
    for raw in blocks:
        try:
            for jp in walk(json.loads(raw.strip())):
                return jp
        except ValueError:
            continue
    return {}


def html_to_doc(html: str) -> dict:
    p = _Html()
    p.feed(html)
    text = _clean("".join(p.out))
    jp = _job_ld(p.ld)
    desc_text = ""
    if jp.get("description"):
        desc = _Html()
        desc.feed(str(jp["description"]))
        desc_text = _clean("".join(desc.out))
        text = desc_text + "\n\n" + text                            # 구조 정보의 본문을 앞에
    return {"text": text, "desc": desc_text, "title": (p.meta.get("og:title") or p.title or "").strip(),
            "site": p.meta.get("og:site_name", ""), "ld": jp, "frames": p.frames}


# 본문(상세요강)을 따로 불러오는 화면 — 브라우저가 공고를 열 때 함께 불러오는 주소와 같다 (11/20 잡코리아 확인)
DETAIL_HINTS = [
    (r"(^|\.)jobkorea\.co\.kr$", r"/Recruit/GI_Read/(\d+)", "https://www.jobkorea.co.kr/Recruit/GI_Read_Comt_Ifrm?Gno={0}"),
    (r"(^|\.)saramin\.co\.kr$", r"rec_idx=(\d+)", "https://www.saramin.co.kr/zf_user/jobs/relay/view-detail?rec_idx={0}"),
]


def _site(host: str) -> str:
    parts = (host or "").lower().split(".")
    return ".".join(parts[-3:] if parts[-1] == "kr" and len(parts) >= 3 else parts[-2:])


def detail_urls(url: str, frames: list[str]) -> list[str]:
    """같은 사이트의 iframe 주소 + 알려진 상세요강 주소 (최대 3개)."""
    u = urlparse(url)
    out = []
    for host_re, path_re, tmpl in DETAIL_HINTS:
        if re.search(host_re, u.hostname or "") and (m := re.search(path_re, url)):
            out.append(tmpl.format(m[1]))
    for f in frames:
        full = urljoin(url, f)
        fu = urlparse(full)
        if fu.scheme in ("http", "https") and _site(fu.hostname or "") == _site(u.hostname or "") and full != url:
            out.append(full)
    return list(dict.fromkeys(out))[:3]


# ── PDF → 글자 ──────────────────────────────

def pdf_to_text(data: bytes) -> str:
    from pypdf import PdfReader                      # 필요할 때만 (requirements: pypdf)
    reader = PdfReader(io.BytesIO(data))
    return _clean("\n".join((pg.extract_text() or "") for pg in reader.pages[:20]))


# ── 모델: 양식 칸 채우기 ──────────────────────

class Draft(BaseModel):
    """GMS(OpenAI) 구조화 출력 — dict 칸 없이 칸을 모두 정해 둔다."""
    org: str = Field(description="채용하는 기관/회사 이름. 원문에 있는 그대로. 모르면 빈 문자열")
    title: str = Field(description="공고 제목. 원문에 있는 그대로")
    deadline: str = Field(description="접수 마감일 YYYY-MM-DD. 상시 · 채용시 마감 · 모르면 빈 문자열")
    region: str = Field(description="근무 지역 — 목록 중 하나 또는 빈 문자열")
    career: str = Field(description="'신입' · '경력' · '신입+경력' 중 하나 또는 빈 문자열")
    hire_type: str = Field(description="고용 형태 — 목록 중 하나 또는 빈 문자열")
    ncs: str = Field(description="직무 분야 — 목록 중 하나 또는 빈 문자열")
    qualification: list[str] = Field(description="응시자격 · 자격요건 줄들 — 원문 문장 그대로 복사, 10줄 이내")
    preference: list[str] = Field(description="우대사항 줄들 — 원문 문장 그대로 복사, 8줄 이내")


def _norm(s: str) -> str:
    return re.sub(r"[\s·•\-– ]+", "", s or "").lower()


def _in(s: str, src: str) -> bool:
    return bool(_norm(s)) and _norm(s) in src


def _date(s: str) -> str:
    m = re.search(r"(20\d{2})[-./년\s]+(\d{1,2})[-./월\s]+(\d{1,2})", s or "")
    if not m:
        return ""
    try:
        return date(int(m[1]), int(m[2]), int(m[3])).isoformat()
    except ValueError:
        return ""


def _region_of(v: str, names: list[str]) -> str:
    v = (v or "").strip()
    for n in names:
        if v and (v == n or v.startswith(n)):
            return n
    return {"서울특별시": "서울", "경기도": "경기", "부산광역시": "부산"}.get(v, "")


def _from_ld(jp: dict, regions: list[str]) -> dict:
    org = jp.get("hiringOrganization") or {}
    loc = jp.get("jobLocation") or {}
    loc = loc[0] if isinstance(loc, list) and loc else loc
    addr = (loc.get("address") or {}) if isinstance(loc, dict) else {}
    region = ""
    if isinstance(addr, dict):
        region = _region_of(addr.get("addressRegion") or addr.get("addressLocality") or "", regions)
    emp = str(jp.get("employmentType") or "").upper()
    hire = "정규직" if "FULL_TIME" in emp else ("계약직" if "CONTRACT" in emp or "TEMPORARY" in emp else ("청년인턴" if "INTERN" in emp else ""))
    return {"org": (org.get("name") if isinstance(org, dict) else str(org or "")) or "",
            "title": jp.get("title") or "", "deadline": _date(str(jp.get("validThrough") or "")),
            "region": region, "hireType": hire}


STOP = r"^(우대|전형|근무\s*조건|복리|접수|제출\s*서류|기타|문의|채용\s*절차|모집\s*분야|담당\s*업무)"


def _section(text: str, heads: str, max_lines: int = 8) -> str:
    """'자격요건' 같은 제목 줄 다음 줄들을 다음 제목 전까지 (원문 그대로)."""
    lines = text.splitlines()
    for i, x in enumerate(lines):
        if re.match(rf"^\s*[\[<■□○●\-]?\s*({heads})\s*[\]>:]?\s*$", x):
            out = []
            for y in lines[i + 1:]:
                if not y.strip():
                    continue
                if re.match(STOP, y.strip()) or len(out) >= max_lines:
                    break
                out.append(y.strip())
            return "\n".join(out)[:800]
    return ""


def draft_from(doc: dict, llm, src_url: str = "") -> dict:
    """글 → 양식 초안 + 어떤 칸을 채웠는지. 원문에 없는 말은 버린다."""
    t = table()
    regions = list(dict.fromkeys(t["region"].values()))
    hires = list(dict.fromkeys(t["hire_type"].values()))
    ncs_names = {n.replace(".", "·"): c for c, n in t["ncs"].items()}
    text = doc["text"]
    src = _norm(text + "\n" + doc.get("title", "") + "\n" + json.dumps(doc.get("ld") or {}, ensure_ascii=False))

    form = {"org": "", "title": "", "ncs": "", "career": "", "hireType": "", "region": "", "deadline": "",
            "qualification": "", "pref": "", "srcUrl": src_url}
    by = {}                                                        # 칸 → 'ld' | 'model' | 'page'
    for k, v in _from_ld(doc.get("ld") or {}, regions).items():
        if v:
            form[k], by[k] = v, "ld"

    used_model = False
    if llm is not None and hasattr(llm, "structured"):
        out = llm.structured(Draft, f"""아래는 채용 공고 페이지(또는 PDF)에서 뽑은 글이다. 공고 정보를 양식 칸에 채워라.
규칙: 원문에 있는 말을 그대로 옮긴다. 없는 정보는 빈 칸으로 둔다. 추측하지 않는다. 오늘은 {date.today().isoformat()}.
- qualification 은 '자격요건 · 지원자격 · 응시자격' 아래 줄, preference 는 '우대사항 · 우대조건' 아래 줄만. '핵심역량 · 인재상 · 복리후생 · 업무 환경'은 넣지 않는다.
- 자격 줄이 여러 개면 한 줄씩 나눠 담는다 (글머리표 '·' '-' 는 빼도 된다).
[지역 목록] {', '.join(regions)}
[고용 형태 목록] {', '.join(hires)}
[직무 분야 목록] {', '.join(ncs_names)}
[페이지 제목] {doc.get('title', '')}
[본문]
{text[:6000]}""")
        if out is not None:
            used_model = True
            if not form["org"] and _in(out.org, src):
                form["org"], by["org"] = out.org.strip(), "model"
            if not form["title"] and _in(out.title, src):
                form["title"], by["title"] = out.title.strip(), "model"
            if not form["deadline"] and (d := _date(out.deadline)):
                form["deadline"], by["deadline"] = d, "model"
            if not form["region"] and (r := _region_of(out.region, regions)):
                form["region"], by["region"] = r, "model"
            if out.career in ("신입", "경력", "신입+경력"):
                form["career"], by["career"] = out.career, "model"
            if not form["hireType"] and out.hire_type in hires:
                form["hireType"], by["hireType"] = out.hire_type, "model"
            if out.ncs.replace(".", "·") in ncs_names:
                form["ncs"], by["ncs"] = ncs_names[out.ncs.replace(".", "·")], "model"
            q = [x.strip() for x in out.qualification if _in(x, src)][:10]      # 원문에 있는 줄만
            pr = [x.strip() for x in out.preference if _in(x, src)][:8]
            if q:
                form["qualification"], by["qualification"] = "\n".join(q), "model"
            if pr:
                form["pref"], by["pref"] = "\n".join(pr), "model"

    if not form["title"] and doc.get("title"):                    # 모델 없이도: 페이지 제목
        form["title"], by["title"] = re.split(r"\s[|\-–]\s", doc["title"])[0].strip(), "page"
    if not form["title"] and not doc.get("title"):               # PDF 등 제목 정보가 없으면 첫 줄
        first = next((x for x in text.splitlines() if len(x.strip()) >= 6), "")
        if first:
            form["title"], by["title"] = first.strip()[:80], "page"
    if not form["deadline"]:
        m = re.search(r"(마감|접수\s*기간|~|deadline|due)[^\n]{0,30}?(20\d{2}[-./년\s]+\d{1,2}[-./월\s]+\d{1,2})", text, re.I)
        if m and (d := _date(m[2])):
            form["deadline"], by["deadline"] = d, "page"
    if not used_model:                                            # 모델 없을 때: 제목 줄 아래 몇 줄을 그대로
        for key, heads in (("qualification", r"지원\s*자격|응시\s*자격|자격\s*요건"), ("pref", r"우대\s*사항|우대\s*조건|우대")):
            if not form[key] and (sec := _section(doc.get("desc") or "", heads) or _section(text, heads)):
                form[key], by[key] = sec, "page"

    missing = [k for k in ("org", "title", "deadline") if not form[k]]
    return {"form": form, "filledBy": by, "missing": missing, "model": used_model,
            "textLength": len(text), "excerpt": text[:1500]}


# ── 입구 ────────────────────────────────────

def from_url(url: str, llm, *, client: httpx.Client | None = None, check_host=_public_host) -> dict:
    url = (url or "").strip()
    got = fetch(url, client=client, check_host=check_host)
    if not got["ok"]:
        return got
    d = got["data"]
    if d["kind"] == "pdf":
        return _from_pdf_bytes(d["body"], llm, src_url=url)
    doc = html_to_doc(d["body"])
    detail = ""
    for du in detail_urls(d["url"], doc["frames"]):               # 상세요강 화면도 함께 읽는다 (같은 안전 검사)
        sub = fetch(du, client=client, check_host=check_host)
        if sub["ok"] and sub["data"]["kind"] == "html":
            t = html_to_doc(sub["data"]["body"])["text"]
            if len(t) > 80 and t not in detail:
                detail += "\n\n" + t
    if detail:
        doc["text"] = detail.strip() + "\n\n" + doc["text"]       # 본문을 앞에 (모델이 먼저 읽게)
        doc["desc"] = doc.get("desc") or detail.strip()
    if len(doc["text"]) < MIN_TEXT and not doc["ld"]:
        return _err("FETCH_EMPTY")
    res = draft_from(doc, llm, src_url=url)
    if not (res["form"]["org"] or res["form"]["title"]):
        return _err("NO_FIELDS")
    notes = []
    if not detail and not doc.get("desc"):
        notes.append("상세요강(본문)은 읽지 못하고 요약 정보만 채웠어요. 본문이 이미지이거나 따로 불러오는 화면일 수 있어요 — "
                     "공고 화면을 PDF로 저장해 [PDF로 채우기]를 쓰면 자격요건 · 우대사항까지 채워져요.")
    return {"ok": True, "data": res | {"source": "link", "detailRead": bool(detail or doc.get("desc")), "notes": notes}}


def _from_pdf_bytes(data: bytes, llm, src_url: str = "") -> dict:
    if not data or len(data) > MAX_PDF or data[:5] != b"%PDF-":
        return _err("BAD_FILE")
    try:
        text = pdf_to_text(data)
    except Exception:                       # 깨진 PDF · 암호 PDF
        return _err("BAD_FILE")
    if len(text) < 50:
        return _err("PDF_NO_TEXT")
    res = draft_from({"text": text, "title": "", "ld": {}}, llm, src_url=src_url)
    if not (res["form"]["org"] or res["form"]["title"]):
        return _err("NO_FIELDS")
    return {"ok": True, "data": res | {"source": "pdf"}}


def from_pdf(b64: str, llm) -> dict:
    try:
        data = base64.b64decode((b64 or "").split(",")[-1], validate=False)
    except ValueError:
        return _err("BAD_FILE")
    return _from_pdf_bytes(data, llm)
