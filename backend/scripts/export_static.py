"""
SQLite DB의 공개 부동산 데이터를 GitHub Pages 정적 데모용 경량 JSON으로 내보내는 스크립트.

- 개인정보(watchlist, alert_logs 등)는 절대 포함하지 않습니다.
- 실행 예:
    python scripts/export_static.py
    python scripts/export_static.py --db path/to/database.db --out ../frontend/public/data
"""
from __future__ import annotations

import argparse
import json
import os
import sys
from collections import defaultdict
from datetime import date, datetime, timedelta
from pathlib import Path

BACKEND_DIR = Path(__file__).parent.parent
sys.path.insert(0, str(BACKEND_DIR))

from sqlalchemy import create_engine, func, or_
from sqlalchemy.orm import sessionmaker

from models import Base, CollectLog, Complex, News, Prediction, Region, Rent, Transaction, UnitType, ensure_schema_migrations
from services.district_stats import PYEONG, get_district_stats, get_complex_ids_for_district, get_volume_matrix
from services.market_analytics import (
    BARGAIN_MIN_SAMPLES,
    classify_discount_badge,
    compute_recent_bargains,
)
from services.molit import area_key
from services.molit_rent import compute_rent_metrics
from services.region_rules import DEFAULT_BACKFILL_MONTHS, DISTRICT_LIST, REGION_RULES, SEED_REGIONS


def _write_json(path: Path, data) -> int:
    path.parent.mkdir(parents=True, exist_ok=True)
    raw = json.dumps(data, ensure_ascii=False, separators=(",", ":"))
    path.write_text(raw, encoding="utf-8")
    return len(raw.encode("utf-8"))


def export_static(db_path: Path, out_dir: Path) -> None:
    if not db_path.exists():
        raise FileNotFoundError(f"DB 파일을 찾을 수 없습니다: {db_path}")

    engine = create_engine(f"sqlite:///{db_path}", connect_args={"check_same_thread": False})
    Base.metadata.create_all(bind=engine)
    ensure_schema_migrations(engine)
    Session = sessionmaker(bind=engine)
    db = Session()

    try:
        # 1. Regions (교정된 처인구 41461 포함, 잘못된 41465 처인구 제외)
        regions_rows = db.query(Region).order_by(Region.sido, Region.sigungu, Region.dong).all()
        regions = []
        seen_codes = set()
        for r in regions_rows:
            if r.sigungu == "처인구" and r.dong_code.startswith("41465"):
                continue
            if r.dong_code in seen_codes:
                continue
            seen_codes.add(r.dong_code)
            regions.append({
                "id": r.id,
                "sido": r.sido,
                "sigungu": r.sigungu,
                "dong": r.dong,
                "dong_code": r.dong_code,
            })

        # 처인구 정식 코드가 DB에 없으면 기본 시드 보충
        next_id = max((r["id"] for r in regions), default=0) + 1
        for sido, sigungu, dong, dong_code in SEED_REGIONS:
            if dong_code not in seen_codes:
                regions.append({
                    "id": next_id,
                    "sido": sido,
                    "sigungu": sigungu,
                    "dong": dong,
                    "dong_code": dong_code,
                })
                seen_codes.add(dong_code)
                next_id += 1

        # 2. Complexes, UnitTypes, Predictions, Transactions
        complexes = db.query(Complex).all()
        unit_types = db.query(UnitType).all()
        predictions = db.query(Prediction).all()
        all_txs = (
            db.query(
                Transaction.id,
                Transaction.complex_id,
                Transaction.unit_type_id,
                Transaction.price,
                Transaction.floor,
                Transaction.deal_date,
                Transaction.area,
                Transaction.deal_type,
                Transaction.is_canceled,
            )
            .order_by(Transaction.deal_date.desc(), Transaction.id.desc())
            .all()
        )

        ut_by_complex: dict[int, list[dict]] = defaultdict(list)
        ut_map: dict[int, dict] = {}
        for ut in unit_types:
            item = {
                "id": ut.id,
                "area_type": ut.area_type,
                "exclusive_area": ut.exclusive_area,
                "floor_plan": ut.floor_plan,
            }
            ut_by_complex[ut.complex_id].append(item)
            ut_map[ut.id] = item

        pred_map: dict[str, dict] = {}
        for p in predictions:
            key = f"{p.complex_id}:{p.unit_type_id or 0}"
            pred_map[key] = {
                "id": p.id,
                "confidence": p.confidence,
                "reason": p.reason,
                "pred_3m": p.pred_3m,
                "pred_3m_low": p.pred_3m_low,
                "pred_3m_high": p.pred_3m_high,
                "pred_6m": p.pred_6m,
                "pred_6m_low": p.pred_6m_low,
                "pred_6m_high": p.pred_6m_high,
                "pred_12m": p.pred_12m,
                "pred_12m_low": p.pred_12m_low,
                "pred_12m_high": p.pred_12m_high,
                "pred_target": p.pred_target,
                "pred_target_date": p.pred_target_date,
                "created_at": p.created_at.isoformat() if p.created_at else None,
            }

        # 단지별 최신가, 전고점, 직전 3개월 대비 할인율(B-2) & 구별 경량 거래 배열
        complex_latest: dict[int, tuple[int, str, int | None]] = {}
        complex_peak: dict[int, tuple[int, str]] = {}
        complex_tx_count: dict[int, int] = defaultdict(int)
        unit_valid_txs: dict[tuple[int, int | None], list[tuple[str, int, int]]] = defaultdict(list)
        tx_by_lawd: dict[str, dict[str, list]] = defaultdict(lambda: defaultdict(list))
        complex_lawd = {c.id: (c.dong_code or "")[:5] for c in complexes}
        canceled_count = 0
        direct_deal_count = 0
        valid_tx_dicts: list[dict] = []
        # (단지, 계약일, 가격, 층, 면적 2자리) 고유 거래 집합 — 행 수와 고유 수를 함께 노출해 중복 재발을 감지한다.
        unique_valid_keys: set[tuple] = set()

        for tid, cid, utid, price, floor, deal_date, area, deal_type, is_canceled in all_txs:
            is_canc = 1 if is_canceled else 0
            # deal_type_code: 0=미상/중개, 1=직거래, 2=중개거래
            dt_code = 1 if deal_type == "직거래" else (2 if deal_type == "중개거래" else 0)
            if is_canc:
                canceled_count += 1
            else:
                if dt_code == 1:
                    direct_deal_count += 1
                complex_tx_count[cid] += 1
                if cid not in complex_latest:
                    complex_latest[cid] = (price, deal_date, utid)
                cur_peak = complex_peak.get(cid)
                if price and (cur_peak is None or price > cur_peak[0]):
                    complex_peak[cid] = (price, deal_date)
                unique_valid_keys.add((cid, deal_date, price, floor, area_key(area)))
                if dt_code != 1 and deal_date and price:
                    unit_valid_txs[(cid, utid)].append((deal_date, price, tid))
                    valid_tx_dicts.append({
                        "id": tid,
                        "complex_id": cid,
                        "unit_type_id": utid,
                        "deal_date": deal_date,
                        "price": price,
                        "floor": floor,
                        "area": round(area, 4) if area is not None else None,
                        "deal_type": deal_type,
                        "is_canceled": 0,
                    })
            lawd = complex_lawd.get(cid, "other")
            # 압축 튜플: [id, unit_type_id, deal_date, price, floor, area, deal_type_code, is_canceled]
            tx_by_lawd[lawd][str(cid)].append([
                tid,
                utid,
                deal_date,
                price,
                floor,
                round(area, 4) if area is not None else None,
                dt_code,
                is_canc,
            ])

        from statistics import median as _median

        # 전월세 데이터 로드 (B-1)
        all_rents = (
            db.query(
                Rent.id,
                Rent.complex_id,
                Rent.unit_type_id,
                Rent.deal_date,
                Rent.deposit,
                Rent.monthly_rent,
                Rent.floor,
                Rent.area,
                Rent.contract_type,
                Rent.is_canceled,
            )
            .order_by(Rent.deal_date.desc(), Rent.id.desc())
            .all()
        )
        rent_by_lawd: dict[str, dict[str, list]] = defaultdict(lambda: defaultdict(list))
        rents_by_complex: dict[int, list[dict]] = defaultdict(list)
        rent_latest_date = None
        for rid, rcid, rutid, rdate, rdep, rmrent, rfl, rarea, rct, rcanc in all_rents:
            if rcanc:
                continue
            if rdate and (rent_latest_date is None or rdate > rent_latest_date):
                rent_latest_date = rdate
            lawd = complex_lawd.get(rcid, "other")
            rent_by_lawd[lawd][str(rcid)].append([
                rid, rutid, rdate, rdep, rmrent or 0, rfl,
                round(rarea, 4) if rarea is not None else None,
            ])
            rents_by_complex[rcid].append({
                "id": rid,
                "unit_type_id": rutid,
                "deal_date": rdate,
                "deposit": rdep,
                "monthly_rent": rmrent or 0,
                "floor": rfl,
                "area": rarea,
                "is_canceled": 0,
            })

        complexes_index = []
        complex_lookup_dict: dict[int, dict] = {}
        district_jeonse_ratios: dict[str, list[float]] = defaultdict(list)
        for c in complexes:
            latest_info = complex_latest.get(c.id)
            latest_price = latest_info[0] if latest_info else None
            latest_date = latest_info[1] if latest_info else None
            latest_utid = latest_info[2] if latest_info else None
            peak_info = complex_peak.get(c.id)
            peak_price = peak_info[0] if peak_info else None
            peak_date = peak_info[1] if peak_info else None
            recovery_pct = round(latest_price / peak_price * 100, 1) if (latest_price and peak_price) else None
            drawdown_from_peak = round((latest_price - peak_price) / peak_price * 100, 1) if (latest_price and peak_price) else None

            # 전세가율·갭 (B-1) — 전세 실거래가 없으면 None 유지(추정 금지)
            c_rents = rents_by_complex.get(c.id, [])
            if c_rents and latest_utid:
                ut_rents = [r for r in c_rents if r["unit_type_id"] == latest_utid] or c_rents
            else:
                ut_rents = c_rents
            rm = compute_rent_metrics(latest_price, ut_rents) if ut_rents else {}
            jeonse_price = rm.get("jeonse_price")
            jeonse_ratio = rm.get("jeonse_ratio")
            gap_val = rm.get("gap")
            if jeonse_ratio is not None:
                district_jeonse_ratios[(c.dong_code or "")[:5]].append(jeonse_ratio)

            # 최신 거래 기준 직전 90일 중위가 대비 할인율 (B-2)
            discount_pct = None
            discount_ref_price = None
            discount_sample_count = 0
            discount_badge = None
            if latest_price and latest_date:
                u_txs = unit_valid_txs.get((c.id, latest_utid), [])
                if len(u_txs) > BARGAIN_MIN_SAMPLES:
                    try:
                        cut90 = (date.fromisoformat(latest_date[:10]) - timedelta(days=90)).isoformat()
                        # 첫 번째(최신) 거래 자신은 제외하고 직전 90일 표본 수집
                        ref_ps = [p for (dd, p, _) in u_txs[1:] if cut90 <= dd <= latest_date]
                        discount_sample_count = len(ref_ps)
                        if discount_sample_count >= BARGAIN_MIN_SAMPLES:
                            discount_ref_price = int(round(_median(ref_ps)))
                            if discount_ref_price > 0:
                                discount_pct = round((discount_ref_price - latest_price) / discount_ref_price * 100, 1)
                                discount_badge = classify_discount_badge(discount_pct)
                    except ValueError:
                        pass

            uts = sorted(ut_by_complex.get(c.id, []), key=lambda x: x["exclusive_area"] or 0)
            entry = {
                "id": c.id,
                "name": c.name,
                "dong_code": c.dong_code,
                "address": c.address,
                "total_units": c.total_units,
                "build_year": c.build_year,
                "builder": c.builder,
                "recent_price": latest_price,
                "recent_date": latest_date,
                "peak_price": peak_price,
                "peak_date": peak_date,
                "recovery_pct": recovery_pct,
                "drawdown_from_peak": drawdown_from_peak,
                "discount_pct": discount_pct,
                "discount_ref_price": discount_ref_price,
                "discount_sample_count": discount_sample_count,
                "discount_badge": discount_badge,
                "jeonse_price": jeonse_price,
                "jeonse_ratio": jeonse_ratio,
                "gap": gap_val,
                "tx_count": complex_tx_count.get(c.id, 0),
                "unit_type_count": len(uts),
                "unit_types": uts,
            }
            complexes_index.append(entry)
            complex_lookup_dict[c.id] = entry

        # 최근 30일 급매 TOP (전체 30건 + 구별 10건)
        bargains_all = compute_recent_bargains(
            valid_tx_dicts, complex_lookup_dict, ut_map, days=30, min_discount=2.0, limit=30
        )
        bargains_by_district = {
            lawd_cd: compute_recent_bargains(
                valid_tx_dicts, complex_lookup_dict, ut_map,
                days=30, min_discount=2.0, limit=10, lawd_cd=lawd_cd,
            )
            for lawd_cd, _ in DISTRICT_LIST
        }

        # 기본 샘플 관심 단지 추천용 (예측이 존재하는 단지·평형을 우선 선택, 다양한 구에서 3개)
        sample_watchlist = []
        picked_lawds = set()
        valid_pred_keys = {
            k for k, p in pred_map.items()
            if p.get("pred_12m") and p.get("confidence") not in ("불가", None)
        }
        sorted_complexes = sorted(complexes_index, key=lambda x: x["tx_count"], reverse=True)
        for prefer_predicted in (True, False):
            if len(sample_watchlist) >= 3:
                break
            for c in sorted_complexes:
                lawd = (c["dong_code"] or "")[:5]
                if lawd in picked_lawds or not c["unit_types"] or not c["recent_price"]:
                    continue
                if prefer_predicted:
                    pred_uts = [u for u in c["unit_types"] if f"{c['id']}:{u['id']}" in valid_pred_keys]
                    if not pred_uts:
                        continue
                    best_ut = min(pred_uts, key=lambda u: abs((u["exclusive_area"] or 0) - 84.0))
                else:
                    best_ut = min(c["unit_types"], key=lambda u: abs((u["exclusive_area"] or 0) - 84.0))
                sample_watchlist.append({
                    "complex_id": c["id"],
                    "unit_type_id": best_ut["id"],
                    "target_price": int(round(c["recent_price"] * 0.95 / 1000) * 1000),
                    "alert_types": ["BELOW_TARGET", "PRICE_DROP_5"],
                })
                picked_lawds.add(lawd)
                if len(sample_watchlist) >= 3:
                    break

        # 3. Districts compare + top complexes + 36개월 거래량 히트맵 (B-6)
        district_compare = get_district_stats(db)
        for row in district_compare:
            ratios = district_jeonse_ratios.get(row["district_code"], [])
            row["avg_jeonse_ratio"] = round(sum(ratios) / len(ratios), 1) if ratios else None
        volume_matrix = get_volume_matrix(db, months=DEFAULT_BACKFILL_MONTHS)
        district_top: dict[str, list[dict]] = {}
        for lawd_cd, _ in DISTRICT_LIST:
            cids = get_complex_ids_for_district(db, lawd_cd)
            if not cids:
                district_top[lawd_cd] = []
                continue
            rows = (
                db.query(
                    Transaction.complex_id,
                    func.count().label("cnt"),
                    func.avg(Transaction.price).label("avg_price"),
                    func.avg(Transaction.area).label("avg_area"),
                )
                .filter(
                    Transaction.complex_id.in_(cids),
                    or_(Transaction.is_canceled == 0, Transaction.is_canceled.is_(None)),
                )
                .group_by(Transaction.complex_id)
                .order_by(func.count().desc())
                .limit(5)
                .all()
            )
            c_lookup = {c.id: c for c in complexes}
            top_list = []
            for cid, cnt, avg_price, avg_area in rows:
                co = c_lookup.get(cid)
                ppp = round(avg_price / (avg_area / PYEONG)) if avg_price and avg_area and avg_area > 0 else None
                top_list.append({
                    "complex_id": cid,
                    "complex_name": co.name if co else "?",
                    "tx_count": cnt,
                    "avg_price": round(avg_price) if avg_price else None,
                    "avg_price_per_pyeong": ppp,
                    "build_year": co.build_year if co else None,
                })
            district_top[lawd_cd] = top_list

        # 4. News (최신 250건 + 구별 최근 요약)
        news_rows = (
            db.query(News)
            .filter(News.published_at.isnot(None))
            .order_by(News.published_at.desc(), News.id.desc())
            .limit(250)
            .all()
        )
        news_list = [
            {
                "id": n.id,
                "title": n.title,
                "url": n.url,
                "published_at": n.published_at.isoformat() if n.published_at else None,
                "region": n.region,
                "sentiment": n.sentiment,
                "category": n.category,
                "impact_score": n.impact_score,
                "summary": n.summary,
            }
            for n in news_rows
        ]

        # 최근 뉴스 기준일(데이터 내 최신 날짜 기준 7일)로 구별 요약 산출
        latest_news_dt = news_rows[0].published_at if news_rows else datetime.utcnow()
        cutoff_7d = latest_news_dt - timedelta(days=7)
        region_summary_map: dict[str, dict] = {}
        for n in news_rows:
            if not n.region or not n.published_at or n.published_at < cutoff_7d:
                continue
            entry = region_summary_map.setdefault(n.region, {
                "region": n.region, "호재": 0, "악재": 0, "중립": 0, "total": 0,
            })
            if n.sentiment in ("호재", "악재", "중립"):
                entry[n.sentiment] += 1
            entry["total"] += 1
        region_summary = sorted(region_summary_map.values(), key=lambda x: -x["total"])

        # 5. Backfill status & tx_stats (Analysis 페이지용)
        # 당월(신고 지연 구간)은 모집단에서 제외하여 6개 구가 동일한 완료 월 창(35개월)으로 집계되게 한다 (A-4 #7).
        today_d = date.today()
        current_ym = f"{today_d.year}{str(today_d.month).zfill(2)}"
        expected_yms: set[str] = set()
        yy, mm = today_d.year, today_d.month
        for idx in range(DEFAULT_BACKFILL_MONTHS):
            ym_str = f"{yy}{str(mm).zfill(2)}"
            if idx > 0:  # 당월(idx == 0) 제외
                expected_yms.add(ym_str)
            mm -= 1
            if mm == 0:
                mm = 12
                yy -= 1
        months_expected = len(expected_yms)

        district_rows = []
        total_collected = 0
        total_zero_tx_months = 0
        for lawd_cd, name in DISTRICT_LIST:
            months_done = (
                db.query(func.count(func.distinct(CollectLog.yyyymm)))
                .filter(
                    CollectLog.dong_code == lawd_cd,
                    CollectLog.source == "backfill",
                    CollectLog.status == "ok",
                    CollectLog.count > 0,
                    CollectLog.yyyymm.in_(expected_yms),
                )
                .scalar() or 0
            )
            zero_ym_rows = (
                db.query(func.distinct(CollectLog.yyyymm))
                .filter(
                    CollectLog.dong_code == lawd_cd,
                    CollectLog.source == "backfill",
                    CollectLog.status == "ok",
                    CollectLog.count == 0,
                    CollectLog.yyyymm.in_(expected_yms),
                )
                .all()
            )
            zero_tx_yms = sorted(r[0] for r in zero_ym_rows if r[0])
            zero_tx_months = len(zero_tx_yms)
            total_zero_tx_months += zero_tx_months

            # 당월 거래 유무 확인 (이번 달 신고 대기 표기용, A-4 #6)
            cur_month_has_tx = (
                db.query(func.count(CollectLog.id))
                .filter(
                    CollectLog.dong_code == lawd_cd,
                    CollectLog.source == "backfill",
                    CollectLog.status == "ok",
                    CollectLog.count > 0,
                    CollectLog.yyyymm == current_ym,
                )
                .scalar() or 0
            ) > 0

            months_done = min(months_done, months_expected)
            cids = get_complex_ids_for_district(db, lawd_cd)
            tx_cnt = (
                db.query(func.count(Transaction.id))
                .filter(
                    Transaction.complex_id.in_(cids),
                    or_(Transaction.is_canceled == 0, Transaction.is_canceled.is_(None)),
                )
                .scalar() or 0
            ) if cids else 0
            total_collected += months_done
            district_rows.append({
                "lawd_cd": lawd_cd,
                "name": name,
                "months_collected": months_done,
                "zero_tx_months": zero_tx_months,
                "zero_tx_yms": zero_tx_yms,
                "current_month": current_ym,
                "current_month_pending": not cur_month_has_tx,
                "months_expected": months_expected,
                "percentage": round(months_done / months_expected * 100, 1) if months_expected else 0.0,
                "tx_count": tx_cnt,
            })

        total_expected = len(DISTRICT_LIST) * months_expected
        last_log = (
            db.query(CollectLog)
            .order_by(CollectLog.collected_at.desc())
            .first()
        )
        eligible_rows = (
            db.query(
                Transaction.complex_id,
                Transaction.unit_type_id,
                func.count().label("cnt"),
                func.count(func.distinct(func.substr(Transaction.deal_date, 1, 7))).label("n_months"),
            )
            .filter(
                Transaction.unit_type_id.isnot(None),
                Transaction.deal_date.isnot(None),
                or_(Transaction.is_canceled == 0, Transaction.is_canceled.is_(None)),
            )
            .group_by(Transaction.complex_id, Transaction.unit_type_id)
            .order_by(func.count().desc())
            .all()
        )
        eligible_pairs = {
            (cid, utid)
            for cid, utid, cnt, n_months in eligible_rows
            if cnt >= 12 and n_months >= 3
        }
        eligible_count = len(eligible_pairs)

        # 구별 예측 파일 분할 (pred_<lawd>.json) & 커버리지 집계 (A-2 #3, #4)
        pred_by_lawd: dict[str, dict[str, dict]] = {lawd: {} for lawd, _ in DISTRICT_LIST}
        for key, p_obj in pred_map.items():
            try:
                cid_i = int(key.split(":")[0])
            except ValueError:
                continue
            lawd = complex_lawd.get(cid_i, "other")
            pred_by_lawd.setdefault(lawd, {})[key] = p_obj

        eligible_by_lawd: dict[str, int] = defaultdict(int)
        predicted_by_lawd: dict[str, int] = defaultdict(int)
        for cid, utid in eligible_pairs:
            lawd = complex_lawd.get(cid, "other")
            eligible_by_lawd[lawd] += 1
            if f"{cid}:{utid}" in pred_map:
                predicted_by_lawd[lawd] += 1

        predicted_eligible_cnt = sum(predicted_by_lawd.values())
        prediction_coverage = {
            "eligible": eligible_count,
            "predicted": predicted_eligible_cnt,
            "total_predictions": len(pred_map),
            "pct": round(predicted_eligible_cnt / eligible_count * 100, 1) if eligible_count else 0.0,
            "by_district": {
                lawd_cd: {
                    "name": name,
                    "eligible": eligible_by_lawd.get(lawd_cd, 0),
                    "predicted": predicted_by_lawd.get(lawd_cd, 0),
                    "pct": (
                        round(predicted_by_lawd.get(lawd_cd, 0) / eligible_by_lawd[lawd_cd] * 100, 1)
                        if eligible_by_lawd.get(lawd_cd, 0) else 0.0
                    ),
                }
                for lawd_cd, name in DISTRICT_LIST
            },
        }

        c_name_map = {c.id: c.name for c in complexes}
        tx_stats = [
            {
                "complex_id": cid,
                "complex_name": c_name_map.get(cid, "?"),
                "unit_type_id": utid,
                "unit_type_label": ut_map.get(utid, {}).get("area_type", "?"),
                "tx_count": cnt,
                "eligible": cnt >= 12 and n_months >= 3,
            }
            for cid, utid, cnt, n_months in eligible_rows[:50]
        ]

        backfill_status = {
            "districts": district_rows,
            "total_months_expected": total_expected,
            "total_months_collected": total_collected,
            "total_zero_tx_months": total_zero_tx_months,
            "percentage": round(total_collected / total_expected * 100, 1) if total_expected else 0,
            "last_run_at": last_log.collected_at.strftime("%Y-%m-%d %H:%M") if last_log and last_log.collected_at else None,
            "eligible_for_prediction": eligible_count,
        }

        # 신선도 메타 (실제 최신 거래일·뉴스일·지연 일수)
        latest_deal_date = max(
            (v[1] for v in complex_latest.values() if v and v[1]),
            default=None,
        )
        latest_news_date = (
            news_rows[0].published_at.strftime("%Y-%m-%d")
            if news_rows and news_rows[0].published_at else None
        )
        data_stale_days = None
        if latest_deal_date:
            try:
                data_stale_days = max(0, (date.today() - date.fromisoformat(latest_deal_date[:10])).days)
            except ValueError:
                data_stale_days = None

        # A-4 #4: 로컬 export 시에도 최근 3일 내 수집 이력이 있으면 molit_enabled=True로 파생 + data_source 기록
        has_api_key = bool((os.getenv("MOLIT_API_KEY") or "").strip())
        recently_collected = False
        if last_log and last_log.collected_at:
            recently_collected = (datetime.utcnow() - last_log.collected_at).days <= 3
        data_source = "ci" if os.getenv("GITHUB_ACTIONS") == "true" else "local"

        # 등록 매물(호가) 스냅샷 메타 — 수집 파일이 없으면 available:false (작업 5)
        listings_index_data = None
        listings_meta = {"available": False, "as_of": None, "source": None, "complex_count": 0, "bargain_count": 0}
        try:
            _li_path = out_dir / "listings_index.json"
            if _li_path.exists():
                listings_index_data = json.loads(_li_path.read_text(encoding="utf-8"))
            if isinstance(listings_index_data, dict) and listings_index_data.get("available"):
                _li_complexes = listings_index_data.get("complexes") or {}
                _as_ofs = [b.get("as_of") for b in _li_complexes.values() if b.get("as_of")]
                listings_meta = {
                    "available": True,
                    "as_of": max(_as_ofs) if _as_ofs else (listings_index_data.get("generated_at") or "")[:10],
                    "source": listings_index_data.get("source"),
                    "complex_count": len(_li_complexes),
                    "bargain_count": sum(int(b.get("bargain_count") or 0) for b in _li_complexes.values()),
                }
        except Exception as e:
            print(f"[Export] listings_index.json 경고: {e}")

        meta = {
            "exported_at": datetime.now().strftime("%Y-%m-%d %H:%M"),
            "data_source": data_source,
            "last_collected_at": backfill_status["last_run_at"],
            "last_dong_code": last_log.dong_code if last_log else None,
            "data_latest_deal_date": latest_deal_date,
            "data_latest_news_date": latest_news_date,
            "rent_latest_date": rent_latest_date,
            "total_rents": len(all_rents),
            "data_stale_days": data_stale_days,
            "molit_enabled": has_api_key or recently_collected,
            "total_complexes": len(complexes_index),
            "total_transactions": len(all_txs) - canceled_count,
            "total_transactions_unique": len(unique_valid_keys),
            "canceled_count": canceled_count,
            "direct_deal_count": direct_deal_count,
            "total_predictions": len(pred_map),
            "prediction_coverage": prediction_coverage,
            "total_news": len(news_list),
            "backfill_status": backfill_status,
            "tx_stats": tx_stats,
            "sample_watchlist": sample_watchlist,
            "region_rules": REGION_RULES,
            "listings_available": listings_meta["available"],
            "listings_as_of": listings_meta["as_of"],
            "listings_source": listings_meta["source"],
            "listings_complex_count": listings_meta["complex_count"],
            "listings_bargain_count": listings_meta["bargain_count"],
        }

        # 6. 서버리스 알림 평가 (12-3-F: watch_targets.json -> alerts.json)
        serverless_alerts = []
        watch_targets_path = BACKEND_DIR.parent / "watch_targets.json"
        if watch_targets_path.exists():
            try:
                targets = json.loads(watch_targets_path.read_text(encoding="utf-8"))
                alert_id = 1
                now_str = datetime.now().strftime("%Y-%m-%d %H:%M")
                cut_52w = (date.today() - timedelta(days=365)).isoformat()
                for tgt in targets:
                    cid = int(tgt.get("complex_id", 0))
                    c_info = complex_lookup_dict.get(cid)
                    if not c_info:
                        continue
                    label_filter = str(tgt.get("unit_type_label") or "").strip()
                    matching_ut_ids = {
                        u["id"] for u in c_info.get("unit_types", [])
                        if not label_filter or str(u.get("area_type") or "").startswith(label_filter)
                    }
                    c_txs = [
                        t for t in valid_tx_dicts
                        if t["complex_id"] == cid and (not matching_ut_ids or t["unit_type_id"] in matching_ut_ids)
                    ]
                    if not c_txs:
                        continue
                    c_txs.sort(key=lambda x: (x["deal_date"], x["id"]), reverse=True)
                    latest = c_txs[0]
                    cur_price = latest["price"]
                    target_price = tgt.get("target_price")
                    alerts_cfg = set(tgt.get("alert") or ["BELOW_TARGET"])
                    if "BELOW_TARGET" in alerts_cfg and target_price and cur_price <= target_price:
                        rate = round(target_price / cur_price * 100, 1) if cur_price else None
                        serverless_alerts.append({
                            "id": alert_id,
                            "tx_id": latest["id"],
                            "complex_id": cid,
                            "complex_name": c_info["name"],
                            "unit_type_label": label_filter or None,
                            "alert_type": "BELOW_TARGET",
                            "price": cur_price,
                            "floor": latest.get("floor"),
                            "target_price": target_price,
                            "achievement_rate": rate,
                            "discount_pct": c_info.get("discount_pct"),
                            "deal_date": latest["deal_date"],
                            "sent_at": now_str,
                            "message": f"목표가({target_price:,}만) 이하 거래 도달: {cur_price:,}만 ({latest['deal_date']})",
                        })
                        alert_id += 1
                    if "NEW_LOW_52W" in alerts_cfg:
                        txs_52w = [t["price"] for t in c_txs if t["deal_date"] >= cut_52w]
                        if len(txs_52w) >= 3 and cur_price <= min(txs_52w):
                            serverless_alerts.append({
                                "id": alert_id,
                                "tx_id": latest["id"],
                                "complex_id": cid,
                                "complex_name": c_info["name"],
                                "unit_type_label": label_filter or None,
                                "alert_type": "NEW_LOW_52W",
                                "price": cur_price,
                                "floor": latest.get("floor"),
                                "target_price": target_price,
                                "discount_pct": c_info.get("discount_pct"),
                                "deal_date": latest["deal_date"],
                                "sent_at": now_str,
                                "message": f"52주 신저가 도달: {cur_price:,}만 ({latest['deal_date']})",
                            })
                            alert_id += 1
                    if "DISCOUNT_5" in alerts_cfg and (c_info.get("discount_pct") or 0) >= 5.0:
                        serverless_alerts.append({
                            "id": alert_id,
                            "tx_id": latest["id"],
                            "complex_id": cid,
                            "complex_name": c_info["name"],
                            "unit_type_label": label_filter or None,
                            "alert_type": "DISCOUNT_5",
                            "price": cur_price,
                            "floor": latest.get("floor"),
                            "target_price": target_price,
                            "discount_pct": c_info.get("discount_pct"),
                            "deal_date": latest["deal_date"],
                            "sent_at": now_str,
                            "message": f"직전 3개월 중위가 대비 -{c_info['discount_pct']}% 급매 포착",
                        })
                        alert_id += 1
            except Exception as e:
                print(f"[Alerts] watch_targets.json 평가 경고: {e}")

        # 6-2. 등록 매물(호가) 알림 (작업 5) — LISTING_BARGAIN / LISTING_PRICE_CUT
        # 매물 삭제는 계약을 뜻하지 않으므로 LISTING_SOLD 는 만들지 않는다.
        if isinstance(listings_index_data, dict) and listings_index_data.get("available"):
            try:
                _wt_path = BACKEND_DIR.parent / "watch_targets.json"
                _wt_targets = json.loads(_wt_path.read_text(encoding="utf-8")) if _wt_path.exists() else []
                targets_by_cid = {
                    int(t.get("complex_id", 0)): t.get("target_price")
                    for t in _wt_targets or []
                    if str(t.get("unit_type_label") or "84").startswith("84")
                }
                listing_now_str = datetime.now().strftime("%Y-%m-%d %H:%M")
                next_alert_id = len(serverless_alerts) + 1
                _list_cache: dict[str, dict] = {}
                for _cid_str, _idx_block in (listings_index_data.get("complexes") or {}).items():
                    try:
                        _cid_int = int(_cid_str)
                    except (TypeError, ValueError):
                        continue
                    _lawd = complex_lawd.get(_cid_int)
                    if not _lawd:
                        continue
                    if _lawd not in _list_cache:
                        _list_path = out_dir / f"list_{_lawd}.json"
                        _list_cache[_lawd] = (
                            json.loads(_list_path.read_text(encoding="utf-8")) if _list_path.exists() else {}
                        )
                    _block = ((_list_cache[_lawd].get("complexes") or {}).get(_cid_str)) or {}
                    _target_price = targets_by_cid.get(_cid_int)
                    _as_of = _block.get("as_of") or (_idx_block or {}).get("as_of")
                    for _lst in _block.get("listings") or []:
                        if _lst.get("status") == "삭제":
                            continue
                        _asking = _lst.get("asking_price")
                        if not _asking:
                            continue
                        _common = {
                            "listing_id": _lst.get("listing_id"),
                            "tx_id": None,
                            "complex_id": _cid_int,
                            "complex_name": (_idx_block or {}).get("complex_name") or _block.get("complex_name"),
                            "unit_type_label": str(_lst.get("area_label") or (_idx_block or {}).get("unit_area") or "84"),
                            "dong": _lst.get("dong"),
                            "floor": _lst.get("floor"),
                            "price": _asking,
                            "prev_price": _lst.get("prev_asking_price"),
                            "change_amount": _lst.get("change_amount"),
                            "change_pct": _lst.get("change_pct"),
                            "gap_pct": _lst.get("gap_pct"),
                            "status": _lst.get("status"),
                            "is_bargain": _lst.get("is_bargain"),
                            "opinion": _lst.get("summary_opinion"),
                            "target_price": _target_price,
                            "as_of": _as_of,
                            "sent_at": listing_now_str,
                        }
                        _below_target = bool(_target_price) and _asking <= int(_target_price)
                        if _lst.get("status") in ("신규", "하락") and (_lst.get("is_bargain") or _below_target):
                            serverless_alerts.append({
                                **_common,
                                "id": next_alert_id,
                                "alert_type": "LISTING_BARGAIN",
                                "message": f"목표가 이하·급매 매물: {_asking:,}만 ({_lst.get('status')})",
                            })
                            next_alert_id += 1
                        if (_lst.get("change_amount") or 0) <= -1000:
                            serverless_alerts.append({
                                **_common,
                                "id": next_alert_id,
                                "alert_type": "LISTING_PRICE_CUT",
                                "message": f"호가 인하 {(_lst.get('change_amount') or 0):+,}만",
                            })
                            next_alert_id += 1
            except Exception as e:
                print(f"[Alerts] 매물 알림 생성 경고: {e}")

        # 경량 인덱스: latest.json (대시보드·관심단지 초기 로딩 최소화용) & search_index.json (전역 검색용)
        latest_index: dict[str, dict] = {}
        unit_latest_map: dict[tuple[int, int], tuple[int, str]] = {}
        unit_max_map: dict[tuple[int, int], int] = {}
        for t in valid_tx_dicts:
            cid = t["complex_id"]
            utid = t["unit_type_id"]
            if utid is None:
                continue
            key = (cid, utid)
            if key not in unit_latest_map:
                unit_latest_map[key] = (t["price"], t["deal_date"])
            if t["price"] > unit_max_map.get(key, 0):
                unit_max_map[key] = t["price"]

        search_index = []
        for entry in complexes_index:
            cid = entry["id"]
            u_dict = {}
            for ut in entry.get("unit_types") or []:
                utid = ut["id"]
                u_lat = unit_latest_map.get((cid, utid))
                if u_lat:
                    p_obj = pred_map.get(f"{cid}:{utid}")
                    if p_obj and p_obj.get("pred_12m") and p_obj.get("confidence") not in ("불가", None):
                        u_dict[str(utid)] = [
                            u_lat[0],
                            u_lat[1],
                            unit_max_map.get((cid, utid), u_lat[0]),
                            p_obj["pred_12m"],
                            p_obj["confidence"],
                        ]
                    else:
                        u_dict[str(utid)] = [u_lat[0], u_lat[1], unit_max_map.get((cid, utid), u_lat[0])]
            if entry["recent_price"] is not None:
                latest_index[str(cid)] = {
                    "p": entry["recent_price"],
                    "d": entry["recent_date"],
                    "m": entry["peak_price"] or entry["recent_price"],
                    "u": u_dict,
                }
            search_index.append({
                "id": cid,
                "name": entry["name"],
                "dong_code": entry["dong_code"],
                "address": entry["address"],
                "total_units": entry["total_units"],
                "build_year": entry["build_year"],
                "recent_price": entry["recent_price"],
                "recent_date": entry["recent_date"],
                "discount_pct": entry["discount_pct"],
                "discount_ref_price": entry["discount_ref_price"],
                "discount_sample_count": entry["discount_sample_count"],
                "discount_badge": entry["discount_badge"],
                "jeonse_ratio": entry["jeonse_ratio"],
                "tx_count": entry["tx_count"],
                "unit_type_count": entry["unit_type_count"],
                "areas": sorted({round(u["exclusive_area"], 1) for u in (entry.get("unit_types") or []) if u.get("exclusive_area")}),
            })

        # 파일 쓰기
        total_bytes = 0
        total_bytes += _write_json(out_dir / "meta.json", meta)
        total_bytes += _write_json(out_dir / "regions.json", regions)
        total_bytes += _write_json(out_dir / "complexes.json", complexes_index)
        total_bytes += _write_json(out_dir / "latest.json", latest_index)
        total_bytes += _write_json(out_dir / "search_index.json", search_index)
        total_bytes += _write_json(out_dir / "predictions.json", pred_map)
        total_bytes += _write_json(out_dir / "districts.json", {
            "compare": district_compare,
            "top_complexes": district_top,
            "volume_matrix": volume_matrix,
        })
        total_bytes += _write_json(out_dir / "alerts.json", {
            "generated_at": datetime.now().strftime("%Y-%m-%d %H:%M"),
            "items": serverless_alerts,
        })
        total_bytes += _write_json(out_dir / "news.json", {
            "items": news_list,
            "region_summary": region_summary,
        })
        total_bytes += _write_json(out_dir / "bargains.json", {
            "latest_deal_date": latest_deal_date,
            "items": bargains_all,
            "by_district": bargains_by_district,
        })

        for lawd, c_txs in tx_by_lawd.items():
            total_bytes += _write_json(out_dir / f"tx_{lawd}.json", c_txs)
        for lawd, c_preds in pred_by_lawd.items():
            total_bytes += _write_json(out_dir / f"pred_{lawd}.json", c_preds)
        for lawd, c_rents in rent_by_lawd.items():
            total_bytes += _write_json(out_dir / f"rent_{lawd}.json", c_rents)

        # 단지 단위 실거래 JSON 분할 (A-3 #1: 상세 최초 로딩 1.8MB → 평균 2~20KB)
        complex_tx_dir = out_dir / "complex_tx"
        complex_tx_dir.mkdir(parents=True, exist_ok=True)
        written_cids: set[str] = set()
        for lawd, c_txs in tx_by_lawd.items():
            for cid_str, rows in c_txs.items():
                written_cids.add(cid_str)
                _write_json(complex_tx_dir / f"{cid_str}.json", rows)
        for old_file in complex_tx_dir.glob("*.json"):
            if old_file.stem not in written_cids:
                old_file.unlink(missing_ok=True)

        print(
            f"[Export] 완료 → {out_dir}\n"
            f"  단지 {len(complexes_index)}개 / 거래 {len(all_txs):,}건 / 뉴스 {len(news_list)}건\n"
            f"  총 JSON 크기: {total_bytes / 1024:.1f} KB ({total_bytes / 1024 / 1024:.2f} MB)"
        )
    finally:
        db.close()
        engine.dispose()


if __name__ == "__main__":
    parser = argparse.ArgumentParser(description="SweetHome 정적 배포용 JSON 스냅샷 익스포터")
    parser.add_argument(
        "--db",
        type=Path,
        default=BACKEND_DIR / "database.db",
        help="원본 SQLite DB 경로",
    )
    parser.add_argument(
        "--out",
        type=Path,
        default=BACKEND_DIR.parent / "frontend" / "public" / "data",
        help="출력 디렉토리 경로",
    )
    args = parser.parse_args()
    export_static(args.db, args.out)
