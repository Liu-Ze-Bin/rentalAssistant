from typing import List, Literal, Optional
from pydantic import BaseModel, Field


CommuteMode = Literal["transit", "driving", "riding", "walking"]


class CompanyAddress(BaseModel):
    name: str = Field(..., description="公司名称")
    address: str = Field(..., description="公司地址")
    weight: float = Field(1.0, description="该公司地址通勤权重")


class SearchConstraints(BaseModel):
    budget_min: Optional[int] = Field(None, description="最低预算")
    budget_max: Optional[int] = Field(None, description="最高预算")
    preferred_modes: List[CommuteMode] = Field(default_factory=lambda: ["transit", "driving"])
    max_commute_minutes: Optional[int] = Field(90, description="可接受的最大通勤分钟")


class RecommendRequest(BaseModel):
    city: str
    companies: List[CompanyAddress]
    constraints: SearchConstraints


class CommuteTime(BaseModel):
    mode: CommuteMode
    minutes: float


class AreaCandidate(BaseModel):
    area_name: str
    reason: str
    score: float


class HouseListing(BaseModel):
    source: str
    title: str
    area_name: str
    rent: int
    room_type: str
    commute: List[CommuteTime]
    distance_to_station_m: Optional[int] = None
    detail_url: Optional[str] = None


class RecommendResponse(BaseModel):
    city: str
    top_areas: List[AreaCandidate]
    top_listings: List[HouseListing]
    summary: str
