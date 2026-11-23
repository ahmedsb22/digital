import { useCallback, useEffect, useState } from 'react'
import { api } from '../api.js'
import { ROLE_LABELS, formatDate, initials } from '../utils.js'

const ROLES = ['COLLABORATOR', 'AGENT', 'ADMIN']

export default function UsersPage({ currentUser }) {
  const [users, setUsers] = useState([])
  const [stats, setStats] = useState(null)
  const [loading, setLoading] = useState(true)
  const [error, setError] = useState('')
  const [search, setSearch] = useState('')

  const load = useCallback(async () => {
    setLoading(true)
    try {
      const [list, summary] = await Promise.all([api('/auth/users'), api('/auth/stats')])
      setUsers(list)
      setStats(summary)
      setError('')
    } catch (err) {
      setError(err.message)
    } finally {
      setLoading(false)
    }
  }, [])

  useEffect(() => { load() }, [load])

  async function changeRole(user, role) {
    try {
      await api(`/auth/users/${user.id}/role`, { method: 'PATCH', body: JSON.stringify({ role }) })
      load()
    } catch (err) {
      setError(err.message)
    }
  }

  async function toggleActive(user) {
    try {
      await api(`/auth/users/${user.id}/active`, {
        method: 'PATCH', body: JSON.stringify({ active: !user.active }),
      })
      load()
    } catch (err) {
      setError(err.message)
    }
  }

  async function removeUser(user) {
    if (!window.confirm(`Supprimer définitivement le compte de ${user.fullName} ?`)) return
    try {
      await api(`/auth/users/${user.id}`, { method: 'DELETE' })
      load()
    } catch (err) {
      setError(err.message)
    }
  }

  const visible = users.filter((user) =>
    !search.trim() || `${user.fullName} ${user.email} ${user.department || ''}`
      .toLowerCase().includes(search.trim().toLowerCase()))

  return (
    <div>
      <div className="page-head">
        <div>
          <h2 style={{ fontSize: 20 }}>Comptes de la plateforme</h2>
          <p>Attribuez les rôles et gérez l’activation des accès.</p>
        </div>
        <button className="btn btn-ghost btn-sm" onClick={load}>Rafraîchir</button>
      </div>

      {stats && (
        <div className="stats-grid">
          <div className="stat"><div className="label">Utilisateurs</div><div className="value">{stats.totalUsers}</div></div>
          <div className="stat"><div className="label">Collaborateurs</div><div className="value">{stats.collaborators}</div></div>
          <div className="stat"><div className="label">Agents</div><div className="value">{stats.agents}</div></div>
          <div className="stat"><div className="label">Administrateurs</div><div className="value">{stats.admins}</div></div>
        </div>
      )}

      {error && <div className="alert">{error}</div>}

      <div className="toolbar">
        <input className="input" placeholder="Rechercher un utilisateur…" value={search}
               onChange={(event) => setSearch(event.target.value)} />
        <div className="spacer" />
        <span style={{ color: '#64748b', fontSize: 12 }}>{visible.length} utilisateur(s)</span>
      </div>

      <div className="card">
        {loading ? <div className="empty">Chargement…</div> : (
          <div className="table-wrap">
            <table>
              <thead>
                <tr>
                  <th>Utilisateur</th>
                  <th>Département</th>
                  <th>Rôle</th>
                  <th>Statut</th>
                  <th>Inscrit le</th>
                  <th />
                </tr>
              </thead>
              <tbody>
                {visible.map((user) => (
                  <tr key={user.id}>
                    <td>
                      <div style={{ display: 'flex', alignItems: 'center', gap: 10 }}>
                        <div className="avatar" style={{ width: 32, height: 32, fontSize: 12 }}>{initials(user.fullName)}</div>
                        <div>
                          <div className="row-title">{user.fullName}{user.id === currentUser.id && ' (vous)'}</div>
                          <div className="row-sub">{user.email}</div>
                        </div>
                      </div>
                    </td>
                    <td>{user.department || '—'}</td>
                    <td>
                      <select className="select" style={{ minWidth: 140, padding: '6px 9px', fontSize: 12.5 }}
                              value={user.role} onChange={(event) => changeRole(user, event.target.value)}>
                        {ROLES.map((role) => <option key={role} value={role}>{ROLE_LABELS[role]}</option>)}
                      </select>
                    </td>
                    <td><span className={`badge badge-${user.active ? 'ACTIVE' : 'INACTIVE'}`}>{user.active ? 'Actif' : 'Désactivé'}</span></td>
                    <td style={{ color: '#64748b', fontSize: 12 }}>{formatDate(user.createdAt)}</td>
                    <td>
                      <div style={{ display: 'flex', gap: 4, justifyContent: 'flex-end' }}>
                        <button className={`btn btn-sm ${user.active ? 'btn-danger' : 'btn-ghost'}`}
                                disabled={user.id === currentUser.id}
                                onClick={() => toggleActive(user)}>
                          {user.active ? 'Désactiver' : 'Réactiver'}
                        </button>
                        <button className="btn btn-sm btn-danger"
                                disabled={user.id === currentUser.id}
                                onClick={() => removeUser(user)}>
                          Supprimer
                        </button>
                      </div>
                    </td>
                  </tr>
                ))}
              </tbody>
            </table>
          </div>
        )}
      </div>
    </div>
  )
}
