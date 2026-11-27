import { useEffect, useState } from 'react'
import { api } from '../api.js'
import { formatDate } from '../utils.js'

function money(value) {
  const number = Number(value || 0)
  return number.toLocaleString('fr-FR', { style: 'currency', currency: 'USD', maximumFractionDigits: 4 })
}
function compact(value) {
  return Number(value || 0).toLocaleString('fr-FR')
}

function Kpi({ label, value, hint, tone, icon }) {
  return (
    <div className={`kpi kpi-${tone || 'indigo'}`}>
      <div className="kpi-icon">{icon}</div>
      <div className="kpi-body">
        <div className="kpi-label">{label}</div>
        <div className="kpi-value">{value}</div>
        <div className="kpi-hint">{hint}</div>
      </div>
    </div>
  )
}

function BarChart({ rows, valueKey, format, label, ariaLabel }) {
  const max = Math.max(0.0001, ...rows.map((r) => Number(r[valueKey]) || 0))
  return (
    <div className="bar-chart" role="img" aria-label={ariaLabel}>
      {rows.map((row) => (
        <div key={row.report_date} className="bar-row">
          <div className="bar-label">{formatDate(row.report_date).slice(0, 10)}</div>
          <div className="bar-track">
            <div className="bar-fill" style={{ width: `${Math.max(2, ((Number(row[valueKey]) || 0) / max) * 100)}%` }} />
          </div>
          <div className="bar-value">{format(row[valueKey])}</div>
        </div>
      ))}
      {rows.length === 0 && <div className="bar-empty">{label}</div>}
    </div>
  )
}

export default function RoiPage({ user }) {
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
  const chart = [...daily].reverse()

  return (
    <div className="dashboard">
      <div className="page-head">
        <div>
          <h2 style={{ fontSize: 20 }}>ROI &amp; FinOps</h2>
          <p>Coût des appels LLM, retours utilisateurs et valeur estimée.</p>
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
          Array.from({ length: 4 }).map((_, i) => <div key={i} className="kpi skeleton" />)
        ) : (
          <>
            <Kpi icon="＄" tone="emerald" label="Coût LLM cumulé" value={money(totals.total_cost_usd)} hint={`${compact(totals.total_calls)} appels`} />
            <Kpi icon="◔" tone="indigo" label="Taux de succès" value={`${successRate} %`} hint={`${compact(totals.successful_calls)} réussis`} />
            <Kpi icon="⬡" tone="cyan" label="Tokens consommés" value={compact(totalTokens)} hint="prompt + complétion" />
            <Kpi icon="✦" tone="amber" label="Valeur nette estimée" value={money(totals.estimated_net_value)} hint="déflection − coût (ADR 0004)" />
          </>
        )}
      </section>

      <div className="dash-grid">
        <section className="card dash-card">
          <div className="dash-card-head">
            <div>
              <h3>Coût quotidien des appels LLM</h3>
              <p>Estimation FinOps par jour (USD) — vue temps réel.</p>
            </div>
          </div>
          {loading ? <div className="dash-empty skeleton-lines" /> : (
            <BarChart rows={chart} valueKey="total_cost_usd" format={money} label="Aucune donnée" ariaLabel="Coût LLM par jour" />
          )}
        </section>

        <section className="card dash-card">
          <div className="dash-card-head">
            <div>
              <h3>Tokens consommés / jour</h3>
              <p>Prompt + complétion (volume).</p>
            </div>
          </div>
          {loading ? <div className="dash-empty skeleton-lines" /> : (
            <BarChart rows={chart} valueKey="total_output_tokens" format={compact} label="Aucune donnée" ariaLabel="Tokens par jour" />
          )}
        </section>

        <aside className="dash-side">
          <section className="card dash-card">
            <div className="dash-card-head">
              <div>
                <h3>Retours utilisateurs</h3>
                <p>Feedback 👍 / 👎 sur les réponses.</p>
              </div>
            </div>
            <div className="health-row"><span>Positifs</span><strong>{compact(totals.positive_feedback)}</strong></div>
            <div className="health-row"><span>Négatifs</span><strong>{compact(totals.negative_feedback)}</strong></div>
          </section>

          <section className="card dash-card assistant-card">
            <div className="assistant-orb">✦</div>
            <h3>Modèle champion (ML)</h3>
            {model.available ? (
              <p>Catégorisation automatique des tickets, validée par l’humain.</p>
            ) : (
              <p>Modèle non entraîné : la suggestion de catégorie est indisponible.</p>
            )}
            <div className="health-row"><span>F1 (macro)</span><strong>{model.f1 != null ? Number(model.f1).toFixed(3) : '—'}</strong></div>
            <div className="health-row sha-row"><span>SHA dataset</span><code className="sha">{model.dataset_sha || '—'}</code></div>
            <div className="assistant-foot">source : {model.source || 'ml:champion'} · promotion F1 ≥ champion + 0,02</div>
          </section>
        </aside>
      </div>
    </div>
  )
}