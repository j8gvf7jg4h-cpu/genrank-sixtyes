"""전기공사업 등록 명부 대조 엔진 — 「AI 추천 × 전기공사업 등록 명부 어긋남 영수증」.

번들 공공데이터(`data/registry_electrical.csv.gz`, `data/registry_sources.json`)는
data.go.kr에서 실제 다운로드한 두 파일데이터를 정규화한 것이다.

- 기후에너지환경부_전국 전기공사업 등록업체 리스트_20260811 (15157295 · 22,181행 · 전화번호 없음)
- 전남광주통합특별시_전기공사업체 현황_20251031 (15043913 · 727행 · 전화번호 포함)

부산·대구·대전은 전화번호 포함 지역 CSV가 data.go.kr에 없어(2026-12-23 검색 확인)
전국 CSV로 상호·소재지를 대조하고 전화번호는 미확인(버튼 비활성화)으로 둔다.
광주만 전화번호 컬럼이 있는 CSV로 대조하며, 마스킹·형식 불명 번호는 미확인 처리한다.

결과 도장은 딱 3종(전기 업종) + 준비 중 1종(비전기 업종):
  - 등록 확인   : 명부에서 상호 + 지역 일치 확인 (등록번호·소재지·기준일·출처 표시)
  - 명부 내 정확 일치 미확인 : 시공/업체명으로 보이나 등록 명부에서 일치 건 없음
  - 대조 불가   : 중개 플랫폼(숨고·미소·크몽·당근 등) 또는 업체명 정보 부족 / 동일 상호 후보 다수
  - 대조 준비 중 : 전기 외 업종 — 가짜·추정·샘플 숫자를 만들지 않는다

정규화: 공백·법인 표기((주)/주식회사/㈜/(유)/유한회사/(합)/합자회사/(재) 등)·특수문자·지점 접미어 제거,
영문 소문자화. 완전 일치 우선, 정규화 일치 시 "정규화 일치" 근거 표기. 애매한 부분 일치는
자동 확정하지 않고 후보만 안내한다.
"""

from __future__ import annotations

import csv
import gzip
import io
import json
import re
import unicodedata
from dataclasses import dataclass
from functools import lru_cache
from pathlib import Path
from typing import Any
from urllib.parse import quote_plus

from app import domain_data as dd

DATA_DIR = Path(__file__).resolve().parents[1] / "data"
REGISTRY_CSV = DATA_DIR / "registry_electrical.csv.gz"
SOURCES_PATH = DATA_DIR / "registry_sources.json"

SUPPORTED_JOB = "electrical"
SUPPORTED_JOBS = frozenset({SUPPORTED_JOB})
REGION_SLUGS = ("busan", "daegu", "daejeon", "gwangju")
REGION_NAMES = {
    "busan": "부산광역시",
    "daegu": "대구광역시",
    "daejeon": "대전광역시",
    "gwangju": "광주광역시",
}
TOP_WINDOW = 6

# v10.0 — 가상 두꺼비집 차단기 카드의 GenRank /e/ 원자료 링크용 공개 토큰(UUID entity_id는 노출하지 않음).
_UUID_RE = re.compile(r"^[0-9a-fA-F]{8}-[0-9a-fA-F]{4}-[0-9a-fA-F]{4}-[0-9a-fA-F]{4}-[0-9a-fA-F]{12}$")
GENRANK_ENTITY_BASE = "https://www.genrank.com/ko-kr/e/"


def entity_token(brand: Any) -> str:
    """v10.0 — RegionBrand의 공개 slug 토큰(없거나 UUID면 빈 문자열)."""
    slug = (getattr(brand, "slug", None) or "").strip()
    if slug and not _UUID_RE.match(slug):
        return slug
    bid = (getattr(brand, "id", None) or "").strip()
    if bid and not _UUID_RE.match(bid):
        return bid
    return ""


def entity_url(brand: Any) -> str:
    token = entity_token(brand)
    return f"{GENRANK_ENTITY_BASE}{token}" if token else ""

# v8.3 핫픽스(0feb157) — 비전기 업종 API 헛호출 차단: live GenRank.com API 조회는 전기공사업(electrical)만.
PENDING_REASON = (
    "대조 준비 중 — 전기공사업(전기공사/수리) 업종만 GenRank.com AI 실측과 등록 명부 대조를 조회합니다. "
    "비전기 업종은 API를 호출하지 않고 이 '대조 준비 중' 상태만 반환합니다 (가짜·추정 숫자 0건)."
)


def is_supported_job(job_key: Any) -> bool:
    """v8.3: live API 조회가 허용되는 업종인지 — 전기공사업(electrical)만 True."""
    return str(job_key or "").strip().lower() in SUPPORTED_JOBS


STAMPS: dict[str, dict[str, str]] = {
    "confirmed": {
        "code": "confirmed",
        "label": "등록 확인",
        "bracket": "[등록 확인]",
        "short": "등록 확인",
        "tone": "ink",
    },
    "not_found": {
        "code": "not_found",
        "label": "명부 내 정확 일치 미확인",
        "bracket": "[명부 내 정확 일치 미확인]",
        "short": "미확인",
        "tone": "danger",
        # v12.0 — 단정 완화: 조회 범위(4개 광역시 명부)를 밝히고 타 지역 동명·유사 상호 가능성을 함께 적는다.
        "scope": "조회된 4개 광역시 명부(data.go.kr 전기공사업) 내 정확 일치 미확인 — 타 지역 동명·유사 상호는 별도로 있을 수 있습니다",
    },
    "unverifiable": {
        "code": "unverifiable",
        "label": "대조 불가",
        "bracket": "[대조 불가]",
        "short": "대조 불가",
        "tone": "muted",
    },
    "pending": {
        "code": "pending",
        "label": "대조 준비 중",
        "bracket": "[대조 준비 중]",
        "short": "준비 중",
        "tone": "dashed",
    },
}

_CORP_RE = re.compile(r"\(주\)|주식회사|㈜|\(유\)|유한회사|\(합\)|합자회사|\(재\)|재단법인|사단법인")
_BRANCH_TAIL_RE = re.compile(r"(?:\(지점\)|지점|분점|본점)$")
_NON_WORD_RE = re.compile(r"[^0-9A-Za-z가-힣]")
_PHONE_RE = re.compile(r"^0\d{1,2}-\d{3,4}-\d{4}$")

SOURCE_REFS: dict[str, dict[str, Any]] = {
    "national_electrical": {
        "id": "national_electrical",
        "label": "data.go.kr · 기후에너지환경부 전국 전기공사업 등록업체 리스트 (2026-08-11 · 22,181행)",
        "short": "data.go.kr 전국 명부 ↗",
        "url": "https://www.data.go.kr/data/15157295/fileData.do",
        "as_of": "2026-08-11",
        "rows": 22181,
        "org": "기후에너지환경부",
    },
    "gwangju_electrical": {
        "id": "gwangju_electrical",
        "label": "data.go.kr · 전남광주통합특별시 전기공사업체 현황 (2025-10-31 · 727행 · 전화번호)",
        "short": "data.go.kr 광주 명부 ↗",
        "url": "https://www.data.go.kr/data/15043913/fileData.do",
        "as_of": "2025-10-31",
        "rows": 727,
        "org": "전남광주통합특별시",
    },
}


def normalize_name(value: Any) -> str:
    """상호 정규화 — 공백·법인 표기·특수문자·지점 접미어 제거, 영문 소문자화."""
    s = unicodedata.normalize("NFKC", str(value or ""))
    s = _CORP_RE.sub("", s)
    s = re.sub(r"\s+", "", s)
    s = _BRANCH_TAIL_RE.sub("", s)
    s = _NON_WORD_RE.sub("", s)
    return s.lower()


def normalize_phone(value: Any) -> dict[str, str] | None:
    """전화번호 정규화 — 공공 명부에 실제로 적힌 번호만 유효. 마스킹·형식 불명은 None."""
    raw = str(value or "").strip()
    if not raw or "*" in raw:
        return None
    if not _PHONE_RE.fullmatch(raw):
        return None
    return {"display": raw, "tel": re.sub(r"\D", "", raw)}


def is_phone_text(value: Any) -> bool:
    return normalize_phone(value) is not None


@dataclass(frozen=True)
class RegistryEntry:
    reg_no: str
    name: str
    address: str
    detail: str
    phone: str
    region: str
    source: str
    as_of: str
    name_norm: str

    @property
    def address_full(self) -> str:
        if self.detail:
            return f"{self.address} {self.detail}".strip()
        return self.address

    @property
    def source_id(self) -> str:
        return "gwangju_electrical" if self.source == "gwangju" else "national_electrical"

    @property
    def phone_info(self) -> dict[str, str] | None:
        return normalize_phone(self.phone)

    def public_dict(self) -> dict[str, Any]:
        phone = self.phone_info
        return {
            "regNo": self.reg_no,
            "name": self.name,
            "address": self.address,
            "detail": self.detail,
            "addressFull": self.address_full,
            "phone": phone["display"] if phone else None,
            "phoneConfirmed": bool(phone),
            "region": self.region,
            "source": self.source,
            "sourceId": self.source_id,
            "asOf": self.as_of,
        }


@dataclass(frozen=True)
class RegistryIndex:
    entries: tuple[RegistryEntry, ...]
    by_region_norm: dict[str, dict[str, tuple[RegistryEntry, ...]]]
    by_norm_all: dict[str, tuple[RegistryEntry, ...]]
    by_region_raw: dict[str, dict[str, tuple[RegistryEntry, ...]]]


def _load_sources_raw() -> dict[str, Any]:
    try:
        return json.loads(SOURCES_PATH.read_text(encoding="utf-8"))
    except Exception:
        return {"schema": "callslip.registry_sources/v1", "datasets": [], "bundle": {}}


@lru_cache(maxsize=1)
def load_sources() -> dict[str, Any]:
    return _load_sources_raw()


def bundle_meta() -> dict[str, Any]:
    return dict(load_sources().get("bundle") or {})


def datasets() -> list[dict[str, Any]]:
    return list(load_sources().get("datasets") or [])


def regional_search() -> dict[str, Any]:
    return dict(load_sources().get("regional_search") or {})


def national_city_counts() -> dict[str, int]:
    """전국 CSV(15157295, 22,181행)의 시·도별 실측 행 수 — 2026-12-23 원본 파일 집계."""
    raw = load_sources().get("national_csv_city_counts") or {}
    out: dict[str, int] = {}
    for key, value in raw.items():
        try:
            out[str(key)] = int(value)
        except (TypeError, ValueError):
            continue
    return out


def region_registered_count(region_slug: str) -> int:
    """광역시별 등록 전기공사업체 수 — v8.2 교차 감사 기준(실측 CSV 행 수).

    - 부산/대구/대전: 전국 CSV(15157295) 해당 광역시 행 (1,063 / 827 / 664)
    - 광주: 전화번호 포함 광주 CSV(15043913) 727행 (전국 CSV 전남광주통합특별시 2,383행은 별도 병기)
    """
    entries = load_index().entries
    if region_slug == "gwangju":
        return sum(1 for e in entries if e.region == "gwangju" and e.source == "gwangju")
    if region_slug in REGION_SLUGS:
        return sum(1 for e in entries if e.region == region_slug)
    return 0


def source_refs(ids: list[str]) -> list[dict[str, Any]]:
    out: list[dict[str, Any]] = []
    seen: set[str] = set()
    for sid in ids:
        if sid in seen:
            continue
        ref = SOURCE_REFS.get(sid)
        if ref is not None:
            seen.add(sid)
            out.append(dict(ref))
    return out


def default_source_ids(region_slug: str) -> list[str]:
    if region_slug == "gwangju":
        return ["gwangju_electrical", "national_electrical"]
    return ["national_electrical"]


@lru_cache(maxsize=1)
def load_index() -> RegistryIndex:
    """번들 정규화 CSV(gzip) → 대조 인덱스. 최초 1회만 읽는다."""
    entries: list[RegistryEntry] = []
    if REGISTRY_CSV.exists():
        raw = gzip.decompress(REGISTRY_CSV.read_bytes()).decode("utf-8")
        reader = csv.DictReader(io.StringIO(raw))
        for row in reader:
            name = (row.get("name") or "").strip()
            if not name:
                continue
            entries.append(
                RegistryEntry(
                    reg_no=(row.get("reg_no") or "").strip(),
                    name=name,
                    address=(row.get("address") or "").strip(),
                    detail=(row.get("detail") or "").strip(),
                    phone=(row.get("phone") or "").strip(),
                    region=(row.get("region") or "other").strip(),
                    source=(row.get("source") or "national").strip(),
                    as_of=(row.get("as_of") or "").strip(),
                    name_norm=normalize_name(name),
                )
            )
    by_region_norm: dict[str, dict[str, list[RegistryEntry]]] = {}
    by_norm_all: dict[str, list[RegistryEntry]] = {}
    by_region_raw: dict[str, dict[str, list[RegistryEntry]]] = {}
    for e in entries:
        by_norm_all.setdefault(e.name_norm, []).append(e)
        by_region_norm.setdefault(e.region, {}).setdefault(e.name_norm, []).append(e)
        by_region_raw.setdefault(e.region, {}).setdefault(e.name.strip(), []).append(e)
    return RegistryIndex(
        entries=tuple(entries),
        by_region_norm={r: {k: tuple(v) for k, v in m.items()} for r, m in by_region_norm.items()},
        by_norm_all={k: tuple(v) for k, v in by_norm_all.items()},
        by_region_raw={r: {k: tuple(v) for k, v in m.items()} for r, m in by_region_raw.items()},
    )


def registry_rows_total() -> int:
    return len(load_index().entries)


def region_rows(region_slug: str) -> int:
    return len(load_index().by_region_raw.get(region_slug, {}))


def _stamp(code: str) -> dict[str, str]:
    return dict(STAMPS[code])


# --- v8.4 다음 행동 1-2-3 (dead-end 0개) --------------------------------------
# 공식 조회처: 2026-12-24 HTTP 200 OK 확인된 data.go.kr 공식 파일데이터만 쓴다(링크를 지어내지 않는다).
# keca.or.kr은 이 환경에서 TLS 응답이 확인되지 않아(000) 넣지 않았다.
OFFICIAL_LOOKUP_URLS: dict[str, str] = {
    "national": "https://www.data.go.kr/data/15157295/fileData.do",
    "gwangju": "https://www.data.go.kr/data/15043913/fileData.do",
}
INQUIRY_PHRASE = "안녕하세요, 전기공사업 등록번호 확인 부탁드립니다."
MAP_SEARCH_BASE = "https://map.naver.com/p/search/"


def next_actions(query: str, region_slug: str, status: str, phone_confirmed: bool) -> dict[str, Any]:
    """v8.4 — 상태별 다음 행동(등록 확인+전화 / 등록 확인+번호 없음 / 못 찾음 / 대조 불가).

    모든 상태가 클릭 가능한 다음 행동으로 이어진다(disabled 버튼으로 막히는 구간 0개).
    - `mapUrl`: `https://map.naver.com/p/search/<지역명>+<업체명>` 실제 네이버 지도 검색 URL
    - `searchQuery`: 지도 검색어 복사용(`부산 KESCO 전기공사`)
    - `inquiryText`: 등록번호 문의 문구 복사용
    - `officialUrl`: data.go.kr 공식 조회처(200 OK 확인)
    """
    region_name = REGION_NAMES.get(region_slug, region_slug)
    short = region_name.replace("광역시", "") or region_name
    name = " ".join(str(query or "").split())
    search_query = f"{short} {name} 전기공사".strip()
    map_url = MAP_SEARCH_BASE + quote_plus(f"{short} {name}".strip())
    inquiry = f"{INQUIRY_PHRASE} ({short} {name})".strip() if name else INQUIRY_PHRASE
    official = OFFICIAL_LOOKUP_URLS["gwangju"] if region_slug == "gwangju" else OFFICIAL_LOOKUP_URLS["national"]
    if status == "confirmed" and phone_confirmed:
        kind = "call"
    elif status == "confirmed":
        kind = "find_number"
    elif status == "not_found":
        kind = "not_found"
    elif status == "pending":
        kind = "pending"
    else:
        kind = "unverifiable"
    return {
        "kind": kind,
        "regionName": region_name,
        "shortRegionName": short,
        "name": name,
        "mapUrl": map_url,
        "searchQuery": search_query,
        "searchQueryList": [search_query, f"{name} {short} 전화번호"] if name else [],
        "inquiryText": inquiry,
        "inquiryBase": INQUIRY_PHRASE,
        "officialUrl": official,
        "officialLabel": "공식 조회처 열기",
        "deadEnds": 0,
    }


def _lookup_result(
    *,
    query: str,
    region_slug: str,
    job_key: str,
    status: str,
    reason: str,
    match_kind: str | None = None,
    entry: RegistryEntry | None = None,
    candidates: list[dict[str, Any]] | None = None,
    candidate_note: str = "",
    source_ids: list[str] | None = None,
    platform: dict[str, str] | None = None,
) -> dict[str, Any]:
    stamp = _stamp(status)
    phone_info = entry.phone_info if entry is not None else None
    return {
        "queriedName": query,
        "nextActions": next_actions(query, region_slug, status, bool(phone_info)),
        "region": region_slug,
        "regionName": REGION_NAMES.get(region_slug, region_slug),
        "job": job_key,
        "jobSupported": job_key in SUPPORTED_JOBS,
        "status": status,
        "stampCode": stamp["code"],
        "stampLabel": stamp["label"],
        "stampBracket": stamp["bracket"],
        "stampTone": stamp["tone"],
        "reason": reason,
        "matchKind": match_kind,
        "matchBasis": (
            "완전 일치 (상호 원문 동일)"
            if match_kind == "exact"
            else ("정규화 일치 (법인 표기·공백·특수문자 제거 후 동일)" if match_kind == "normalized" else None)
        ),
        "entry": entry.public_dict() if entry is not None else None,
        "phone": phone_info["display"] if phone_info else None,
        "phoneTel": phone_info["tel"] if phone_info else None,
        "phoneConfirmed": bool(phone_info),
        "phoneSource": (
            "공공 명부 · 전남광주통합특별시 전기공사업체 현황(2025-10-31)"
            if phone_info
            else None
        ),
        "candidates": candidates or [],
        "candidateNote": candidate_note,
        "platform": platform,
        "sourceIds": source_ids if source_ids is not None else default_source_ids(region_slug),
        "sources": source_refs(source_ids if source_ids is not None else default_source_ids(region_slug)),
    }


def _cand_dict(e: RegistryEntry) -> dict[str, Any]:
    return {
        "regNo": e.reg_no,
        "name": e.name,
        "address": e.address,
        "region": e.region,
        "regionName": REGION_NAMES.get(e.region, e.region),
        "sourceId": e.source_id,
        "asOf": e.as_of,
    }


def lookup(name: Any, region_slug: str, job_key: str = SUPPORTED_JOB) -> dict[str, Any]:
    """업체명 × 지역 × 업종 → 등록 명부 대조 결과(도장 3종 + 준비 중)."""
    query = " ".join(str(name or "").split())
    region = region_slug if region_slug in REGION_SLUGS else "busan"

    if job_key not in SUPPORTED_JOBS:
        return _lookup_result(
            query=query,
            region_slug=region,
            job_key=job_key,
            status="pending",
            reason=(
                "전기공사업 등록 명부는 전기(전기공사/수리) 업종만 대조합니다 — "
                "이 업종은 대조 준비 중입니다. 등록 건수를 추정해 표시하지 않습니다."
            ),
            source_ids=[],
        )

    if not query:
        return _lookup_result(
            query="",
            region_slug=region,
            job_key=job_key,
            status="unverifiable",
            reason="명부 대조에 필요한 업체명 정보가 없습니다 — 실제 시공업체 등록번호 별도 확인 필요",
        )

    platform = dd.platform_of(query)
    if platform is not None:
        return _lookup_result(
            query=query,
            region_slug=region,
            job_key=job_key,
            status="unverifiable",
            reason=(
                f"중개·매칭 플랫폼({platform['name']} · {platform['kind']})은 전기공사업 등록업체 명부의 "
                "대조 대상이 아닙니다 — 실제 시공업체 등록번호 별도 확인 필요"
            ),
            platform=platform,
        )

    norm = normalize_name(query)
    if len(norm) < 2:
        return _lookup_result(
            query=query,
            region_slug=region,
            job_key=job_key,
            status="unverifiable",
            reason="업체명이 너무 짧아 명부 대조가 불가합니다 — 실제 시공업체 등록번호 별도 확인 필요",
        )

    idx = load_index()
    region_norm = idx.by_region_norm.get(region, {})
    same = region_norm.get(norm, ())

    if same:
        # 완전 일치(공백만 정리한 원문 동일) 우선
        raw_map = idx.by_region_raw.get(region, {})
        raw_hits = raw_map.get(query, ())
        exact = tuple(e for e in same if e.name.strip() == query)
        if len(same) == 1:
            entry = same[0]
            kind = "exact" if (exact or entry in raw_hits) else "normalized"
            if kind == "exact":
                reason = f"명부에서 상호·지역이 완전 일치했습니다 ({entry.reg_no} · {entry.address})"
            else:
                reason = (
                    f"명부에서 상호·지역이 정규화 일치했습니다 ({entry.reg_no} · {entry.address}) — "
                    "법인 표기·공백·특수문자 제거 후 같은 상호"
                )
            return _lookup_result(
                query=query,
                region_slug=region,
                job_key=job_key,
                status="confirmed",
                reason=reason,
                match_kind=kind,
                entry=entry,
                source_ids=[entry.source_id]
                + [s for s in default_source_ids(region) if s != entry.source_id],
            )
        # 같은 지역·같은 정규화 상호 후보가 2건 이상 → 자동 확정 금지
        cands = [_cand_dict(e) for e in same[:5]]
        return _lookup_result(
            query=query,
            region_slug=region,
            job_key=job_key,
            status="unverifiable",
            reason=(
                f"같은 지역·같은 상호 후보 {len(same)}건이 있어 자동으로 확정하지 않았습니다 — "
                "전기공사업법 등록번호 직접 확인 권장"
            ),
            candidates=cands,
            candidate_note=f"동일 상호 후보 {len(same)}건 — 등록번호를 직접 대조하세요",
        )

    # 같은 지역에 없음 — 타 지역 동일 상호 / 유사 상호를 후보로만 안내
    others = [e for e in idx.by_norm_all.get(norm, ()) if e.region != region]
    similar = [
        e
        for e in idx.entries
        if e.region == region
        and len(e.name_norm) >= 2
        and (norm in e.name_norm or e.name_norm in norm)
        and e.name_norm != norm
    ][:5]
    cands: list[dict[str, Any]] = []
    note_bits: list[str] = []
    if others:
        cands.extend(_cand_dict(e) for e in others[:3])
        note_bits.append(f"타 지역 동일 상호 {len(others)}건 — 이 지역({REGION_NAMES.get(region, region)}) 등록은 없음")
    if similar:
        cands.extend(_cand_dict(e) for e in similar[:3])
        note_bits.append(f"이 지역 유사 상호 {len(similar)}건 — 부분 일치는 자동 확정하지 않음")
    reason = f"{REGION_NAMES.get(region, region)} 전기공사업 등록 명부에서 '{query}'와 일치하는 등록업체를 찾지 못했습니다."
    if others or similar:
        reason += " " + " / ".join(note_bits) + "."
    return _lookup_result(
        query=query,
        region_slug=region,
        job_key=job_key,
        status="not_found",
        reason=reason,
        candidates=cands,
        candidate_note=" / ".join(note_bits),
        source_ids=default_source_ids(region),
    )


def candidate_rows(spot: Any, region_slug: str, job_key: str = SUPPORTED_JOB) -> list[dict[str, Any]]:
    """AI 언급 상위 후보(기본 6곳)와 각각의 명부 대조 결과."""
    if spot is None:
        return []
    brands = [b for b in (getattr(spot, "brands", []) or []) if (b.mentions or 0) > 0]
    brands.sort(key=lambda b: (int(b.rank or 99), -int(b.mentions or 0)))
    rows: list[dict[str, Any]] = []
    for b in brands[:TOP_WINDOW]:
        hit = lookup(b.name, region_slug, job_key)
        rows.append(
            {
                "rank": int(b.rank or 0),
                "name": b.name,
                "mentions": int(b.mentions or 0),
                "consensus": int(b.consensus or 0),
                "stampCode": hit["stampCode"],
                "stampLabel": hit["stampLabel"],
                "stampTone": hit["stampTone"],
                "regNo": (hit.get("entry") or {}).get("regNo"),
                "address": (hit.get("entry") or {}).get("address"),
                "asOf": (hit.get("entry") or {}).get("asOf"),
                "matchKind": hit.get("matchKind"),
                "phoneConfirmed": hit["phoneConfirmed"],
                # v10.0 — 가상 두꺼비집 근거 카드(명부 미확인 근거 · 원자료 링크)용
                "token": entity_token(b),
                "entityUrl": entity_url(b),
                "reason": hit.get("reason") or "",
                "candidateNote": hit.get("candidateNote") or "",
                "candidates": hit.get("candidates") or [],
            }
        )
    return rows


def region_summary(spot: Any, region_slug: str, job_key: str = SUPPORTED_JOB) -> dict[str, Any]:
    """첫 화면 요약 줄 — 「AI 언급 상위 ○곳 중 등록 확인 ○곳」 (실제 대조 계산값)."""
    if job_key not in SUPPORTED_JOBS:
        return {
            "jobSupported": False,
            "topN": 0,
            "confirmed": 0,
            "notFound": 0,
            "unverifiable": 0,
            "pending": 0,
            "line": "대조 준비 중 — 전기공사업 업종만 공공 명부 대조 완료",
            "detailLine": "이 업종은 등록 건수를 추정하지 않습니다",
            "items": [],
        }
    items = candidate_rows(spot, region_slug, job_key)
    confirmed = sum(1 for i in items if i["stampCode"] == "confirmed")
    not_found = sum(1 for i in items if i["stampCode"] == "not_found")
    unverifiable = sum(1 for i in items if i["stampCode"] == "unverifiable")
    top_n = len(items)
    if top_n == 0:
        line = "대조 결과 없음 — 이 지역·업종의 AI 후보가 비어 있습니다"
        detail = "가짜 숫자 없음"
    else:
        line = f"AI 언급 상위 {top_n}곳 중 등록 확인 {confirmed}곳"
        detail = f"등록 확인 {confirmed} · 명부 내 정확 일치 미확인 {not_found} · 대조 불가 {unverifiable}"
    return {
        "jobSupported": True,
        "topN": top_n,
        "confirmed": confirmed,
        "notFound": not_found,
        "unverifiable": unverifiable,
        "pending": 0,
        "line": line,
        "detailLine": detail,
        "items": items,
    }


__all__ = [
    "DATA_DIR",
    "REGISTRY_CSV",
    "SOURCES_PATH",
    "SUPPORTED_JOB",
    "SUPPORTED_JOBS",
    "REGION_SLUGS",
    "REGION_NAMES",
    "STAMPS",
    "SOURCE_REFS",
    "is_supported_job",
    "PENDING_REASON",
    "OFFICIAL_LOOKUP_URLS",
    "INQUIRY_PHRASE",
    "next_actions",
    "normalize_name",
    "normalize_phone",
    "is_phone_text",
    "load_sources",
    "bundle_meta",
    "datasets",
    "regional_search",
    "national_city_counts",
    "region_registered_count",
    "source_refs",
    "default_source_ids",
    "load_index",
    "registry_rows_total",
    "region_rows",
    "lookup",
    "candidate_rows",
    "region_summary",
]
