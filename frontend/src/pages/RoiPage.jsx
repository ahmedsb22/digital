import { useEffect, useMemo, useState } from 'react'
import { api } from '../api.js'
import { formatDate } from '../utils.js'

const money = (v) => Number(v || 0).toLocaleString('fr-FR', { style: 'currency', currency: 'USD', maximumFractionDigits: 4 })
const compact = (v) => Number(v || 0).toLocaleString('fr-FR')

function Kpi({ label, value, hint, tone = 'indigo', icon }) {
  return (
    <div className={`kpi kpi-${tone}`}>
      <div className="kpi-icon">{icon}</div>
      <div className="kpi-body">
        <div className="kpi-label">{label}</div>
        <div className="kpi-value">{value}</div>
        <div className="kpi-hint">{hint}</div>
      </div>
    </div>
  )
}

function Gauge({ value, label }) {
  const pct = Math.max(0, Math.min(100, value || 0))
  return (
    <div className="gauge">
      <div className="gauge-ring" style={{ background: `conic-gradient(#10b981 ${pct}%, #e2e8f0 0)` }}>
        <div className="gauge-hole"><span>{pct}%</span></div>
      </div>
      <div className="gauge-label">{label}</div>
    </div>
  )
}

function AreaChart({ rows, valueKey, format, color = '#6366f1', ariaLabel }) {
  const data = rows.map((r) => Number(r[valueKey]) || 0)
  const w = 560, h = 200, padL = 64, padR = 12, padT = 12, padB = 26
  const max = Math.max(0.0001, ...data)
  const n = data.length
  const innerW = w - padL - padR
  const innerH = h - padT - padB
  const x = (i) => padL + (n <= 1 ? innerW / 2 : (i / (n - 1)) * innerW)
  const y = (v) => padT + innerH - (v / max) * innerH
  const pts = data.map((v, i) => [x(i), y(v)])
  const line = pts.map((p) => p.join(',')).join(' ')
  const area = `${padL},${padT + innerH} ${line} ${padL + innerW},${padT + innerH}`
  if (n === 0) return <div className="chart-empty">Aucune donnée</div>
  const yTicks = [0, 0.5, 1]
  const xIdx = n <= 1 ? [0] : [0, Math.floor((n - 1) / 2), n - 1]
  return (
    <svg className="area-chart" viewBox={`0 0 ${w} ${h}`} role="img" aria-label={ariaLabel}>
      {yTicks.map((t) => {
        const yy = padT + innerH - t * innerH
        return (
          <g key={t}>
            <line x1={padL} y1={yy} x2={padL + innerW} y2={yy} stroke="#eef2f7" strokeWidth="1" />
            <text x={padL - 6} y={yy + 3} textAnchor="end" fontSize="9" fill="#94a3b8">{format(max * t)}</text>
          </g>
        )
      })}
      <polygon points={area} fill={color} opacity="0.12" />
      <polyline points={line} fill="none" stroke={color} strokeWidth="2.5" strokeLinejoin="round" strokeLinecap="round" />
      {pts.map((p, i) => <circle key={i} cx={p[0]} cy={p[1]} r="3" fill={color} />)}
      {xIdx.map((i) => (
        <text key={i} x={x(i)} y={h - 8} textAnchor="middle" fontSize="9" fill="#94a3b8">
          {formatDate(rows[i].report_date).slice(0, 10)}
        </text>
      ))}
    </svg>
  )
}

function StackedBars({ rows }) {
  const data = rows.slice(-14)
  const max = Math.max(1, ...data.map((r) => (Number(r.total_prompt_tokens) || 0) + (Number(r.total_output_tokens) || 0)))
  if (data.length === 0) return <div className="chart-empty">Aucune donnée</div>
  return (
    <div className="stacked-bars">
      {data.map((r) => {
        const p = Number(r.total_prompt_tokens) || 0
        const o = Number(r.total_output_tokens) || 0
        const total = p + o
        return (
          <div key={r.report_date} className="sb-col" title={`${formatDate(r.report_date).slice(0, 10)} · ${compact(total)} tokens`}>
            <div className="sb-stack" style={{ height: `${(total / max) * 100}%` }}>
              <div className="sb-seg sb-out" style={{ flex: o }} />
              <div className="sb-seg sb-in" style={{ flex: p }} />
            </div>
          </div>
        )
      })}
    </div>
  )
}

function SplitBar({ success, failed }) {
  const total = (success || 0) + (failed || 0) || 1
  const sp = ((success || 0) / total) * 100
  return (
    <div className="split-bar">
      <div className="split-track">
        <div className="split-seg ok" style={{ width: `${sp}%` }} />
        <div className="split-seg ko" style={{ width: `${100 - sp}%` }} />
      </div>
      <div className="split-legend">
        <span><i className="dot ok" />Réussis {compact(success)}</span>
        <span><i className="dot ko" />Échecs {compact(failed)}</span>
      </div>
    </div>
  )
}

export default function RoiPage() {
  const [summary, setSummary] = useState(null)
  const [daily, setDaily] = useState([])
  const [days, setDays] = useState(30)
  const [loading, setLoading] = useState(true)
  const [error, setError] = useState('')

  useEffect(() => {
    let cancelled = false
    setLoading(true)
    Promise.allSettled([api('/ai/roi/summary'), api(`/ai/roi/daily?days=${days}`)])
      .then(([sum, rows]) => {
        if (cancelled) return
        if (sum.status === 'fulfilled') setSummary(sum.value)
        if (rows.status === 'fulfilled') setDaily(rows.value?.rows || [])
        if (sum.status === 'rejected' && rows.status === 'rejected') setError(sum.reason?.message || 'ROI indisponible')
        setLoading(false)
      })
    return () => { cancelled = true }
  }, [days])

  const totals = summary?.totals || {}
  const model = summary?.model || {}
  const totalTokens = (totals.total_prompt_tokens || 0) + (totals.total_output_tokens || 0)
  const successRate = totals.total_calls ? Math.round((totals.successful_calls / totals.total_calls) * 100) : 0
  const chart = useMemo(() => [...daily].reverse(), [daily])
  const avgLatency = chart.length ? Math.round(chart.reduce((s, r) => s + (r.avg_latency_ms || 0), 0) / chart.length) : 0
  const fbTotal = (totals.positive_feedback || 0) + (totals.negative_feedback || 0)
  const fbPos = fbTotal ? Math.round(((totals.positive_feedback || 0) / fbTotal) * 100) : 0

  return (
    <div className="dashboard">
      <div className="page-head">
        <div>
          <h2 style={{ fontSize: 20 }}>ROI &amp; FinOps</h2>
          <p>Coût des appels LLM, qualité, retours utilisateurs et valeur estimée.</p>
          <span className="live-badge">● Temps réel · v_roi_daily</span>
        </div>
        <div className="toolbar" style={{ margin: 0 }}>
          <select className="select" value={days} onChange={(e) => setDays(Number(e.target.value))}>
            <option value={7}>7 derniers jours</option>
            <option value={30}>30 derniers jours</option>
            <option value={90}>90 derniers jours</option>
          </select>
        </div>
      </div>

      {error && <div className="alert">{error}</div>}

      <section className="kpi-grid">
        {loading ? (
          Array.from({ length: 6 }).map((_, i) => <div key={i} className="kpi skeleton" />)
        ) : (
          <>
            <Kpi icon="＄" tone="emerald" label="Coût LLM cumulé" value={money(totals.total_cost_usd)} hint={`${compact(totals.total_calls)} appels`} />
            <Kpi icon="⬡" tone="cyan" label="Tokens consommés" value={compact(totalTokens)} hint="prompt + complétion" />
            <Kpi icon="✦" tone="amber" label="Valeur nette estimée" value={money(totals.estimated_net_value)} hint="temps économisé − coût LLM" />
            <Kpi icon="◔" tone="indigo" label="Latence moyenne" value={`${avgLatency} ms`} hint="sur la période" />
            <Kpi icon="✓" tone="emerald" label="Feedback positif" value={`${fbPos} %`} hint={`${compact(totals.positive_feedback)} / ${compact(fbTotal)}`} />
          </>
        )}
      </section>

      <div className="dash-grid">
        <section className="card dash-card">
          <div className="dash-card-head">
            <div>
              <h3>Coût LLM quotidien</h3>
              <p>Estimation FinOps (USD) — courbe de tendance.</p>
            </div>
          </div>
          {loading ? <div className="dash-empty skeleton-lines" /> : <AreaChart rows={chart} valueKey="total_cost_usd" format={money} ariaLabel="Coût LLM par jour" />}
          <div className="chart-legend"><span className="dot" style={{ background: '#6366f1' }} /> Coût (USD)</div>
        </section>

        <section className="card dash-card">
          <div className="dash-card-head">
            <div>
              <h3>Tokens par jour</h3>
              <p>Prompt (bas) + complétion (haut).</p>
            </div>
          </div>
          {loading ? <div className="dash-empty skeleton-lines" /> : <StackedBars rows={chart} />}
          <div className="chart-legend">
            <span className="dot" style={{ background: '#22d3ee' }} /> Prompt
            <span className="dot" style={{ background: '#6366f1' }} /> Complétion
          </div>
        </section>

        <aside className="dash-side">
          <section className="card dash-card gauge-card">
            <div className="dash-card-head"><div><h3>Qualité de service</h3><p>Taux de succès des appels LLM.</p></div></div>
            <Gauge value={successRate} label="appels réussis" />
          </section>

          <section className="card dash-card">
            <div className="dash-card-head"><div><h3>Répartition des appels</h3><p>Succès vs échecs (LLM).</p></div></div>
            <SplitBar success={totals.successful_calls || 0} failed={(totals.total_calls || 0) - (totals.successful_calls || 0)} />
          </section>

          <section className="card dash-card assistant-card">
            <div className="assistant-orb">✦</div>
            <h3>Modèle champion (ML)</h3>
            <p className="model-role">Classifie automatiquement les tickets en 5 catégories pour accélérer le tri ; la suggestion est <strong>toujours validée par un humain</strong>.</p>
            <div className="model-f1">
              <span>F1 (test réel)</span>
              <strong>{model.real_f1 != null ? Number(model.real_f1).toFixed(3) : (model.f1 != null ? Number(model.f1).toFixed(3) : '—')}</strong>
            </div>
            <div className="health-row"><span>F1 synthétique</span><strong>{model.f1 != null ? Number(model.f1).toFixed(3) : '—'}</strong></div>
            <div className="health-row"><span>Seuil d'abstention</span><strong>{model.abstention_threshold != null ? model.abstention_threshold : '—'}</strong></div>
            <div className="health-row sha-row"><span>SHA dataset</span><code className="sha">{model.dataset_sha || '—'}</code></div>
          </section>
        </aside>
      </div>
    </div>
  )
}