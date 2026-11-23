import { useCallback, useEffect, useRef, useState } from 'react'
import { api, getToken } from '../api.js'
import { DOC_STATUS_LABELS, formatDate, isSupport } from '../utils.js'
import { notify } from '../toast.js'

const CATEGORIES = ['ACCESS', 'NETWORK', 'HARDWARE', 'SOFTWARE', 'EMAIL', 'SECURITY', 'GENERAL']

export default function KnowledgePage({ user }) {
  const [documents, setDocuments] = useState([])
  const [stats, setStats] = useState(null)
  const [loading, setLoading] = useState(true)
  const [error, setError] = useState('')
  const [notice, setNotice] = useState('')
  const [search, setSearch] = useState('')
  const [editingDocument, setEditingDocument] = useState(null)
  const staff = isSupport(user)
  const admin = user.role === 'ADMIN'

  const load = useCallback(async () => {
    setLoading(true)
    try {
      const [list, summary] = await Promise.all([api('/kb/documents'), api('/kb/stats')])
      setDocuments(list)
      setStats(summary)
      setError('')
    } catch (err) {
      setError(err.message)
    } finally {
      setLoading(false)
    }
  }, [])

  useEffect(() => { load() }, [load])

  async function download(document) {
    try {
      const response = await fetch(`/api/kb/documents/${document.id}/download`, {
        headers: { Authorization: `Bearer ${getToken()}` },
      })
      if (!response.ok) throw new Error('Téléchargement impossible')
      const blob = await response.blob()
      const url = URL.createObjectURL(blob)
      const link = window.document.createElement('a')
      link.href = url
      link.download = document.originalFilename
      link.click()
      URL.revokeObjectURL(url)
    } catch (err) {
      setError(err.message)
    }
  }

  async function reindex(document) {
    setError('')
    setNotice('')
    try {
      await api(`/kb/documents/${document.id}/reindex`, { method: 'POST' })
      setNotice(`Réindexation lancée pour « ${document.title} ».`)
      notify(`« ${document.title} » réindexé.`)
      load()
    } catch (err) {
      setError(err.message)
    }
  }

  async function remove(document) {
    if (!window.confirm(`Supprimer définitivement « ${document.title} » ?`)) return
    try {
      await api(`/kb/documents/${document.id}`, { method: 'DELETE' })
      setNotice('Document supprimé.')
      notify('Document supprimé de la base de connaissances.', 'info')
      load()
    } catch (err) {
      setError(err.message)
    }
  }

  const visible = documents.filter((document) =>
    !search.trim() || `${document.title} ${document.originalFilename} ${document.category}`
      .toLowerCase().includes(search.trim().toLowerCase()))

  return (
    <div>
      <div className="page-head">
        <div>
          <h2 style={{ fontSize: 20 }}>Documents internes</h2>
          <p>Formats acceptés : PDF, DOCX, TXT, Markdown, HTML (20 Mo max).</p>
        </div>
        <button className="btn btn-ghost btn-sm" onClick={load}>Rafraîchir</button>
      </div>

      {stats && (
        <div className="stats-grid">
          <div className="stat"><div className="label">Documents</div><div className="value">{stats.totalDocuments}</div><div className="hint">dans la base</div></div>
          <div className="stat"><div className="label">Indexés</div><div className="value" style={{ color: '#047857' }}>{stats.indexed}</div><div className="hint">disponibles pour l’IA</div></div>
          <div className="stat"><div className="label">En attente</div><div className="value">{stats.pending}</div><div className="hint">indexation en cours</div></div>
          <div className="stat"><div className="label">Fragments</div><div className="value">{stats.totalChunks}</div><div className="hint">vecteurs pgvector</div></div>
          <div className="stat"><div className="label">Échecs</div><div className="value" style={{ color: stats.failed ? '#b91c1c' : undefined }}>{stats.failed}</div><div className="hint">à réindexer</div></div>
        </div>
      )}

      {error && <div className="alert">{error}</div>}
      {notice && <div className="alert alert-info">{notice}</div>}

      <div style={{ display: 'grid', gridTemplateColumns: staff ? 'minmax(0, 1fr) 340px' : '1fr', gap: 18, alignItems: 'start' }}>
        <div className="card">
          <div className="toolbar" style={{ padding: '14px 16px 0' }}>
            <input className="input" placeholder="Rechercher un document…" value={search}
                   onChange={(event) => setSearch(event.target.value)} />
            <div className="spacer" />
            <span style={{ color: '#64748b', fontSize: 12 }}>{visible.length} document(s)</span>
          </div>
          {loading ? (
            <div className="empty">Chargement de la base…</div>
          ) : visible.length === 0 ? (
            <div className="empty"><strong>Aucun document</strong>Importez une procédure pour alimenter l’assistant.</div>
          ) : (
            <div className="table-wrap">
              <table className="kb-table">
                <thead>
                  <tr>
                    <th>Document</th>
                    <th>Catégorie</th>
                    <th>Statut</th>
                    <th>Fragments</th>
                    <th>Ajouté le</th>
                    <th />
                  </tr>
                </thead>
                <tbody>
                  {visible.map((document) => (
                    <tr key={document.id}>
                      <td>
                        <div className="row-title">{document.title}</div>
                        <div className="row-sub">{document.originalFilename} · {(document.sizeBytes / 1024).toFixed(0)} Ko</div>
                        {document.errorMessage && <div className="row-sub" style={{ color: '#b91c1c' }}>{document.errorMessage}</div>}
                      </td>
                      <td>{document.category}</td>
                      <td><span className={`badge badge-${document.status}`}>{DOC_STATUS_LABELS[document.status] || document.status}</span></td>
                      <td>{document.chunkCount}</td>
                      <td style={{ color: '#64748b', fontSize: 12 }}>{formatDate(document.createdAt)}</td>
                      <td>
                        <div style={{ display: 'flex', gap: 4, justifyContent: 'flex-end' }}>
                          <button className="btn-icon" title="Télécharger" aria-label={`Télécharger ${document.title}`}
                                  onClick={() => download(document)}>⤓</button>
                          {staff && (
                            <button className="btn-icon" title="Modifier" aria-label={`Modifier ${document.title}`}
                                    onClick={() => setEditingDocument(document)}>✎</button>
                          )}
                          {staff && (
                            <button className="btn-icon" title="Réindexer" aria-label={`Réindexer ${document.title}`}
                                    onClick={() => reindex(document)}>↻</button>
                          )}
                          {admin && (
                            <button className="btn-icon btn-icon-danger" title="Supprimer"
                                    aria-label={`Supprimer ${document.title}`}
                                    onClick={() => remove(document)}>✕</button>
                          )}
                        </div>
                      </td>
                    </tr>
                  ))}
                </tbody>
              </table>
            </div>
          )}
        </div>

        {staff && <UploadCard onUploaded={() => {
          setNotice('Document importé : indexation en cours…')
          notify('Document importé, indexation lancée.', 'info')
          load()
        }}
                              onError={setError} />}
      </div>

      {editingDocument && (
        <EditDocumentModal document={editingDocument}
                           onClose={() => setEditingDocument(null)}
                           onSaved={() => {
                             setNotice('Métadonnées mises à jour.')
                             notify('Document mis à jour.', 'info')
                             setEditingDocument(null)
                             load()
                           }} />
      )}
    </div>
  )
}

function EditDocumentModal({ document, onClose, onSaved }) {
  const [form, setForm] = useState({ title: document.title, category: document.category })
  const [busy, setBusy] = useState(false)
  const [error, setError] = useState('')

  async function submit(event) {
    event.preventDefault()
    setBusy(true)
    setError('')
    try {
      await api(`/kb/documents/${document.id}`, {
        method: 'PATCH', body: JSON.stringify(form),
      })
      onSaved()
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
            <h3>Modifier le document</h3>
            <div style={{ color: '#64748b', fontSize: 12, marginTop: 4 }}>{document.originalFilename}</div>
          </div>
          <button type="button" className="icon-btn" onClick={onClose}>✕</button>
        </div>
        <div className="modal-body">
          {error && <div className="alert">{error}</div>}
          <div className="field">
            <label>Titre</label>
            <input className="input" required maxLength={250} value={form.title}
                   onChange={(event) => setForm({ ...form, title: event.target.value })} />
          </div>
          <div className="field">
            <label>Catégorie</label>
            <select className="select" value={form.category}
                    onChange={(event) => setForm({ ...form, category: event.target.value })}>
              {CATEGORIES.map((category) => <option key={category} value={category}>{category}</option>)}
            </select>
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

function UploadCard({ onUploaded, onError }) {
  const [form, setForm] = useState({ title: '', category: 'GENERAL', file: null })
  const [busy, setBusy] = useState(false)
  const inputRef = useRef(null)

  async function submit(event) {
    event.preventDefault()
    if (!form.file) { onError('Sélectionnez un fichier à importer.'); return }
    setBusy(true)
    onError('')
    const data = new FormData()
    data.append('file', form.file)
    data.append('title', form.title.trim() || form.file.name.replace(/\.[^.]+$/, ''))
    data.append('category', form.category)
    try {
      await api('/kb/documents', { method: 'POST', body: data })
      setForm({ title: '', category: 'GENERAL', file: null })
      if (inputRef.current) inputRef.current.value = ''
      onUploaded()
    } catch (err) {
      onError(err.message)
    } finally {
      setBusy(false)
    }
  }

  return (
    <form className="card card-pad" onSubmit={submit}>
      <h3 style={{ fontSize: 14, marginBottom: 12 }}>Importer une procédure</h3>
      <div className="field">
        <label>Titre</label>
        <input className="input" value={form.title} onChange={(event) => setForm({ ...form, title: event.target.value })}
               placeholder="Ex. Procédure VPN" maxLength={200} />
      </div>
      <div className="field">
        <label>Catégorie</label>
        <select className="select" value={form.category} onChange={(event) => setForm({ ...form, category: event.target.value })}>
          {CATEGORIES.map((category) => <option key={category} value={category}>{category}</option>)}
        </select>
      </div>
      <div className="field">
        <label>Fichier</label>
        <label className="dropzone" style={{ display: 'block' }}>
          <input ref={inputRef} type="file" accept=".pdf,.docx,.txt,.md,.html,.htm"
                 onChange={(event) => setForm({ ...form, file: event.target.files?.[0] || null })} />
          <div style={{ fontSize: 22, marginBottom: 4 }}>⇪</div>
          <div>Cliquez pour sélectionner un document</div>
          {form.file && <div className="file-name">{form.file.name}</div>}
        </label>
      </div>
      <button className="btn btn-primary btn-block" disabled={busy}>
        {busy ? 'Import et indexation…' : 'Importer et indexer'}
      </button>
      <p style={{ color: '#64748b', fontSize: 11.5, marginBottom: 0, marginTop: 10 }}>
        Le document est découpé, vectorisé puis stocké dans PostgreSQL (pgvector).
      </p>
    </form>
  )
}
