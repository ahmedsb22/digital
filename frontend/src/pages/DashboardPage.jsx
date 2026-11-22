import { useEffect, useState } from 'react'
import { api } from '../api.js'
import { PRIORITY_LABELS, ROLE_LABELS, STATUS_LABELS, formatDate, isSupport } from '../utils.js'

function greeting() {
  const hour = new Date().getHours()
  if (hour < 12) return 'Bonjour'
  if (hour < 18) return 'Bon après-midi'
  return 'Bonsoir'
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

export default function DashboardPage({ user, onNavigate }) {
  const [tickets, setTickets] = useState([])
  const [ticketStats, setTicketStats] = useState(null)
  const [kb, setKb] = useState(null)
  const [unread, setUnread] = useState(0)
  const [loading, setLoading] = useState(true)
  const staff = isSupport(user)

  useEffect(() => {
    let cancelled = false
    async function load() {
      const [list, stats, kbStats, unreadCount] = await Promise.allSettled([
        api('/tickets'),
        staff ? api('/tickets/stats') : Promise.resolve(null),
        api('/kb/stats'),
        api('/notifications/unread-count'),
      ])
      if (cancelled) return
      if (list.status === 'fulfilled') setTickets(list.value || [])
      if (stats.status === 'fulfilled') setTicketStats(stats.value)
      if (kbStats.status === 'fulfilled') setKb(kbStats.value)
      if (unreadCount.status === 'fulfilled') {
        setUnread(unreadCount.value?.count ?? unreadCount.value?.unread ?? 0)
      }
      setLoading(false)
    }
    load()
    return () => { cancelled = true }
  }, [staff])

  const open = ticketStats?.byStatus?.OPEN ?? tickets.filter((ticket) => ticket.status === 'OPEN').length
  const inProgress = ticketStats?.byStatus?.IN_PROGRESS ?? tickets.filter((ticket) => ticket.status === 'IN_PROGRESS').length
  const resolved = ticketStats?.byStatus?.RESOLVED ?? tickets.filter((ticket) => ticket.status === 'RESOLVED').length
  const urgent = ticketStats?.byPriority?.URGENT ?? tickets.filter((ticket) => ticket.priority === 'URGENT').length
  const indexedRate = kb && kb.totalDocuments ? Math.round((kb.indexed / kb.totalDocuments) * 100) : 0
  const recent = tickets.slice(0, 6)

  return (
    <div className="dashboard">
      <section className="hero-card">
        <div className="hero-glow" aria-hidden="true" />
        <div className="hero-content">
          <div className="hero-eyebrow">{ROLE_LABELS[user.role] || user.role} · {new Date().toLocaleDateString('fr-FR', { weekday: 'long', day: 'numeric', month: 'long' })}</div>
          <h2>{greeting()}, {user.fullName?.split(' ')[0] || 'à vous'} 👋</h2>
          <p>
            {staff
              ? 'Les demandes en attente, l’état de la base de connaissances et l’assistant sont réunis ici.'
              : 'Posez votre question à l’assistant ou suivez l’avancement de vos demandes en un coup d’œil.'}
          </p>
          <div className="hero-actions">
            <button className="btn btn-light" onClick={() => onNavigate('chat')}>✦ Poser une question</button>
            <button className="btn btn-glass" onClick={() => onNavigate('tickets')}>+ Nouveau ticket</button>
            {staff && (
              <button className="btn btn-glass" onClick={() => onNavigate('kb')}>Importer un document</button>
            )}
          </div>
        </div>
        <div className="hero-stats">
          <div><strong>{unread}</strong><span>notification{unread > 1 ? 's' : ''} non lue{unread > 1 ? 's' : ''}</span></div>
          <div><strong>{kb?.indexed ?? '—'}</strong><span>documents indexés</span></div>
          <div><strong>{kb?.totalChunks ?? '—'}</strong><span>fragments vectorisés</span></div>
        </div>
      </section>

      <section className="kpi-grid">
        {loading ? (
          Array.from({ length: 4 }).map((_, index) => <div key={index} className="kpi skeleton" />)
        ) : (
          <>
            <Kpi icon="▤" tone="indigo" label={staff ? 'Tickets suivis' : 'Mes demandes'} value={tickets.length} hint="sur la période courante" />
            <Kpi icon="◔" tone="amber" label="En cours" value={inProgress} hint={`${open} ouvert${open > 1 ? 's' : ''} à prendre en charge`} />
            <Kpi icon="✧" tone="cyan" label={staff ? 'Urgents' : 'Résolues'} value={staff ? urgent : resolved} hint={staff ? 'priorité maximale' : 'demandes abouties'} />
            <Kpi icon="◈" tone="emerald" label="Base de connaissances" value={kb?.totalDocuments ?? '—'} hint={`${indexedRate}% indexée`} />
          </>
        )}
      </section>

      <div className="dash-grid">
        <section className="card dash-card">
          <div className="dash-card-head">
            <div>
              <h3>Activité récente</h3>
              <p>Vos derniers tickets et leur statut.</p>
            </div>
            <button className="btn btn-ghost btn-sm" onClick={() => onNavigate('tickets')}>Tout voir</button>
          </div>
          {loading && <div className="dash-empty skeleton-lines" />}
          {!loading && recent.length === 0 && (
            <div className="dash-empty">
              <div className="dash-empty-icon">◌</div>
              <strong>Aucun ticket pour le moment</strong>
              <span>Ouvrez une demande, l’assistant peut vous aider à la rédiger.</span>
            </div>
          )}
          <div className="recent-list">
            {recent.map((ticket) => (
              <button key={ticket.id} className="recent-item"
                      onClick={() => onNavigate('tickets', { ticketId: ticket.id })}>
                <span className={`priority-dot priority-${ticket.priority}`} />
                <span className="recent-main">
                  <span className="recent-title">{ticket.title}</span>
                  <span className="recent-sub">{ticket.reference} · {formatDate(ticket.updatedAt || ticket.createdAt)}</span>
                </span>
                <span className={`badge badge-${ticket.priority}`}>{PRIORITY_LABELS[ticket.priority] || ticket.priority}</span>
                <span className={`badge badge-${ticket.status}`}>{STATUS_LABELS[ticket.status] || ticket.status}</span>
              </button>
            ))}
          </div>
        </section>

        <aside className="dash-side">
          <section className="card dash-card assistant-card">
            <div className="assistant-orb">✦</div>
            <h3>Assistant SmartDesk</h3>
            <p>Réponses instantanées à partir des procédures internes, avec les sources citées.</p>
            <button className="btn btn-primary btn-block" onClick={() => onNavigate('chat')}>
              Démarrer une conversation
            </button>
            <div className="assistant-foot">pgvector · Ollama · {kb?.totalChunks ?? 0} fragments</div>
          </section>

          <section className="card dash-card">
            <div className="dash-card-head">
              <div>
                <h3>Santé de la base</h3>
                <p>Documents exploitables par l’IA.</p>
              </div>
            </div>
            <div className="health-row">
              <span>Indexation</span><strong>{indexedRate}%</strong>
            </div>
            <div className="progress"><span style={{ width: `${indexedRate}%` }} /></div>
            <div className="health-legend">
              <span><i className="dot-indexed" /> {kb?.indexed ?? 0} indexés</span>
              <span><i className="dot-pending" /> {kb?.pending ?? 0} en attente</span>
              <span><i className="dot-failed" /> {kb?.failed ?? 0} en échec</span>
            </div>
          </section>
        </aside>
      </div>
    </div>
  )
}
