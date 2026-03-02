from __future__ import annotations

from typing import Dict
import httpx

from app.config import settings


class MapClientError(Exception):
    pass


class BaseMapClient:
    async def geocode(self, _city: str, _address: str) -> tuple[float, float]:
        raise NotImplementedError

    async def commute_minutes(
        self,
        _city: str,
        _origin: tuple[float, float],
        _destination: tuple[float, float],
        _mode: str,
    ) -> float:
        raise NotImplementedError


class AMapClient(BaseMapClient):
    BASE = "https://restapi.amap.com"

    def __init__(self, key: str):
        self.key = key

    async def geocode(self, city: str, address: str) -> tuple[float, float]:
        async with httpx.AsyncClient(timeout=20) as client:
            params = {"key": self.key, "address": address, "city": city}
            resp = await client.get(f"{self.BASE}/v3/geocode/geo", params=params)
            data = resp.json()

            if data.get("status") == "1" and data.get("geocodes"):
                location = data["geocodes"][0]["location"]
                lng, lat = location.split(",")
                return float(lng), float(lat)

            fallback_params = {"key": self.key, "address": address}
            fallback_resp = await client.get(f"{self.BASE}/v3/geocode/geo", params=fallback_params)
            fallback_data = fallback_resp.json()

        if fallback_data.get("status") == "1" and fallback_data.get("geocodes"):
            location = fallback_data["geocodes"][0]["location"]
            lng, lat = location.split(",")
            return float(lng), float(lat)

        raise MapClientError(
            f"高德地理编码失败(city={city}, address={address}): primary={data}, fallback={fallback_data}"
        )

    async def commute_minutes(
        self,
        city: str,
        origin: tuple[float, float],
        destination: tuple[float, float],
        mode: str,
    ) -> float:
        mode_map: Dict[str, str] = {
            "driving": "/v3/direction/driving",
            "walking": "/v3/direction/walking",
            "riding": "/v4/direction/bicycling",
            "transit": "/v3/direction/transit/integrated",
        }
        if mode not in mode_map:
            raise MapClientError(f"不支持的通勤方式: {mode}")

        origin_str = f"{origin[0]},{origin[1]}"
        dest_str = f"{destination[0]},{destination[1]}"

        params = {"key": self.key, "origin": origin_str, "destination": dest_str, "city": city}
        async with httpx.AsyncClient(timeout=20) as client:
            resp = await client.get(f"{self.BASE}{mode_map[mode]}", params=params)
        data = resp.json()

        # v4 接口（如骑行）使用 errcode/errmsg，v3 接口多用 status/info
        errcode = data.get("errcode")
        if errcode is not None:
            if errcode == 30007 or data.get("errmsg") == "RESULTS_ARE_EMPTY":
                return 999.0
            if errcode != 0:
                raise MapClientError(f"高德通勤查询失败: {data}")

        status = data.get("status")
        if status is not None and status != "1":
            raise MapClientError(f"高德通勤查询失败: {data}")

        try:
            if mode == "driving":
                duration = data["route"]["paths"][0]["duration"]
            elif mode == "walking":
                duration = data["route"]["paths"][0]["duration"]
            elif mode == "riding":
                duration = data["data"]["paths"][0]["duration"]
            else:
                duration = data["route"]["transits"][0]["duration"]
            return round(float(duration) / 60.0, 1)
        except (KeyError, IndexError, TypeError, ValueError):
            return 999.0


class BaiduClient(BaseMapClient):
    async def geocode(self, city: str, address: str) -> tuple[float, float]:
        raise MapClientError("百度地图适配器暂未实现，请先使用高德")

    async def commute_minutes(
        self,
        city: str,
        origin: tuple[float, float],
        destination: tuple[float, float],
        mode: str,
    ) -> float:
        raise MapClientError("百度地图适配器暂未实现，请先使用高德")


def get_map_client() -> BaseMapClient:
    provider = settings.map_provider.lower()
    if provider == "amap":
        if not settings.amap_key:
            raise MapClientError("未配置 AMAP_KEY")
        return AMapClient(settings.amap_key)

    if provider == "baidu":
        return BaiduClient()

    raise MapClientError(f"不支持的地图服务: {provider}")
