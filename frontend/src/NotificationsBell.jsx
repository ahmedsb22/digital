import { useCallback, useEffect, useRef, useState } from 'react'
import { api } from './api.js'
import { timeAgo } from './utils.js'

export default function NotificationsBell({ onOpenTicket }) {
  const [open, setOpen] = useState(false)
  const [items, setItems] = useState([])
  const [unread, setUnread] = useState(0)
  const wrapRef = useRef(null)

  const refresh = useCallback(async () => {
    try {
      const [list, count] = await Promise.all([
        api('/notifications?limit=20'),
        api('/notifications/unread-count'),
      ])
      setItems(list)
      setUnread(count.count)
    } catch {
      /* le service de notifications est optionnel */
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
    } catch {
      /* ignore */
    }
  }

  async function markAll() {
    try {
      await api('/notifications/read-all', { method: 'PATCH' })
      setItems((current) => current.map((item) => ({ ...item, read: true })))
      setUnread(0)
    } catch {
      /* ignore */
    }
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
      <button className="bell" onClick={() => setOpen((value) => !value)} aria-label="Notifications">
        🔔
        {unread > 0 && <span className="count">{unread > 99 ? '99+' : unread}</span>}
      </button>
      {open && (
        <div className="dropdown">
          <div className="dropdown-head">
            <h4>Notifications</h4>
            {unread > 0 && <button onClick={markAll}>Tout marquer comme lu</button>}
          </div>
          {items.length === 0 && <div className="empty">Aucune notification pour le moment.</div>}
          {items.map((notification) => (
            <div key={notification.id}
                 className={`notif ${notification.read ? '' : 'unread'}`}
                 onClick={() => openNotification(notification)}>
              <div className="n-title">{notification.title}</div>
              <div className="n-msg">{notification.message}</div>
              <div className="n-time">{timeAgo(notification.createdAt)}</div>
            </div>
          ))}
        </div>
      )}
    </div>
  )
}
