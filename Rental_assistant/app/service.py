from __future__ import annotations

from typing import List

from app.llm_client import get_llm_client
from app.map_client import MapClientError, get_map_client
from app.models import (
    AreaCandidate,
    CommuteTime,
    HouseListing,
    RecommendRequest,
    RecommendResponse,
)
from app.rental_fetcher import RentalFetcher


async def _compute_listing_score(listing: HouseListing, budget_max: int | None) -> float:
    commute_avg = sum(x.minutes for x in listing.commute) / max(len(listing.commute), 1)
    commute_score = max(0.0, 100.0 - commute_avg)

    if budget_max:
        rent_score = max(0.0, 100.0 - max(0, listing.rent - budget_max) / budget_max * 100)
    else:
        rent_score = max(0.0, 100.0 - listing.rent / 100)

    station_score = max(0.0, 100.0 - (listing.distance_to_station_m or 1000) / 20)
    return round(0.5 * commute_score + 0.35 * rent_score + 0.15 * station_score, 2)


async def recommend_houses(req: RecommendRequest) -> RecommendResponse:
    llm = get_llm_client()
    map_client = get_map_client()

    area_candidates: List[AreaCandidate] = await llm.infer_areas(
        city=req.city,
        company_addresses=[x.address for x in req.companies],
    )

    areas = [x.area_name for x in area_candidates]
    fetcher = RentalFetcher()
    listings = await fetcher.fetch_by_areas(req.city, areas)

    # 使用地图API重新计算每个房源到首个公司的通勤时间（可扩展为多公司加权）
    main_company = req.companies[0]

    skipped_geocode = 0
    company_lnglat = None
    try:
        company_lnglat = await map_client.geocode(req.city, main_company.address)
    except MapClientError:
        # 公司地址解析失败：保留抓取器给出的默认通勤时间，避免整次请求失败
        company_lnglat = None

    enriched: List[HouseListing] = []
    for listing in listings:
        # 若公司地址无法解析，直接保留默认通勤数据
        if company_lnglat is None:
            enriched.append(listing)
            continue

        try:
            home_lnglat = await map_client.geocode(req.city, listing.area_name)
        except MapClientError:
            skipped_geocode += 1
            enriched.append(listing)
            continue

        commute_items: List[CommuteTime] = []
        for mode in req.constraints.preferred_modes:
            minutes = await map_client.commute_minutes(
                city=req.city,
                origin=home_lnglat,
                destination=company_lnglat,
                mode=mode,
            )
            commute_items.append(CommuteTime(mode=mode, minutes=minutes))
        listing.commute = commute_items
        enriched.append(listing)

    scored = []
    for item in enriched:
        score = await _compute_listing_score(item, req.constraints.budget_max)
        scored.append((score, item))

    scored.sort(key=lambda x: x[0], reverse=True)
    top_listings = [x[1] for x in scored[:10]]
    top_areas = area_candidates[:5]

    fallback_hint = f"（其中{skipped_geocode}套房源因地理编码失败已使用默认通勤时间）" if skipped_geocode else ""
    summary = (
        f"基于{len(req.companies)}个公司地址、{len(req.constraints.preferred_modes)}种通勤方式和预算约束，"
        f"已筛选出{len(top_areas)}个优先区域与{len(top_listings)}套高性价比房源。{fallback_hint}"
    )

    return RecommendResponse(
        city=req.city,
        top_areas=top_areas,
        top_listings=top_listings,
        summary=summary,
    )
