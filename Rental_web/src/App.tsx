import { useMemo, useState } from 'react';
import { recommend } from './api';
import type { CommuteMode, RecommendResponse } from './types';

interface CompanyForm {
  name: string;
  address: string;
  weight: number;
}

const modeOptions: { label: string; value: CommuteMode }[] = [
  { label: '公共交通', value: 'transit' },
  { label: '驾车', value: 'driving' },
  { label: '骑行', value: 'riding' },
  { label: '步行', value: 'walking' },
];

export function App() {
  const [city, setCity] = useState('北京');
  const [companies, setCompanies] = useState<CompanyForm[]>([
    { name: '总部', address: '北京市朝阳区望京SOHO', weight: 1 },
    { name: '分部', address: '北京市海淀区中关村软件园', weight: 0.6 },
  ]);
  const [budgetMin, setBudgetMin] = useState<number | ''>(3000);
  const [budgetMax, setBudgetMax] = useState<number | ''>(7000);
  const [maxCommuteMinutes, setMaxCommuteMinutes] = useState<number | ''>(90);
  const [modes, setModes] = useState<CommuteMode[]>(['transit', 'driving']);

  const [loading, setLoading] = useState(false);
  const [error, setError] = useState('');
  const [result, setResult] = useState<RecommendResponse | null>(null);

  const canSubmit = useMemo(() => {
    return city.trim() && companies.length > 0 && companies.every((c) => c.address.trim()) && modes.length > 0;
  }, [city, companies, modes]);

  const updateCompany = (idx: number, field: keyof CompanyForm, value: string | number) => {
    setCompanies((prev) => {
      const next = [...prev];
      next[idx] = { ...next[idx], [field]: value };
      return next;
    });
  };

  const addCompany = () => {
    setCompanies((prev) => [...prev, { name: `公司${prev.length + 1}`, address: '', weight: 1 }]);
  };

  const removeCompany = (idx: number) => {
    setCompanies((prev) => prev.filter((_, i) => i !== idx));
  };

  const toggleMode = (mode: CommuteMode) => {
    setModes((prev) => (prev.includes(mode) ? prev.filter((m) => m !== mode) : [...prev, mode]));
  };

  const onSubmit = async (e: React.FormEvent) => {
    e.preventDefault();
    if (!canSubmit) return;

    setLoading(true);
    setError('');
    setResult(null);

    try {
      const data = await recommend({
        city,
        companies: companies.map((c) => ({ ...c, weight: Number(c.weight) || 1 })),
        constraints: {
          budget_min: budgetMin === '' ? undefined : Number(budgetMin),
          budget_max: budgetMax === '' ? undefined : Number(budgetMax),
          preferred_modes: modes,
          max_commute_minutes: maxCommuteMinutes === '' ? undefined : Number(maxCommuteMinutes),
        },
      });
      setResult(data);
    } catch (err) {
      setError(err instanceof Error ? err.message : '请求失败');
    } finally {
      setLoading(false);
    }
  };

  return (
    <div className="page">
      <header className="hero">
        <h1>Rental Assistant</h1>
        <p>基于通勤时间、租金与交通便利度，智能筛选高性价比租房区域与房源。</p>
      </header>

      <main className="grid">
        <section className="card">
          <h2>筛选条件</h2>
          <form onSubmit={onSubmit} className="form">
            <label>
              城市
              <input value={city} onChange={(e) => setCity(e.target.value)} placeholder="例如：北京" />
            </label>

            <div className="companies-header">
              <h3>公司地址（可多个）</h3>
              <button type="button" onClick={addCompany} className="btn ghost">新增</button>
            </div>

            {companies.map((company, idx) => (
              <div key={idx} className="company-row">
                <input
                  value={company.name}
                  onChange={(e) => updateCompany(idx, 'name', e.target.value)}
                  placeholder="公司名称"
                />
                <input
                  value={company.address}
                  onChange={(e) => updateCompany(idx, 'address', e.target.value)}
                  placeholder="公司地址"
                />
                <input
                  type="number"
                  step="0.1"
                  value={company.weight}
                  onChange={(e) => updateCompany(idx, 'weight', Number(e.target.value))}
                  placeholder="权重"
                />
                <button
                  type="button"
                  className="btn danger"
                  onClick={() => removeCompany(idx)}
                  disabled={companies.length === 1}
                >
                  删除
                </button>
              </div>
            ))}

            <div className="inline-fields">
              <label>
                最低预算
                <input
                  type="number"
                  value={budgetMin}
                  onChange={(e) => setBudgetMin(e.target.value === '' ? '' : Number(e.target.value))}
                />
              </label>
              <label>
                最高预算
                <input
                  type="number"
                  value={budgetMax}
                  onChange={(e) => setBudgetMax(e.target.value === '' ? '' : Number(e.target.value))}
                />
              </label>
              <label>
                最大通勤(分钟)
                <input
                  type="number"
                  value={maxCommuteMinutes}
                  onChange={(e) => setMaxCommuteMinutes(e.target.value === '' ? '' : Number(e.target.value))}
                />
              </label>
            </div>

            <div>
              <h3>通勤方式</h3>
              <div className="chips">
                {modeOptions.map((option) => (
                  <button
                    key={option.value}
                    type="button"
                    onClick={() => toggleMode(option.value)}
                    className={`chip ${modes.includes(option.value) ? 'active' : ''}`}
                  >
                    {option.label}
                  </button>
                ))}
              </div>
            </div>

            <button type="submit" className="btn primary" disabled={!canSubmit || loading}>
              {loading ? '分析中...' : '开始推荐'}
            </button>
          </form>
        </section>

        <section className="card result-card">
          <h2>推荐结果</h2>
          {error && <div className="error">{error}</div>}
          {!error && !result && <p className="muted">提交条件后，这里将展示推荐区域与房源。</p>}

          {result && (
            <div className="result-wrap">
              <div className="summary">{result.summary}</div>

              <h3>优先区域</h3>
              <div className="areas">
                {result.top_areas.map((area) => (
                  <article key={area.area_name} className="area-item">
                    <div className="area-head">
                      <strong>{area.area_name}</strong>
                      <span>评分 {area.score}</span>
                    </div>
                    <p>{area.reason}</p>
                  </article>
                ))}
              </div>

              <h3>高性价比房源</h3>
              <div className="listings">
                {result.top_listings.map((item, idx) => (
                  <article key={`${item.title}-${idx}`} className="listing-item">
                    <div className="listing-head">
                      <strong>{item.title}</strong>
                      <span className="price">¥{item.rent}/月</span>
                    </div>
                    <p>{item.area_name} · {item.room_type} · 来源: {item.source}</p>
                    <p>距站点：{item.distance_to_station_m ?? '-'}m</p>
                    <div className="commute-row">
                      {item.commute.map((c) => (
                        <span key={c.mode} className="commute-tag">{c.mode}: {c.minutes}分钟</span>
                      ))}
                    </div>
                    {item.detail_url && (
                      <a href={item.detail_url} target="_blank" rel="noreferrer">查看详情</a>
                    )}
                  </article>
                ))}
              </div>
            </div>
          )}
        </section>
      </main>
    </div>
  );
}
