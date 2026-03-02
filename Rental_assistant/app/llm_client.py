from __future__ import annotations

import json
import re
from typing import Any, List
import httpx

from app.config import settings
from app.models import AreaCandidate


class LLMClientError(Exception):
    pass


class DeepSeekClient:
    def __init__(self, api_key: str, base_url: str, model: str):
        self.api_key = api_key
        self.base_url = base_url.rstrip("/")
        self.model = model

    @staticmethod
    def _fallback_areas(reason: str) -> List[AreaCandidate]:
        return [
            AreaCandidate(area_name="市中心", reason=f"默认候选（{reason}）", score=70),
            AreaCandidate(area_name="高新园区", reason=f"默认候选（{reason}）", score=68),
            AreaCandidate(area_name="地铁沿线", reason=f"默认候选（{reason}）", score=66),
        ]

    @staticmethod
    def _extract_json_candidate(content: str) -> str:
        text = content.strip()

        # 1) 直接就是 JSON
        if text.startswith("[") and text.endswith("]"):
            return text

        # 2) markdown fenced code block: ```json ... ``` 或 ``` ... ```
        fenced = re.search(r"```(?:json)?\s*([\s\S]*?)\s*```", text, flags=re.IGNORECASE)
        if fenced:
            block = fenced.group(1).strip()
            # 处理模型把 JSON 再包一层字符串的情况
            if (block.startswith("'") and block.endswith("'")) or (block.startswith('"') and block.endswith('"')):
                block = block[1:-1]
            block = block.replace("\\n", "\n")
            return block.strip()

        # 3) 文本中夹杂解释时，提取第一个 [] 区块
        start = text.find("[")
        end = text.rfind("]")
        if start != -1 and end != -1 and end > start:
            return text[start : end + 1]

        return text

    @staticmethod
    def _normalize_items(raw_items: Any) -> List[AreaCandidate]:
        if not isinstance(raw_items, list):
            raise ValueError("LLM 输出不是数组")

        result: List[AreaCandidate] = []
        for x in raw_items:
            if not isinstance(x, dict):
                continue
            area_name = str(x.get("area_name", "")).strip()
            reason = str(x.get("reason", "")).strip()
            score_raw = x.get("score", 0)
            try:
                score = float(score_raw)
            except (TypeError, ValueError):
                score = 0.0

            if not area_name:
                continue

            result.append(
                AreaCandidate(
                    area_name=area_name,
                    reason=reason or "模型未提供原因",
                    score=max(0.0, min(100.0, score)),
                )
            )

        if not result:
            raise ValueError("有效区域为空")
        return result[:5]

    async def infer_areas(self, city: str, company_addresses: List[str]) -> List[AreaCandidate]:
        if not self.api_key:
            return self._fallback_areas("未配置 DeepSeek Key")

        prompt = (
            f"你是租房选址顾问。城市：{city}。"
            f"公司地址列表：{company_addresses}。"
            "请给出最适合居住的5个片区，输出JSON数组，"
            "每项字段: area_name, reason, score(0-100)。不要输出其他内容。"
        )

        headers = {
            "Authorization": f"Bearer {self.api_key}",
            "Content-Type": "application/json",
        }
        payload = {
            "model": self.model,
            "messages": [
                {"role": "system", "content": "你是严谨的数据分析助手，只输出JSON。"},
                {"role": "user", "content": prompt},
            ],
            "temperature": 0.2,
        }

        async with httpx.AsyncClient(timeout=45) as client:
            resp = await client.post(f"{self.base_url}/chat/completions", headers=headers, json=payload)

        if resp.status_code == 402:
            return self._fallback_areas("DeepSeek余额不足")

        if resp.status_code >= 400:
            raise LLMClientError(f"DeepSeek请求失败: {resp.status_code} {resp.text}")

        data = resp.json()
        content = data["choices"][0]["message"]["content"]

        try:
            json_candidate = self._extract_json_candidate(content)
            items = json.loads(json_candidate)
            return self._normalize_items(items)
        except Exception:
            return self._fallback_areas("DeepSeek返回解析失败")


def get_llm_client() -> DeepSeekClient:
    return DeepSeekClient(
        api_key=settings.deepseek_api_key,
        base_url=settings.deepseek_base_url,
        model=settings.deepseek_model,
    )
