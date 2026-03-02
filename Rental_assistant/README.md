# Rental Assistant

一个用于租房决策的后端应用原型：
- 输入多个公司地址
- 调用地图API计算通勤（公共交通/驾车/骑行/步行）
- 调用 DeepSeek 初筛候选居住区域
- 聚合租房房源信息
- 基于通勤时长、租金、交通便利度做性价比排序

## 1. 安装

```bash
cd Rental_assistant
python -m venv .venv
source .venv/Scripts/activate
pip install -r requirements.txt
```

## 2. 配置

编辑 `env.example`：
- `MAP_PROVIDER=amap`
- `AMAP_KEY=你的高德key`
- `DEEPSEEK_API_KEY=你的deepseek key`

> 说明：如果未配置 `DEEPSEEK_API_KEY`，系统会使用内置兜底区域候选，方便联调。

## 3. 启动

```bash
uvicorn app.main:app --reload --port 8000
```

## 4. 调用示例

`POST /recommend`

```json
{
  "city": "北京",
  "companies": [
    {"name": "总部", "address": "北京市朝阳区望京SOHO", "weight": 1.0},
    {"name": "分部", "address": "北京市海淀区中关村软件园", "weight": 0.6}
  ],
  "constraints": {
    "budget_min": 3000,
    "budget_max": 7000,
    "preferred_modes": ["transit", "driving", "walking"],
    "max_commute_minutes": 90
  }
}
```

## 5. 下一步建议

1. 将 `app/rental_fetcher.py` 替换为各平台合规 API 适配器。
2. 增加房源去重与异常值过滤（价格离群点）。
3. 增加多公司加权通勤时间（当前以第一公司地址为主）。
4. 接入前端可视化（地图热区 + 房源卡片 + 可解释推荐理由）。
