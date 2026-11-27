import { useCallback, useEffect, useRef, useState } from 'react'
import { api } from './api.js'
import { notifMeta, timeAgo } from './utils.js'

export default function NotificationsBell({ onOpenTicket }) {
  const [open, setOpen] = useState(false)
  const [items, setItems] = useState([])
  const [unread, setUnread] = useState(0)
  const [loading, setLoading] = useState(true)
  const [error, setError] = useState('')
  const wrapRef = useRef(null)

  const refresh = useCallback(async () => {
    try {
      const [list, count] = await Promise.all([
        api('/notifications?limit=20'),
        api('/notifications/unread-count'),
      ])
      setItems(list)
      setUnread(count.count)
      setError('')
    } catch (err) {
      setError(err.message || 'Notifications indisponibles')
    } finally {
      setLoading(false)
    }
  }, [])

  useEffect(() => {
    refresh()
    const timer = setInterval(refresh, 30000)
    return () => clearInterval(timer)
  }, [refresh])

  useEffect(() => {
    function onClick(event) {
      if (wrapRef.current && !wrapRef.current.contains(event.target)) setOpen(false)
    }
    document.addEventListener('mousedown', onClick)
    return () => document.removeEventListener('mousedown', onClick)
  }, [])

  async function markRead(notification) {
    if (notification.read) return
    try {
      await api(`/notifications/${notification.id}/read`, { method: 'PATCH' })
      setItems((current) => current.map((item) => item.id === notification.id ? { ...item, read: true } : item))
      setUnread((count) => Math.max(0, count - 1))
    } catch { /* ignore */ }
  }

  async function markAll() {
    try {
      await api('/notifications/read-all', { method: 'PATCH' })
      setItems((current) => current.map((item) => ({ ...item, read: true })))
      setUnread(0)
    } catch { /* ignore */ }
  }

  async function remove(notification, event) {
    event.stopPropagation()
    try {
      await api(`/notifications/${notification.id}`, { method: 'DELETE' })
      setItems((current) => current.filter((item) => item.id !== notification.id))
      if (!notification.read) setUnread((count) => Math.max(0, count - 1))
    } catch { /* ignore */ }
  }

  async function clearAll() {
    if (!window.confirm('Supprimer toutes vos notifications ?')) return
    try {
      await api('/notifications', { method: 'DELETE' })
      setItems([])
      setUnread(0)
    } catch { /* ignore */ }
  }

  function openNotification(notification) {
    markRead(notification)
    if (notification.ticketId && onOpenTicket) {
      setOpen(false)
      onOpenTicket(notification.ticketId)
    }
  }

  return (
    <div className="bell-wrap" ref={wrapRef}>
      <button className="bell" onClick={() => setOpen((value) => !value)}
              aria-label={`Notifications${unread > 0 ? ` (${unread} non lues)` : ''}`}>
        🔔
        {unread > 0 && <span className="count">{unread > 99 ? '99+' : unread}</span>}
      </button>
      {open && (
        <div className="dropdown" role="menu">
          <div className="dropdown-head">
            <h4>Notifications{unread > 0 ? ` · ${unread}` : ''}</h4>
            <div style={{ display: 'flex', gap: 8 }}>
              {unread > 0 && <button onClick={markAll}>Tout lire</button>}
              {items.length > 0 && <button onClick={clearAll}>Tout supprimer</button>}
            </div>
          </div>

          {loading && <div className="empty">Chargement…</div>}
          {!loading && error && (
            <div className="empty">
              <div>{error}</div>
              <button className="btn btn-ghost btn-sm" style={{ marginTop: 8 }} onClick={refresh}>Réessayer</button>
            </div>
          )}
          {!loading && !error && items.length === 0 && (
            <div className="empty">Aucune notification pour le moment.</div>
          )}

          {items.map((notification) => {
            const meta = notifMeta(notification.type)
            return (
              <div key={notification.id}
                   className={`notif ${notification.read ? '' : 'unread'}`}
                   role="menuitem"
                   onClick={() => openNotification(notification)}>
                <span className={`notif-icon tone-${meta.tone}`}>{meta.icon}</span>
                <div className="notif-body">
                  <div className="n-title">{notification.title}{!notification.read && <span className="n-dot" />}</div>
                  <div className="n-msg">{notification.message}</div>
                  <div className="n-time">{meta.label} · {timeAgo(notification.createdAt)}</div>
                </div>
                <button className="icon-btn notif-del" title="Supprimer" aria-label="Supprimer la notification"
                        onClick={(event) => remove(notification, event)}>✕</button>
              </div>
            )
          })}

          <a className="dropdown-foot" href="#/notifications" onClick={() => setOpen(false)}>
            Voir toutes les notifications →
          </a>
        </div>
      )}
    </div>
  )
}