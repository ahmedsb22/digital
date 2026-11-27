import { useEffect, useState } from 'react'
import { api, clearSession, getStoredUser, getToken, storeUser } from './api.js'
import LoginPage from './LoginPage.jsx'
import ResetPasswordPage from './ResetPasswordPage.jsx'
import NotificationsBell from './NotificationsBell.jsx'
import Toaster from './Toaster.jsx'
import DashboardPage from './pages/DashboardPage.jsx'
import ChatPage from './pages/ChatPage.jsx'
import TicketsPage from './pages/TicketsPage.jsx'
import KnowledgePage from './pages/KnowledgePage.jsx'
import UsersPage from './pages/UsersPage.jsx'
import RoiPage from './pages/RoiPage.jsx'
import NotificationsPage from './pages/NotificationsPage.jsx'
import { ROLE_LABELS, initials, isSupport } from './utils.js'

const ROUTES = {
  dashboard: {
    label: 'Vue d’ensemble',
    icon: '◫',
    title: 'Vue d’ensemble',
    subtitle: 'Votre support informatique en un coup d’œil',
  },
  chat: {
    label: 'Assistant IA',
    icon: '✦',
    title: 'Assistant virtuel',
    subtitle: 'Réponses sourcées depuis la base de connaissances',
  },
  tickets: {
    label: 'Tickets',
    icon: '▤',
    title: 'Demandes de support',
    subtitle: 'Suivez et traitez les incidents informatiques',
  },
  kb: {
    label: 'Base de connaissances',
    icon: '◈',
    title: 'Base de connaissances',
    subtitle: 'Documents et procédures utilisés par l’assistant',
  },
  users: {
    label: 'Utilisateurs',
    icon: '◉',
    title: 'Utilisateurs & rôles',
    subtitle: 'Gestion des accès à la plateforme',
    adminOnly: true,
  },
  roi: {
    label: 'ROI & FinOps',
    icon: '＄',
    title: 'ROI & FinOps',
    subtitle: 'Coût LLM, valeur estimée et modèle champion',
    staffOnly: true,
  },
  notifications: {
    label: 'Notifications',
    icon: '❖',
    title: 'Notifications',
    subtitle: 'Suivez l’activité de vos tickets',
  },
}

function currentRoute() {
  const hash = window.location.hash.replace(/^#\/?/, '').split('?')[0]
  return ROUTES[hash] ? hash : 'dashboard'
}

export default function App() {
  const [user, setUser] = useState(getStoredUser())
  const [route, setRoute] = useState(currentRoute())
  const [resetMode, setResetMode] = useState(window.location.hash.startsWith('#/reset'))
  const [ticketFocus, setTicketFocus] = useState(null)
  const [ticketPrefill, setTicketPrefill] = useState(null)
  const [checking, setChecking] = useState(Boolean(getToken()))
  const [profileOpen, setProfileOpen] = useState(false)

  useEffect(() => {
    function onHashChange() {
      setRoute(currentRoute())
      setResetMode(window.location.hash.startsWith('#/reset'))
    }
    window.addEventListener('hashchange', onHashChange)
    return () => window.removeEventListener('hashchange', onHashChange)
  }, [])

  useEffect(() => {
    function onUnauthorized() { setUser(null) }
    window.addEventListener('smartdesk:unauthorized', onUnauthorized)
    return () => window.removeEventListener('smartdesk:unauthorized', onUnauthorized)
  }, [])

  useEffect(() => {
    if (!getToken()) { setChecking(false); return }
    api('/auth/me')
      .then((me) => setUser(me))
      .catch(() => { clearSession(); setUser(null) })
      .finally(() => setChecking(false))
  }, [])

  function navigate(next, payload) {
    if (next === 'tickets' && payload) {
      setTicketPrefill(payload)
      if (payload.ticketId) setTicketFocus(payload.ticketId)
    }
    window.location.hash = `#${next}`
    setRoute(next)
  }

  function openTicketFromNotification(ticketId) {
    setTicketFocus(ticketId)
    window.location.hash = '#tickets'
    setRoute('tickets')
  }

  function logout() {
    clearSession()
    setUser(null)
    setRoute('dashboard')
    window.location.hash = ''
  }

  if (resetMode) {
    return <ResetPasswordPage onDone={() => { window.location.hash = ''; setResetMode(false) }} />
  }

  if (checking) return <div className="loading-screen">Chargement de votre espace…</div>
  if (!user) {
    return (
      <>
        <LoginPage onAuthenticated={(nextUser) => { setUser(nextUser); setRoute('dashboard') }} />
        <Toaster />
      </>
    )
  }

  const availableRoutes = Object.entries(ROUTES).filter(([, meta]) =>
    (!meta.adminOnly || user.role === 'ADMIN') && (!meta.staffOnly || isSupport(user)))
  const meta = ROUTES[route] || ROUTES.chat

  return (
    <div className="shell">
      <a href="#main-content" className="skip-link">Aller au contenu principal</a>
      <Toaster />
      <aside className="sidebar">
        <div className="brand-mark">
          <div className="brand-logo">S</div>
          <span>SmartDesk<span className="brand-tag">PFE</span></span>
        </div>
        <div className="nav-label">Espace de travail</div>
        <nav className="nav">
          {availableRoutes.map(([key, item]) => (
            <button key={key}
                    className={`nav-item ${route === key ? 'active' : ''}`}
                    onClick={() => navigate(key)}
                    title={item.label}>
              <span className="icon">{item.icon}</span>
              <span>{item.label}</span>
            </button>
          ))}
        </nav>
        <div className="sidebar-foot">
          <div className="nav-label">Compte</div>
          <div className="sidebar-user">
            <div className="avatar">{initials(user.fullName)}</div>
            <div>
              <div className="name">{user.fullName}</div>
              <div className="role">{ROLE_LABELS[user.role] || user.role}</div>
            </div>
          </div>
          <div className="sidebar-user" style={{ paddingBottom: 0 }}>
            <div className="avatar" style={{ background: '#1e293b', fontSize: 12 }}>{initials(user.department || 'SD')}</div>
            <div>
              <div className="role">{user.department || 'SmartDesk'}</div>
            </div>
          </div>
          <button className="logout" onClick={() => setProfileOpen(true)} style={{ width: '100%' }}>✎ <span>Mon profil</span></button>
          <button className="logout" onClick={logout} style={{ width: '100%' }}>⎋ <span>Se déconnecter</span></button>
        </div>
      </aside>

      <main className="main" id="main-content">
        <header className="topbar">
          <div>
            <h1>{meta.title}</h1>
            <div className="sub">{meta.subtitle}</div>
          </div>
          <div className="topbar-actions">
            <NotificationsBell onOpenTicket={openTicketFromNotification} />
            <div className="avatar" style={{ width: 36, height: 36 }}>{initials(user.fullName)}</div>
          </div>
        </header>

        <div className="content">
          {route === 'dashboard' && <DashboardPage user={user} onNavigate={navigate} />}
          {route === 'chat' && <ChatPage user={user} onNavigate={navigate} />}
          {route === 'tickets' && (
            <TicketsPage user={user} focusTicketId={ticketFocus}
                         prefill={ticketPrefill}
                         onPrefillConsumed={() => setTicketPrefill(null)}
                         onFocusConsumed={() => setTicketFocus(null)} />
          )}
          {route === 'kb' && <KnowledgePage user={user} />}
          {route === 'users' && user.role === 'ADMIN' && <UsersPage currentUser={user} />}
          {route === 'roi' && isSupport(user) && <RoiPage user={user} />}
          {route === 'notifications' && <NotificationsPage onOpenTicket={openTicketFromNotification} />}
        </div>
      </main>
      {profileOpen && (
        <ProfileModal user={user}
                      onClose={() => setProfileOpen(false)}
                      onUpdated={(updated) => setUser(updated)} />
      )}
    </div>
  )
}

function ProfileModal({ user, onClose, onUpdated }) {
  const [form, setForm] = useState({
    fullName: user.fullName || '',
    department: user.department || '',
  })
  const [busy, setBusy] = useState(false)
  const [error, setError] = useState('')

  async function submit(event) {
    event.preventDefault()
    setBusy(true)
    setError('')
    try {
      const updated = await api('/auth/me', {
        method: 'PATCH',
        body: JSON.stringify(form),
      })
      storeUser(updated)
      onUpdated(updated)
      onClose()
    } catch (err) {
      setError(err.message)
    } finally {
      setBusy(false)
    }
  }

  return (
    <div className="modal-backdrop" onClick={onClose}>
      <form className="modal" onClick={(event) => event.stopPropagation()} onSubmit={submit}>
        <div className="modal-head">
          <div>
            <h3>Mon profil</h3>
            <div style={{ color: '#64748b', fontSize: 12, marginTop: 4 }}>{user.email}</div>
          </div>
          <button type="button" className="icon-btn" onClick={onClose}>✕</button>
        </div>
        <div className="modal-body">
          {error && <div className="alert">{error}</div>}
          <div className="field">
            <label>Nom complet</label>
            <input className="input" required maxLength={150} value={form.fullName}
                   onChange={(event) => setForm({ ...form, fullName: event.target.value })} />
          </div>
          <div className="field">
            <label>Département</label>
            <input className="input" maxLength={120} value={form.department}
                   onChange={(event) => setForm({ ...form, department: event.target.value })} />
          </div>
        </div>
        <div className="modal-foot">
          <button type="button" className="btn btn-ghost" onClick={onClose}>Annuler</button>
          <button className="btn btn-primary" disabled={busy}>{busy ? 'Enregistrement…' : 'Enregistrer'}</button>
        </div>
      </form>
    </div>
  )
}
