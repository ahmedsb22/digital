import { useCallback, useEffect, useMemo, useState } from 'react'
import { api } from '../api.js'
import { notify } from '../toast.js'
import {
  CATEGORY_LABELS, PRIORITY_LABELS, STATUS_LABELS, formatDate, isSupport,
} from '../utils.js'

const STATUSES = ['OPEN', 'IN_PROGRESS', 'RESOLVED', 'CLOSED']
const PRIORITIES = ['LOW', 'MEDIUM', 'HIGH', 'URGENT']
const CATEGORIES = ['HARDWARE', 'SOFTWARE', 'NETWORK', 'ACCESS', 'EMAIL', 'OTHER']

// Le classifieur ML renvoie des catégories FR ; on les mappe vers le modèle métier.
const ML_CATEGORY_MAP = {
  RESEAU: 'NETWORK', ACCES: 'ACCESS', MATERIEL: 'HARDWARE',
  LOGICIEL: 'SOFTWARE', EMAIL: 'EMAIL',
}

export default function TicketsPage({ user, focusTicketId, prefill, onPrefillConsumed, onFocusConsumed }) {
  const [tickets, setTickets] = useState([])
  const [stats, setStats] = useState(null)
  const [filters, setFilters] = useState({ status: '', priority: '', q: '' })
  const [assignedToMe, setAssignedToMe] = useState(false)
  const [loading, setLoading] = useState(true)
  const [error, setError] = useState('')
  const [creating, setCreating] = useState(Boolean(prefill))
  const [selectedId, setSelectedId] = useState(focusTicketId || null)

  const staff = isSupport(user)

  const queryString = useMemo(() => {
    const params = new URLSearchParams()
    if (filters.status) params.set('status', filters.status)
    if (filters.priority) params.set('priority', filters.priority)
    if (filters.q.trim()) params.set('q', filters.q.trim())
    if (assignedToMe) params.set('assignedToMe', 'true')
    return params.toString()
  }, [filters, assignedToMe])

  const load = useCallback(async () => {
    setLoading(true)
    try {
      const list = await api(`/tickets${queryString ? `?${queryString}` : ''}`)
      setTickets(list)
      setError('')
    } catch (err) {
      setError(err.message)
    } finally {
      setLoading(false)
    }
  }, [queryString])

  useEffect(() => { load() }, [load])

  useEffect(() => {
    if (!staff) return
    api('/tickets/stats').then(setStats).catch(() => setStats(null))
  }, [staff, tickets.length])

  useEffect(() => {
    if (focusTicketId) {
      setSelectedId(focusTicketId)
      onFocusConsumed?.()
    }
  }, [focusTicketId, onFocusConsumed])

  function handleCreated(ticket) {
    notify(`Ticket ${ticket.reference || ''} créé. Un agent va le prendre en charge.`)
    setCreating(false)
    onPrefillConsumed?.()
    setSelectedId(ticket.id)
    load()
  }

  return (
    <div>
      <div className="page-head">
        <div>
          <h2 style={{ fontSize: 20 }}>File de support</h2>
          <p>{staff ? 'Tous les tickets de l’organisation.' : 'Vos demandes et leur avancement.'}</p>
        </div>
        <button className="btn btn-primary" onClick={() => setCreating(true)}>+ Nouveau ticket</button>
      </div>

      {staff && stats && (
        <div className="stats-grid">
          <div className="stat"><div className="label">Total</div><div className="value">{stats.totalTickets}</div><div className="hint">tickets enregistrés</div></div>
          <div className="stat"><div className="label">Ouverts</div><div className="value">{stats.byStatus?.OPEN ?? 0}</div><div className="hint">à prendre en charge</div></div>
          <div className="stat"><div className="label">En cours</div><div className="value">{stats.byStatus?.IN_PROGRESS ?? 0}</div><div className="hint">traitement actif</div></div>
          <div className="stat"><div className="label">Urgents</div><div className="value" style={{ color: '#b91c1c' }}>{stats.byPriority?.URGENT ?? 0}</div><div className="hint">priorité maximale</div></div>
        </div>
      )}

      <div className="toolbar">
        <input className="input" placeholder="Rechercher (titre, référence…)" value={filters.q}
               onChange={(event) => setFilters({ ...filters, q: event.target.value })} />
        <select className="select" value={filters.status}
                onChange={(event) => setFilters({ ...filters, status: event.target.value })}>
          <option value="">Tous les statuts</option>
          {STATUSES.map((status) => <option key={status} value={status}>{STATUS_LABELS[status]}</option>)}
        </select>
        <select className="select" value={filters.priority}
                onChange={(event) => setFilters({ ...filters, priority: event.target.value })}>
          <option value="">Toutes priorités</option>
          {PRIORITIES.map((priority) => <option key={priority} value={priority}>{PRIORITY_LABELS[priority]}</option>)}
        </select>
        {staff && (
          <button className={`chip-toggle ${assignedToMe ? 'on' : ''}`} onClick={() => setAssignedToMe((value) => !value)}>
            Assignés à moi
          </button>
        )}
        <div className="spacer" />
        <button className="btn btn-ghost btn-sm" onClick={load}>Rafraîchir</button>
      </div>

      {error && <div className="alert">{error}</div>}

      <div className="card">
        {loading ? (
          <div className="empty">Chargement des tickets…</div>
        ) : tickets.length === 0 ? (
          <div className="empty">
            <strong>Aucun ticket</strong>
            Aucune demande ne correspond à ces critères.
          </div>
        ) : (
          <div className="table-wrap">
            <table>
              <thead>
                <tr>
                  <th>Référence</th>
                  <th>Sujet</th>
                  <th>Catégorie</th>
                  <th>Priorité</th>
                  <th>Statut</th>
                  {staff && <th>Assigné à</th>}
                  <th>Créé le</th>
                </tr>
              </thead>
              <tbody>
                {tickets.map((ticket) => (
                  <tr key={ticket.id} style={{ cursor: 'pointer' }} onClick={() => setSelectedId(ticket.id)}>
                    <td><span style={{ fontFamily: 'ui-monospace, monospace', fontSize: 12 }}>{ticket.reference}</span></td>
                    <td>
                      <div className="row-title">{ticket.title}</div>
                      <div className="row-sub">{ticket.createdByName} · {ticket.commentsCount} commentaire(s)</div>
                    </td>
                    <td>{CATEGORY_LABELS[ticket.category] || ticket.category}</td>
                    <td><span className={`badge badge-${ticket.priority}`}>{PRIORITY_LABELS[ticket.priority]}</span></td>
                    <td><span className={`badge badge-${ticket.status}`}>{STATUS_LABELS[ticket.status]}</span></td>
                    {staff && <td>{ticket.assignedToName || <span style={{ color: '#94a3b8' }}>Non assigné</span>}</td>}
                    <td style={{ color: '#64748b', fontSize: 12 }}>{formatDate(ticket.createdAt)}</td>
                  </tr>
                ))}
              </tbody>
            </table>
          </div>
        )}
      </div>

      {creating && (
        <CreateTicketModal user={user} initial={prefill}
                           onClose={() => { setCreating(false); onPrefillConsumed?.() }}
                           onCreated={handleCreated} />
      )}

      {selectedId && (
        <TicketDetailModal ticketId={selectedId} user={user}
                           onClose={() => setSelectedId(null)}
                           onChanged={load} />
      )}
    </div>
  )
}

function CreateTicketModal({ initial, onClose, onCreated }) {
  const [form, setForm] = useState({
    title: initial?.title || '',
    description: initial?.description || '',
    category: 'OTHER',
    priority: 'MEDIUM',
  })
  const [busy, setBusy] = useState(false)
  const [error, setError] = useState('')
  const [suggesting, setSuggesting] = useState(false)
  const [suggestion, setSuggestion] = useState(null)

  async function suggestCategory() {
    if (!form.title && !form.description) return
    setSuggesting(true)
    setSuggestion(null)
    try {
      const result = await api('/ai/classify', {
        method: 'POST',
        body: JSON.stringify({ subject: form.title, description: form.description }),
      })
      const mapped = ML_CATEGORY_MAP[result.category] || 'OTHER'
      setForm((current) => ({ ...current, category: mapped }))
      setSuggestion({ ...result, mapped })
    } catch (err) {
      setSuggestion({ error: err.message })
    } finally {
      setSuggesting(false)
    }
  }

  async function submit(event) {
    event.preventDefault()
    setBusy(true)
    setError('')
    try {
      const ticket = await api('/tickets', { method: 'POST', body: JSON.stringify(form) })
      onCreated(ticket)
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
            <h3>Nouvelle demande</h3>
            <div style={{ color: '#64748b', fontSize: 12, marginTop: 4 }}>
              L’assistant IA proposera une piste de résolution dès la création.
            </div>
          </div>
          <button type="button" className="icon-btn" onClick={onClose}>✕</button>
        </div>
        <div className="modal-body">
          {error && <div className="alert">{error}</div>}
          <div className="field">
            <label>Sujet</label>
            <input className="input" required maxLength={200} value={form.title}
                   onChange={(event) => setForm({ ...form, title: event.target.value })}
                   placeholder="Ex. Impossible de me connecter au VPN" />
          </div>
          <div className="field">
            <label>Description détaillée</label>
            <textarea className="textarea" required maxLength={8000} value={form.description}
                      onChange={(event) => setForm({ ...form, description: event.target.value })}
                      placeholder="Contexte, message d'erreur, poste concerné…" />
          </div>
          <div className="upload-row">
            <div className="field">
              <label>Catégorie</label>
              <select className="select" value={form.category}
                      onChange={(event) => setForm({ ...form, category: event.target.value })}>
                {CATEGORIES.map((category) => <option key={category} value={category}>{CATEGORY_LABELS[category]}</option>)}
              </select>
              <button type="button" className="btn btn-ghost btn-sm" style={{ marginTop: 6 }}
                      disabled={busy || suggesting || (!form.title && !form.description)}
                      onClick={suggestCategory}>
                {suggesting ? 'Analyse…' : '✦ Suggérer la catégorie (IA)'}
              </button>
              {suggestion && !suggestion.error && (
                <div style={{ color: '#64748b', fontSize: 12, marginTop: 4 }}>
                  Suggestion : {CATEGORY_LABELS[suggestion.mapped] || suggestion.mapped}
                  {typeof suggestion.confidence === 'number'
                    ? ` · confiance ${(suggestion.confidence * 100).toFixed(0)} %`
                    : ''} · à valider
                </div>
              )}
              {suggestion?.error && (
                <div style={{ color: '#b91c1c', fontSize: 12, marginTop: 4 }}>{suggestion.error}</div>
              )}
            </div>
            <div className="field">
              <label>Priorité</label>
              <select className="select" value={form.priority}
                      onChange={(event) => setForm({ ...form, priority: event.target.value })}>
                {PRIORITIES.map((priority) => <option key={priority} value={priority}>{PRIORITY_LABELS[priority]}</option>)}
              </select>
            </div>
          </div>
        </div>
        <div className="modal-foot">
          <button type="button" className="btn btn-ghost" onClick={onClose}>Annuler</button>
          <button className="btn btn-primary" disabled={busy}>{busy ? 'Envoi…' : 'Créer le ticket'}</button>
        </div>
      </form>
    </div>
  )
}

function TicketDetailModal({ ticketId, user, onClose, onChanged }) {
  const [ticket, setTicket] = useState(null)
  const [comments, setComments] = useState([])
  const [comment, setComment] = useState('')
  const [status, setStatus] = useState('')
  const [priority, setPriority] = useState('')
  const [resolution, setResolution] = useState('')
  const [busy, setBusy] = useState(false)
  const [error, setError] = useState('')
  const [editingCommentId, setEditingCommentId] = useState(null)
  const [commentDraft, setCommentDraft] = useState('')
  const staff = isSupport(user)

  const load = useCallback(async () => {
    try {
      const [detail, list] = await Promise.all([
        api(`/tickets/${ticketId}`),
        api(`/tickets/${ticketId}/comments`),
      ])
      setTicket(detail)
      setComments(list)
      setStatus(detail.status)
      setPriority(detail.priority)
      setResolution(detail.resolutionNote || '')
    } catch (err) {
      setError(err.message)
    }
  }, [ticketId])

  useEffect(() => { load() }, [load])

  async function save() {
    setBusy(true)
    setError('')
    try {
      const payload = staff
        ? { status, priority, resolutionNote: resolution || null }
        : { status }
      const updated = await api(`/tickets/${ticketId}`, { method: 'PATCH', body: JSON.stringify(payload) })
      setTicket(updated)
      onChanged?.()
    } catch (err) {
      setError(err.message)
    } finally {
      setBusy(false)
    }
  }

  async function assignToMe() {
    setBusy(true)
    try {
      const updated = await api(`/tickets/${ticketId}`, {
        method: 'PATCH',
        body: JSON.stringify({ assignedToId: user.id, assignedToName: user.fullName, status: 'IN_PROGRESS' }),
      })
      setTicket(updated)
      setStatus(updated.status)
      onChanged?.()
    } catch (err) {
      setError(err.message)
    } finally {
      setBusy(false)
    }
  }

  async function addComment(event) {
    event.preventDefault()
    if (!comment.trim()) return
    setBusy(true)
    try {
      const created = await api(`/tickets/${ticketId}/comments`, {
        method: 'POST', body: JSON.stringify({ content: comment.trim() }),
      })
      setComments((current) => [...current, created])
      setComment('')
      onChanged?.()
    } catch (err) {
      setError(err.message)
    } finally {
      setBusy(false)
    }
  }

  function startEditComment(item) {
    setEditingCommentId(item.id)
    setCommentDraft(item.content)
  }

  async function saveComment(item) {
    if (!commentDraft.trim()) return
    setBusy(true)
    try {
      const updated = await api(`/tickets/${ticketId}/comments/${item.id}`, {
        method: 'PATCH', body: JSON.stringify({ content: commentDraft.trim() }),
      })
      setComments((current) => current.map((value) => value.id === item.id ? updated : value))
      setEditingCommentId(null)
      setCommentDraft('')
      onChanged?.()
    } catch (err) {
      setError(err.message)
    } finally {
      setBusy(false)
    }
  }

  async function removeComment(item) {
    if (!window.confirm('Supprimer ce commentaire ?')) return
    setBusy(true)
    try {
      await api(`/tickets/${ticketId}/comments/${item.id}`, { method: 'DELETE' })
      setComments((current) => current.filter((value) => value.id !== item.id))
      onChanged?.()
    } catch (err) {
      setError(err.message)
    } finally {
      setBusy(false)
    }
  }

  return (
    <div className="modal-backdrop" onClick={onClose}>
      <div className="modal" style={{ maxWidth: 720 }} onClick={(event) => event.stopPropagation()}>
        <div className="modal-head">
          <div style={{ minWidth: 0 }}>
            <div style={{ display: 'flex', gap: 8, flexWrap: 'wrap', alignItems: 'center', marginBottom: 6 }}>
              <span style={{ fontFamily: 'ui-monospace, monospace', fontSize: 12, color: '#64748b' }}>{ticket?.reference || '…'}</span>
              {ticket && <span className={`badge badge-${ticket.status}`}>{STATUS_LABELS[ticket.status]}</span>}
              {ticket && <span className={`badge badge-${ticket.priority}`}>{PRIORITY_LABELS[ticket.priority]}</span>}
            </div>
            <h3>{ticket?.title || 'Chargement…'}</h3>
          </div>
          <button className="icon-btn" onClick={onClose}>✕</button>
        </div>

        <div className="modal-body">
          {error && <div className="alert">{error}</div>}
          {!ticket ? <div className="empty">Chargement du ticket…</div> : (
            <>
              <div className="kv" style={{ marginBottom: 16 }}>
                <div className="kv-row"><span className="k">Demandeur</span><span className="v">{ticket.createdByName} ({ticket.createdByEmail})</span></div>
                <div className="kv-row"><span className="k">Catégorie</span><span className="v">{CATEGORY_LABELS[ticket.category] || ticket.category}</span></div>
                <div className="kv-row"><span className="k">Assigné à</span><span className="v">{ticket.assignedToName || 'Non assigné'}</span></div>
                <div className="kv-row"><span className="k">Créé le</span><span className="v">{formatDate(ticket.createdAt)}</span></div>
                <div className="kv-row"><span className="k">Mis à jour</span><span className="v">{formatDate(ticket.updatedAt)}</span></div>
              </div>

              <div className="section-title" style={{ marginTop: 0 }}>Description</div>
              <div className="prose">{ticket.description}</div>

              {ticket.aiSuggestion && (
                <div className="ai-box">
                  <strong>Piste de résolution proposée par l’assistant</strong>
                  {ticket.aiSuggestion}
                </div>
              )}

              {ticket.resolutionNote && (
                <>
                  <div className="section-title">Note de résolution</div>
                  <div className="prose">{ticket.resolutionNote}</div>
                </>
              )}

              {staff ? (
                <div style={{ display: 'grid', gap: 12, marginTop: 20 }}>
                  <div className="section-title" style={{ margin: 0 }}>Traitement</div>
                  <div className="upload-row">
                    <div className="field" style={{ margin: 0 }}>
                      <label>Statut</label>
                      <select className="select" value={status} onChange={(event) => setStatus(event.target.value)}>
                        {STATUSES.map((value) => <option key={value} value={value}>{STATUS_LABELS[value]}</option>)}
                      </select>
                    </div>
                    <div className="field" style={{ margin: 0 }}>
                      <label>Priorité</label>
                      <select className="select" value={priority} onChange={(event) => setPriority(event.target.value)}>
                        {PRIORITIES.map((value) => <option key={value} value={value}>{PRIORITY_LABELS[value]}</option>)}
                      </select>
                    </div>
                  </div>
                  <div className="field" style={{ margin: 0 }}>
                    <label>Note de résolution</label>
                    <textarea className="textarea" style={{ minHeight: 70 }} value={resolution}
                              onChange={(event) => setResolution(event.target.value)}
                              placeholder="Cause identifiée, action réalisée…" />
                  </div>
                  <div style={{ display: 'flex', gap: 8 }}>
                    <button className="btn btn-primary btn-sm" disabled={busy} onClick={save}>Enregistrer</button>
                    {!ticket.assignedToId && (
                      <button className="btn btn-ghost btn-sm" disabled={busy} onClick={assignToMe}>M’assigner le ticket</button>
                    )}
                  </div>
                </div>
              ) : (
                ticket.status !== 'CLOSED' && (
                  <div style={{ marginTop: 16 }}>
                    <button className="btn btn-ghost btn-sm" disabled={busy}
                            onClick={() => api(`/tickets/${ticketId}`, { method: 'PATCH', body: JSON.stringify({ status: 'CLOSED' }) })
                              .then((updated) => { setTicket(updated); onChanged?.() })
                              .catch((err) => setError(err.message))}>
                      Clôturer ma demande
                    </button>
                  </div>
                )
              )}

              <div className="section-title">Échanges ({comments.length})</div>
              {comments.length === 0 && <div style={{ color: '#64748b', fontSize: 12.5 }}>Aucun commentaire pour l’instant.</div>}
              {comments.map((item) => (
                <div key={item.id} className="comment">
                  <div className="c-head">
                    <span className="c-author">{item.authorName}</span>
                    <span>{formatDate(item.createdAt)}</span>
                  </div>
                  {editingCommentId === item.id ? (
                    <div style={{ display: 'grid', gap: 6 }}>
                      <textarea className="textarea" style={{ minHeight: 60 }} value={commentDraft}
                                onChange={(event) => setCommentDraft(event.target.value)} />
                      <div style={{ display: 'flex', gap: 6 }}>
                        <button className="btn btn-primary btn-sm" disabled={busy || !commentDraft.trim()}
                                onClick={() => saveComment(item)}>Enregistrer</button>
                        <button className="btn btn-ghost btn-sm" onClick={() => setEditingCommentId(null)}>Annuler</button>
                      </div>
                    </div>
                  ) : (
                    <>
                      <div style={{ fontSize: 13, whiteSpace: 'pre-wrap' }}>{item.content}</div>
                      {(item.authorId === user.id || user.role === 'ADMIN') && (
                        <div style={{ display: 'flex', gap: 6, marginTop: 6 }}>
                          <button className="btn btn-ghost btn-sm" onClick={() => startEditComment(item)}>Modifier</button>
                          <button className="btn btn-ghost btn-sm" onClick={() => removeComment(item)}>Supprimer</button>
                        </div>
                      )}
                    </>
                  )}
                </div>
              ))}

              <form onSubmit={addComment} style={{ display: 'flex', gap: 8, marginTop: 12 }}>
                <input className="input" value={comment} onChange={(event) => setComment(event.target.value)}
                       placeholder="Ajouter un commentaire…" maxLength={4000} />
                <button className="btn btn-primary" disabled={busy || !comment.trim()}>Envoyer</button>
              </form>
            </>
          )}
        </div>
      </div>
    </div>
  )
}
