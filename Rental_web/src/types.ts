export type CommuteMode = 'transit' | 'driving' | 'riding' | 'walking';

export interface CompanyAddress {
  name: string;
  address: string;
  weight: number;
}

export interface SearchConstraints {
  budget_min?: number;
  budget_max?: number;
  preferred_modes: CommuteMode[];
  max_commute_minutes?: number;
}

export interface RecommendRequest {
  city: string;
  companies: CompanyAddress[];
  constraints: SearchConstraints;
}

export interface CommuteTime {
  mode: CommuteMode;
  minutes: number;
}

export interface AreaCandidate {
  area_name: string;
  reason: string;
  score: number;
}

export interface HouseListing {
  source: string;
  title: string;
  area_name: string;
  rent: number;
  room_type: string;
  commute: CommuteTime[];
  distance_to_station_m?: number;
  detail_url?: string;
}

export interface RecommendResponse {
  city: string;
  top_areas: AreaCandidate[];
  top_listings: HouseListing[];
  summary: string;
}
