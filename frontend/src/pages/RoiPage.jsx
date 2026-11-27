import { useEffect, useState } from 'react'
import { api } from '../api.js'
import { formatDate } from '../utils.js'

function money(value) {
  const number = Number(value || 0)
  return number.toLocaleString('fr-FR', { style: 'currency', currency: 'USD', maximumFractionDigits: 4 })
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
        if (sum.status === 'rejected' && rows.status === 'rejected') {
          setError(sum.reason?.message || 'ROI indisponible')
        }
        setLoading(false)
      })
    return () => { cancelled = true }
  }, [days])

  const totals = summary?.totals || {}
  const model = summary?.model || {}
  const totalTokens = (totals.total_prompt_tokens || 0) + (totals.total_output_tokens || 0)
  const successRate = totals.total_calls
    ? Math.round((totals.successful_calls / totals.total_calls) * 100)
    : 0
  const maxCost = Math.max(0.0001, ...daily.map((row) => row.total_cost_usd || 0))
  const chart = [...daily].reverse()

  return (
    <div className="dashboard">
      <div className="page-head">
        <div>
          <h2 style={{ fontSize: 20 }}>ROI &amp; FinOps</h2>
          <p>Coût des appels LLM, retours utilisateurs et valeur estimée — temps réel (vue <code>v_roi_daily</code>).</p>
        </div>
        <div className="toolbar" style={{ margin: 0 }}>
          <select className="select" value={days} onChange={(event) => setDays(Number(event.target.value))}>
            <option value={7}>7 derniers jours</option>
            <option value={30}>30 derniers jours</option>
            <option value={90}>90 derniers jours</option>
          </select>
        </div>
      </div>

      {error && <div className="alert">{error}</div>}

      <section className="kpi-grid">
        {loading ? (
          Array.from({ length: 4 }).map((_, index) => <div key={index} className="kpi skeleton" />)
        ) : (
          <>
            <Kpi icon="＄" tone="emerald" label="Coût LLM cumulé" value={money(totals.total_cost_usd)} hint={`${totals.total_calls || 0} appels`} />
            <Kpi icon="◔" tone="indigo" label="Taux de succès" value={`${successRate} %`} hint={`${totals.successful_calls || 0} réussis`} />
            <Kpi icon="⬡" tone="cyan" label="Tokens consommés" value={totalTokens.toLocaleString('fr-FR')} hint="prompt + complétion" />
            <Kpi icon="✦" tone="amber" label="Valeur nette estimée" value={money(totals.estimated_net_value)} hint="déflection − coût (ADR 0004)" />
          </>
        )}
      </section>

      <div className="dash-grid">
        <section className="card dash-card">
          <div className="dash-card-head">
            <div>
              <h3>Coût quotidien des appels LLM</h3>
              <p>Estimation FinOps par jour (USD).</p>
            </div>
          </div>
          {loading && <div className="dash-empty skeleton-lines" />}
          {!loading && chart.length === 0 && (
            <div className="dash-empty">
              <div className="dash-empty-icon">◌</div>
              <strong>Aucune donnée pour le moment</strong>
              <span>Les appels LLM apparaîtront ici après vos premières requêtes à l’assistant.</span>
            </div>
          )}
          {chart.length > 0 && (
            <div className="bar-chart" role="img" aria-label="Coût LLM par jour">
              {chart.map((row) => (
                <div key={row.report_date} className="bar-row">
                  <div className="bar-label">{formatDate(row.report_date).slice(0, 10)}</div>
                  <div className="bar-track">
                    <div className="bar-fill" style={{ width: `${Math.max(2, (row.total_cost_usd / maxCost) * 100)}%` }} />
                  </div>
                  <div className="bar-value">{money(row.total_cost_usd)}</div>
                </div>
              ))}
            </div>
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
            <div className="health-row"><span>Positifs</span><strong>{totals.positive_feedback || 0}</strong></div>
            <div className="health-row"><span>Négatifs</span><strong>{totals.negative_feedback || 0}</strong></div>
          </section>

          <section className="card dash-card assistant-card">
            <div className="assistant-orb">✦</div>
            <h3>Modèle champion (ML)</h3>
            {model.available ? (
              <p>Catégorisation automatique des tickets, validée par l’humain.</p>
            ) : (
              <p>Modèle non entraîné : la suggestion de catégorie est indisponible.</p>
            )}
            <div className="health-row"><span>F1 (macro)</span><strong>{model.f1 != null ? model.f1.toFixed(3) : '—'}</strong></div>
            <div className="health-row"><span>SHA dataset</span><strong style={{ fontFamily: 'ui-monospace, monospace', fontSize: 11 }}>{model.dataset_sha || '—'}</strong></div>
            <div className="assistant-foot">source : {model.source || 'ml:champion'} · promotion F1 ≥ champion + 0,02</div>
          </section>
        </aside>
      </div>
    </div>
  )
}