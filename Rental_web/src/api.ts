import type { RecommendRequest, RecommendResponse } from './types';

const API_BASE_URL = import.meta.env.VITE_API_BASE_URL || 'http://127.0.0.1:8000';

export async function recommend(payload: RecommendRequest): Promise<RecommendResponse> {
  const resp = await fetch(`${API_BASE_URL}/recommend`, {
    method: 'POST',
    headers: {
      'Content-Type': 'application/json',
    },
    body: JSON.stringify(payload),
  });

  if (!resp.ok) {
    const text = await resp.text();
    throw new Error(`请求失败(${resp.status}): ${text}`);
  }

  return resp.json() as Promise<RecommendResponse>;
}
