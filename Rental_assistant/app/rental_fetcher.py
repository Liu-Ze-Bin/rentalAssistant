from __future__ import annotations

import re
from typing import Iterable, List, Optional

import httpx
from bs4 import BeautifulSoup

from app.models import CommuteTime, HouseListing


class RentalFetcher:
    """
    多站点抓取器（安居客 / 贝壳 / 我爱我家 / 链家）。

    说明：
    1) 站点会有反爬策略，可能导致部分请求失败；本实现会自动容错并降级为 mock 数据，保证流程可用。
    2) 已支持“按城市/区域关键词生成平台专用 URL slug”的多候选探测。
    3) 建议优先使用官方开放 API 或经授权的数据服务。
    """

    USER_AGENT = (
        "Mozilla/5.0 (Windows NT 10.0; Win64; x64) "
        "AppleWebKit/537.36 (KHTML, like Gecko) "
        "Chrome/124.0.0.0 Safari/537.36"
    )

    # 城市级区域关键词 -> 各平台 slug（示例覆盖常见上海区域，可按需扩展）
    AREA_SLUG_MAP = {
        "上海": {
            "陆家嘴": {"anjuke": "lujiazui", "beike": "lujiazui", "5i5j": "lujiazui", "lianjia": "lujiazui"},
            "世纪公园": {
                "anjuke": "shijigongyuan",
                "beike": "shijigongyuan",
                "5i5j": "shijigongyuan",
                "lianjia": "shijigongyuan",
            },
            "静安寺": {"anjuke": "jingansi", "beike": "jingansi", "5i5j": "jingansi", "lianjia": "jingansi"},
            "花木": {"anjuke": "huamu", "beike": "huamu", "5i5j": "huamu", "lianjia": "huamu"},
            "南京西路": {
                "anjuke": "nanjingxilu",
                "beike": "nanjingxilu",
                "5i5j": "nanjingxilu",
                "lianjia": "nanjingxilu",
            },
            "浦东": {"anjuke": "pudongxinqu", "beike": "pudongxinqu", "5i5j": "pudong", "lianjia": "pudongxinqu"},
            "徐汇": {"anjuke": "xuhui", "beike": "xuhui", "5i5j": "xuhui", "lianjia": "xuhui"},
            "静安": {"anjuke": "jingan", "beike": "jingan", "5i5j": "jingan", "lianjia": "jingan"},
        }
    }

    async def fetch_by_areas(self, city: str, areas: List[str]) -> List[HouseListing]:
        listings: List[HouseListing] = []
        for area in areas:
            listings.extend(await self._crawl_anjuke(city, area))
            listings.extend(await self._crawl_beike(city, area))
            listings.extend(await self._crawl_5i5j(city, area))
            listings.extend(await self._crawl_lianjia(city, area))

        if listings:
            return listings[:60]

        return self._mock_listings(areas)

    async def _crawl_anjuke(self, city: str, area: str) -> List[HouseListing]:
        urls = [
            f"https://{self._city_slug(city)}.zu.anjuke.com/fangyuan/{slug}/"
            for slug in self._area_slug_candidates(city, area, "anjuke")
        ]
        return await self._crawl_from_urls(urls, "安居客", area)

    async def _crawl_beike(self, city: str, area: str) -> List[HouseListing]:
        urls = [
            f"https://{self._city_slug(city)}.zu.ke.com/zufang/{slug}/"
            for slug in self._area_slug_candidates(city, area, "beike")
        ]
        return await self._crawl_from_urls(urls, "贝壳", area)

    async def _crawl_5i5j(self, city: str, area: str) -> List[HouseListing]:
        urls = [
            f"https://{self._city_slug(city)}.5i5j.com/zufang/{slug}/"
            for slug in self._area_slug_candidates(city, area, "5i5j")
        ]
        return await self._crawl_from_urls(urls, "我爱我家", area)

    async def _crawl_lianjia(self, city: str, area: str) -> List[HouseListing]:
        urls = [
            f"https://{self._city_slug(city)}.lianjia.com/zufang/{slug}/"
            for slug in self._area_slug_candidates(city, area, "lianjia")
        ]
        return await self._crawl_from_urls(urls, "链家", area)

    async def _crawl_from_urls(self, urls: List[str], source: str, fallback_area: str) -> List[HouseListing]:
        for url in urls:
            listings = await self._crawl_generic_page(url, source, fallback_area)
            if listings:
                return listings
        return []

    async def _crawl_generic_page(self, url: str, source: str, fallback_area: str) -> List[HouseListing]:
        try:
            async with httpx.AsyncClient(timeout=15, follow_redirects=True) as client:
                resp = await client.get(url, headers={"User-Agent": self.USER_AGENT})
            if resp.status_code >= 400:
                return []
            return self._parse_html_listings(resp.text, source, resp.url.__str__(), fallback_area)
        except Exception:
            return []

    def _parse_html_listings(
        self,
        html: str,
        source: str,
        base_url: str,
        fallback_area: str,
    ) -> List[HouseListing]:
        soup = BeautifulSoup(html, "lxml")

        cards = soup.select(
            ".content__list--item, .list-item, .zu-itemmod, .house-list-item, .m-content .list > li"
        )

        listings: List[HouseListing] = []
        for card in cards[:12]:
            title = self._first_text(card, [".content__list--item--title a", "h3", ".title", "a"]) or "房源"
            price_text = self._first_text(card, [".content__list--item-price em", ".price", ".strongbox", ".num"])
            rent = self._extract_price(price_text) or 0

            room_type = self._extract_room_type(card.get_text(" ", strip=True)) or "未知"
            area_name = self._extract_area_name(card.get_text(" ", strip=True)) or fallback_area

            link = self._first_attr(card, [".content__list--item--title a", "a"], "href")
            detail_url = self._normalize_url(base_url, link)

            if not title:
                continue

            listings.append(
                HouseListing(
                    source=source,
                    title=title,
                    area_name=area_name,
                    rent=rent if rent > 0 else 3500,
                    room_type=room_type,
                    commute=[
                        CommuteTime(mode="transit", minutes=40),
                        CommuteTime(mode="driving", minutes=30),
                    ],
                    distance_to_station_m=None,
                    detail_url=detail_url,
                )
            )

        return listings

    @staticmethod
    def _first_text(node: BeautifulSoup, selectors: Iterable[str]) -> Optional[str]:
        for sel in selectors:
            found = node.select_one(sel)
            if found:
                text = found.get_text(" ", strip=True)
                if text:
                    return text
        return None

    @staticmethod
    def _first_attr(node: BeautifulSoup, selectors: Iterable[str], attr: str) -> Optional[str]:
        for sel in selectors:
            found = node.select_one(sel)
            if found and found.has_attr(attr):
                return str(found.get(attr))
        return None

    @staticmethod
    def _extract_price(text: Optional[str]) -> Optional[int]:
        if not text:
            return None
        m = re.search(r"(\d{3,6})", text.replace(",", ""))
        return int(m.group(1)) if m else None

    @staticmethod
    def _extract_room_type(text: str) -> Optional[str]:
        m = re.search(r"(\d室\d厅|\d居)", text)
        return m.group(1) if m else None

    @staticmethod
    def _extract_area_name(text: str) -> Optional[str]:
        m = re.search(r"(浦东|徐汇|静安|黄浦|长宁|普陀|虹口|杨浦|闵行|宝山|松江|嘉定|青浦|奉贤|金山)", text)
        return m.group(1) if m else None

    @staticmethod
    def _normalize_url(base: str, link: Optional[str]) -> Optional[str]:
        if not link:
            return None
        if link.startswith("http://") or link.startswith("https://"):
            return link
        if link.startswith("//"):
            return f"https:{link}"
        if link.startswith("/"):
            m = re.match(r"^(https?://[^/]+)", base)
            host = m.group(1) if m else ""
            return f"{host}{link}"
        return link

    @staticmethod
    def _city_slug(city: str) -> str:
        mapping = {
            "上海": "sh",
            "北京": "bj",
            "广州": "gz",
            "深圳": "sz",
            "杭州": "hz",
            "南京": "nj",
            "苏州": "su",
            "成都": "cd",
            "武汉": "wh",
        }
        return mapping.get(city, "sh")

    def _area_slug_candidates(self, city: str, area: str, platform: str) -> List[str]:
        city_map = self.AREA_SLUG_MAP.get(city, {})

        # 1) 精确命中关键词映射
        if area in city_map and platform in city_map[area]:
            mapped = city_map[area][platform]
            return [mapped, self._sanitize_slug(area)]

        # 2) 包含命中关键词映射
        for keyword, platform_map in city_map.items():
            if keyword in area and platform in platform_map:
                return [platform_map[platform], self._sanitize_slug(area)]

        # 3) 兜底 slug：去空白、中文符号，保留字母数字和中划线
        return [self._sanitize_slug(area), ""]

    @staticmethod
    def _sanitize_slug(area: str) -> str:
        # 对中文场景通常仍建议用映射；此处为兜底格式化
        s = area.strip().lower()
        s = re.sub(r"[\s/\\]+", "-", s)
        s = re.sub(r"[^\w\-\u4e00-\u9fa5]", "", s)
        s = s.strip("-")
        return s

    @staticmethod
    def _mock_listings(areas: List[str]) -> List[HouseListing]:
        listings: List[HouseListing] = []
        for i, area in enumerate(areas):
            listings.append(
                HouseListing(
                    source="mock-anjuke",
                    title=f"{area} 精装一居 {40 + i}㎡",
                    area_name=area,
                    rent=3200 + i * 300,
                    room_type="1室1厅",
                    commute=[
                        CommuteTime(mode="transit", minutes=35 + i * 2),
                        CommuteTime(mode="driving", minutes=28 + i * 2),
                    ],
                    distance_to_station_m=450 + i * 60,
                    detail_url="https://example.com/listing/mock-a",
                )
            )
            listings.append(
                HouseListing(
                    source="mock-lianjia",
                    title=f"{area} 地铁口两居 {55 + i}㎡",
                    area_name=area,
                    rent=4200 + i * 400,
                    room_type="2室1厅",
                    commute=[
                        CommuteTime(mode="transit", minutes=30 + i * 2),
                        CommuteTime(mode="driving", minutes=25 + i * 2),
                    ],
                    distance_to_station_m=280 + i * 50,
                    detail_url="https://example.com/listing/mock-b",
                )
            )
        return listings
