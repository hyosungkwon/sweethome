import re
import urllib.parse
import httpx
import xmltodict
from datetime import datetime
from email.utils import parsedate_to_datetime
from sqlalchemy.orm import Session
from models import News
from services.news_analyzer import analyze

COLLECT_KEYWORDS = [
    "성남 아파트", "분당 부동산", "수지구 아파트",
    "기흥구 아파트", "용인 부동산", "판교 부동산", "정자동 부동산",
    "GTX 성남", "신분당선 연장", "분당선 연장",
    "재건축 성남", "재개발 용인", "학군 분당",
    # 서울 선행지표(v1.27.0) — 강남3구·마용성 흐름과 전세 시장
    "서울 아파트값", "서울 전세", "마용성 아파트",
]

_NAVER_RSS = "https://news.naver.com/rss/realestate.xml"
_GOOGLE_RSS = "https://news.google.com/rss/search?q={query}&hl=ko&gl=KR&ceid=KR:ko"
_HEADERS = {"User-Agent": "Mozilla/5.0 (compatible; SweetHomeBot/1.0)"}


def _strip_html(text: str) -> str:
    return re.sub(r"<[^>]+>", "", text or "").strip()


def _parse_rss(xml_text: str) -> list[dict]:
    try:
        parsed = xmltodict.parse(xml_text)
        channel = (parsed.get("rss") or {}).get("channel") or {}
        items = channel.get("item", [])
        if isinstance(items, dict):
            items = [items]

        result = []
        for item in (items or []):
            title = _strip_html((item.get("title") or "").strip())
            raw_url = item.get("link") or item.get("guid") or ""
            if isinstance(raw_url, dict):
                raw_url = raw_url.get("#text", "")
            url = raw_url.strip()
            pub_str = item.get("pubDate") or ""
            summary = _strip_html(item.get("description") or "")

            pub_dt = None
            if pub_str:
                try:
                    pub_dt = parsedate_to_datetime(pub_str).replace(tzinfo=None)
                except Exception:
                    pass

            if title and url:
                result.append({
                    "title": title[:300],
                    "url": url[:500],
                    "published_at": pub_dt,
                    "summary": summary[:500] if summary else None,
                })
        return result
    except Exception as e:
        print(f"[News] RSS 파싱 오류: {e}")
        return []


async def _fetch_rss(url: str) -> list[dict]:
    try:
        async with httpx.AsyncClient(timeout=15.0, follow_redirects=True) as client:
            resp = await client.get(url, headers=_HEADERS)
        if resp.status_code == 200:
            return _parse_rss(resp.text)
        print(f"[News] RSS HTTP {resp.status_code}: {url[:60]}")
    except Exception as e:
        print(f"[News] RSS 수집 실패 ({url[:60]}): {e}")
    return []


async def collect_news(db: Session) -> int:
    all_items: list[tuple[dict, bool]] = []  # (item, is_naver)

    # 네이버 부동산 RSS
    naver = await _fetch_rss(_NAVER_RSS)
    all_items.extend((item, True) for item in naver)
    print(f"[News] 네이버 RSS: {len(naver)}건")

    # 구글 뉴스 RSS (키워드별)
    google_total = 0
    for keyword in COLLECT_KEYWORDS:
        url = _GOOGLE_RSS.format(query=urllib.parse.quote(keyword))
        items = await _fetch_rss(url)
        all_items.extend((item, False) for item in items)
        google_total += len(items)
    print(f"[News] 구글 RSS: {google_total}건 (키워드 {len(COLLECT_KEYWORDS)}개)")

    existing_urls: set[str] = {r for (r,) in db.query(News.url).all()}
    saved = 0

    for raw, is_naver in all_items:
        url = raw["url"]
        if not url or url in existing_urls:
            continue
        existing_urls.add(url)

        result = analyze(raw["title"], raw.get("summary") or "")

        # 네이버 RSS: 지역 없으면 스킵 (광역 무관 기사 많음)
        if is_naver and result["region"] is None:
            continue
        # 중립 + 지역 없음 → 스킵
        if result["sentiment"] == "중립" and result["region"] is None:
            continue

        db.add(News(
            title=raw["title"],
            url=url,
            published_at=raw.get("published_at"),
            region=result["region"],
            sentiment=result["sentiment"],
            category=result["category"],
            impact_score=result["impact_score"],
            summary=raw.get("summary"),
        ))
        saved += 1

    db.commit()
    print(f"[News] 신규 저장: {saved}건")
    return saved
