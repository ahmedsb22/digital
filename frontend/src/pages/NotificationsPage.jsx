import { useCallback, useEffect, useMemo, useState } from 'react'
import { api } from '../api.js'
import { notifMeta, timeAgo } from '../utils.js'

export default function NotificationsPage({ onOpenTicket }) {
  const [items, setItems] = useState([])
  const [loading, setLoading] = useState(true)
  const [error, setError] = useState('')
  const [filter, setFilter] = useState('all') // all | unread

  const load = useCallback(async () => {
    setLoading(true)
    try {
      const list = await api('/notifications?limit=50')
      setItems(list)
      setError('')
    } catch (err) {
      setError(err.message || 'Notifications indisponibles')
    } finally {
      setLoading(false)
    }
  }, [])

  useEffect(() => { load() }, [load])

  const unread = useMemo(() => items.filter((n) => !n.read).length, [items])
  const visible = useMemo(
    () => (filter === 'unread' ? items.filter((n) => !n.read) : items),
    [items, filter],
  )

  async function markRead(n) {
    if (n.read) return
    try {
      await api(`/notifications/${n.id}/read`, { method: 'PATCH' })
      setItems((cur) => cur.map((it) => it.id === n.id ? { ...it, read: true } : it))
    } catch { /* ignore */ }
  }
  async function markAll() {
    try {
      await api('/notifications/read-all', { method: 'PATCH' })
      setItems((cur) => cur.map((it) => ({ ...it, read: true })))
    } catch { /* ignore */ }
  }
  async function remove(n) {
    try {
      await api(`/notifications/${n.id}`, { method: 'DELETE' })
      setItems((cur) => cur.filter((it) => it.id !== n.id))
    } catch { /* ignore */ }
  }
  async function clearAll() {
    if (!window.confirm('Supprimer toutes vos notifications ?')) return
    try {
      await api('/notifications', { method: 'DELETE' })
      setItems([])
    } catch { /* ignore */ }
  }

  function open(n) {
    markRead(n)
    if (n.ticketId && onOpenTicket) onOpenTicket(n.ticketId)
  }

  return (
    <div>
      <div className="page-head">
        <div>
          <h2 style={{ fontSize: 20 }}>Notifications</h2>
          <p>{unread > 0 ? `${unread} non lue(s)` : 'Tout est à jour'}</p>
        </div>
        <div className="toolbar" style={{ margin: 0 }}>
          <select className="select" value={filter} onChange={(e) => setFilter(e.target.value)}>
            <option value="all">Toutes</option>
            <option value="unread">Non lues</option>
          </select>
          {unread > 0 && <button className="btn btn-ghost btn-sm" onClick={markAll}>Tout lire</button>}
          {items.length > 0 && <button className="btn btn-ghost btn-sm" onClick={clearAll}>Tout supprimer</button>}
          <button className="btn btn-ghost btn-sm" onClick={load}>Rafraîchir</button>
        </div>
      </div>

      {error && <div className="alert">{error}</div>}

      <div className="card">
        {loading ? (
          <div className="empty">Chargement…</div>
        ) : visible.length === 0 ? (
          <div className="empty">
            <strong>Aucune notification</strong>
            {filter === 'unread' ? 'Vous n’avez plus de notification non lue.' : 'Les notifications liées à vos tickets apparaîtront ici.'}
          </div>
        ) : (
          <div className="notif-list">
            {visible.map((n) => {
              const meta = notifMeta(n.type)
              return (
                <div key={n.id} className={`notif-row ${n.read ? '' : 'unread'}`} onClick={() => open(n)}>
                  <span className={`notif-icon tone-${meta.tone}`}>{meta.icon}</span>
                  <div className="notif-body">
                    <div className="n-title">{n.title}{!n.read && <span className="n-dot" />}</div>
                    <div className="n-msg">{n.message}</div>
                    <div className="n-time">{meta.label} · {timeAgo(n.createdAt)}</div>
                  </div>
                  <button className="icon-btn notif-del" title="Supprimer" aria-label="Supprimer"
                          onClick={(e) => { e.stopPropagation(); remove(n) }}>✕</button>
                </div>
              )
            })}
          </div>
        )}
      </div>
    </div>
  )
}