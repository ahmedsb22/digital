import { useCallback, useEffect, useRef, useState } from 'react'
import { api, streamApi } from '../api.js'
import { timeAgo } from '../utils.js'

const STORAGE_KEY = 'smartdesk.chat'

const STARTERS = [
  'Comment réinitialiser mon mot de passe ?',
  'Mon VPN ne se connecte plus, que faire ?',
  'Comment demander un nouveau matériel ?',
  'Quelle est la procédure pour installer un logiciel ?',
]

function loadConversation() {
  try {
    const stored = JSON.parse(sessionStorage.getItem(STORAGE_KEY) || 'null')
    if (stored && Array.isArray(stored.messages) && stored.messages.length > 0) return stored
  } catch {
    /* ignore */
  }
  return {
    sessionId: null,
    messages: [{
      role: 'assistant',
      content: "Bonjour ! Je suis l'assistant support de SmartDesk. Posez-moi votre question : je consulte la base de connaissances interne pour vous répondre avec des sources.",
      sources: [],
    }],
  }
}

export default function ChatPage({ user, onNavigate }) {
  const [conversation, setConversation] = useState(loadConversation)
  const [input, setInput] = useState('')
  const [busy, setBusy] = useState(false)
  const [error, setError] = useState('')
  const [detail, setDetail] = useState(null)
  const [sessions, setSessions] = useState([])
  const bodyRef = useRef(null)

  const messages = conversation.messages
  const latestSources = [...messages].reverse().find((m) => m.role === 'assistant' && m.sources?.length)?.sources || []
  const lastMessage = messages[messages.length - 1]
  const awaitingFirstToken = busy && lastMessage?.role === 'assistant' && !lastMessage.content

  const loadSessions = useCallback(async () => {
    try {
      setSessions(await api(`/ai/conversations?user_id=${encodeURIComponent(user.id)}`))
    } catch {
      setSessions([])
    }
  }, [user.id])

  useEffect(() => {
    sessionStorage.setItem(STORAGE_KEY, JSON.stringify(conversation))
  }, [conversation])

  useEffect(() => { loadSessions() }, [loadSessions])

  useEffect(() => {
    if (bodyRef.current) bodyRef.current.scrollTop = bodyRef.current.scrollHeight
  }, [messages.length, busy])

  async function send(text) {
    const question = (text ?? input).trim()
    if (!question || busy) return

    setInput('')
    setError('')
    setBusy(true)
    setConversation((current) => ({
      ...current,
      messages: [
        ...current.messages,
        { role: 'user', content: question },
        { role: 'assistant', content: '', sources: [], streaming: true },
      ],
    }))

    // Met à jour le message assistant en cours (toujours le dernier).
    const patchLast = (patch) => setConversation((current) => ({
      ...current,
      messages: current.messages.map((message, index) => (
        index === current.messages.length - 1 ? { ...message, ...patch } : message
      )),
    }))

    try {
      await streamApi('/ai/chat/stream', {
        message: question,
        user_id: user.id,
        session_id: conversation.sessionId,
      }, (event, payload) => {
        if (event === 'meta') {
          setConversation((current) => ({ ...current, sessionId: payload.session_id }))
          patchLast({ sources: payload.sources || [], strategy: payload.strategy })
        } else if (event === 'token') {
          setConversation((current) => ({
            ...current,
            messages: current.messages.map((message, index) => (
              index === current.messages.length - 1
                ? { ...message, content: (message.content || '') + payload.text }
                : message
            )),
          }))
        } else if (event === 'done') {
          setConversation((current) => ({ ...current, sessionId: payload.session_id }))
          patchLast({
            content: payload.answer,
            streaming: false,
            question,
            meta: {
              latency: payload.latency_ms,
              usedLlm: payload.used_llm,
              at: new Date().toISOString(),
        requestId: payload.request_id,
            },
          })
          loadSessions()
        } else if (event === 'error') {
          throw new Error(payload.detail || 'Assistant indisponible')
        }
      })
    } catch (err) {
      setError(err.message)
      patchLast({
        content: "L'assistant est momentanément indisponible. Vous pouvez créer un ticket pour qu'un agent prenne le relais.",
        sources: [],
        streaming: false,
        failed: true,
      })
    } finally {
      setBusy(false)
    }
  }

  function resetConversation() {
    setConversation(loadConversation())
    setError('')
    setDetail(null)
  }

  async function openSession(session) {
    try {
      const messages = await api(`/ai/conversations/${session.id}/messages`)
      setConversation({
        sessionId: session.id,
        messages: messages.map((message) => ({
          role: message.role,
          content: message.content,
          sources: message.sources || [],
        })),
      })
      setError('')
    } catch (err) {
      setError(err.message)
    }
  }

  async function deleteSession(session) {
    if (!window.confirm('Supprimer cette conversation ?')) return
    try {
      await api(`/ai/conversations/${session.id}?user_id=${encodeURIComponent(user.id)}`, { method: 'DELETE' })
      if (conversation.sessionId === session.id) resetConversation()
      loadSessions()
    } catch (err) {
      setError(err.message)
    }
  }

  function escalate() {
    const lastQuestion = [...messages].reverse().find((m) => m.role === 'user')?.content || ''
    onNavigate('tickets', {
      title: lastQuestion.slice(0, 180),
      description: lastQuestion ? `${lastQuestion}\n\nDemande escaladée depuis l'assistant virtuel.` : '',
    })
  }

  return (
    <div className="chat-grid">
      <section className="card chat-card">
        <div className="chat-head">
          <div>
            <div className="title">Assistant SmartDesk</div>
            <div className="sub">Recherche sémantique · pgvector · génération locale</div>
          </div>
          <div style={{ display: 'flex', gap: 8 }}>
            <button className="btn btn-ghost btn-sm" onClick={resetConversation}>Nouvelle conversation</button>
            <button className="btn btn-primary btn-sm" onClick={escalate}>Créer un ticket</button>
          </div>
        </div>

        <div className="chat-body" ref={bodyRef}>
          {messages.map((message, index) => {
            if (message.streaming && !message.content) return null
            return (
            <div key={index} className={`msg ${message.role}`}>
              <div className="msg-avatar">{message.role === 'user' ? 'Vous' : 'IA'}</div>
              <div>
                <div className="bubble">
                  {message.content}
                  {message.streaming && message.content ? <span className="stream-caret">▍</span> : null}
                  {message.sources?.length > 0 && (
                    <div className="chat-sources">
                      {message.sources.map((source, sourceIndex) => (
                        <button key={`${source.doc_id}-${source.chunk_index}`} className="source-chip"
                                onClick={() => setDetail(source)}>
                          <div className="src-title">[S{sourceIndex + 1}] {source.title}</div>
                          <div>{source.category} · pertinence {(source.score * 100).toFixed(0)}%</div>
                        </button>
                      ))}
                    </div>
                  )}
                </div>
                {message.meta && (
                  <div className="meta">
                    {message.meta.usedLlm ? 'Réponse générée à partir des sources' : 'Extrait de la base de connaissances'}
                    {' · '}{message.meta.latency} ms
                    {message.meta.provider && <> · <span className="provider-badge">{message.meta.provider}</span></>}
                    {message.requestId && (
                      <span className="feedback-buttons">
                        <button
                          className="icon-btn feedback-btn"
                          title="Réponse utile"
                          onClick={() => api('/ai/feedback', {
                            method: 'POST',
                            body: JSON.stringify({ request_id: message.requestId, rating: 1, user_id: user.id }),
                          })}
                        >👍</button>
                        <button
                          className="icon-btn feedback-btn"
                          title="Réponse non utile"
                          onClick={() => api('/ai/feedback', {
                            method: 'POST',
                            body: JSON.stringify({ request_id: message.requestId, rating: -1, user_id: user.id }),
                          })}
                        >👎</button>
                      </span>
                    )}
                  </div>
                )}
              </div>
            </div>
            )
          })}

          {awaitingFirstToken && (
            <div className="msg assistant">
              <div className="msg-avatar">IA</div>
              <div className="bubble">
                <div className="typing"><span /><span /><span /></div>
              </div>
            </div>
          )}

          {messages.length === 1 && !busy && (
            <div style={{ display: 'grid', gap: 8, marginTop: 8 }}>
              <div style={{ fontSize: 12, color: '#64748b', fontWeight: 600 }}>Exemples de questions</div>
              {STARTERS.map((starter) => (
                <button key={starter} className="source-chip" style={{ fontSize: 12.5 }} onClick={() => send(starter)}>
                  {starter}
                </button>
              ))}
            </div>
          )}
        </div>

        <div className="chat-input">
          {error && <div className="alert" style={{ marginBottom: 10 }}>{error}</div>}
          <form onSubmit={(event) => { event.preventDefault(); send() }}>
            <textarea value={input} onChange={(event) => setInput(event.target.value)}
                      placeholder="Décrivez votre problème ou posez votre question…"
                      onKeyDown={(event) => {
                        if (event.key === 'Enter' && !event.shiftKey) {
                          event.preventDefault()
                          send()
                        }
                      }} />
            <button className="btn btn-primary" disabled={busy || !input.trim()}>Envoyer</button>
          </form>
        </div>
      </section>

      <aside className="side-panel">
        <div className="card card-pad">
          <h3>Historique</h3>
          {sessions.length === 0 && <p style={{ color: '#64748b', fontSize: 12.5, margin: 0 }}>Vos conversations enregistrées apparaîtront ici.</p>}
          <div style={{ display: 'grid', gap: 6 }}>
            {sessions.map((session) => (
              <div key={session.id} style={{ display: 'flex', gap: 4, alignItems: 'center' }}>
                <button className="source-chip" style={{ flex: 1, textAlign: 'left' }}
                        onClick={() => openSession(session)}>
                  <div className="src-title">{session.title || 'Conversation'}</div>
                  <div>{session.message_count} message(s) · {timeAgo(session.last_message_at || session.created_at)}</div>
                </button>
                <button className="icon-btn" title="Supprimer la conversation"
                        onClick={() => deleteSession(session)}>✕</button>
              </div>
            ))}
          </div>
        </div>
        <div className="card card-pad">
          <h3>Sources de la dernière réponse</h3>
          {latestSources.length === 0 && <p style={{ color: '#64748b', fontSize: 12.5, margin: 0 }}>Les extraits utilisés pour répondre apparaîtront ici.</p>}
          <div style={{ display: 'grid', gap: 8 }}>
            {latestSources.map((source, index) => (
              <button key={`${source.doc_id}-${source.chunk_index}`} className="source-chip" onClick={() => setDetail(source)}>
                <div className="src-title">[S{index + 1}] {source.title}</div>
                <div>{source.category} · section {source.chunk_index + 1}</div>
              </button>
            ))}
          </div>
        </div>
        <div className="card card-pad">
          <h3>Bon à savoir</h3>
          <ul>
            <li>Les réponses proviennent uniquement des procédures validées par la DSI.</li>
            <li>Si aucune source pertinente n'existe, l'assistant vous invite à ouvrir un ticket.</li>
            <li>Vos échanges sont conservés pour améliorer la qualité du support.</li>
          </ul>
        </div>
      </aside>

      {detail && (
        <div className="modal-backdrop" onClick={() => setDetail(null)}>
          <div className="modal" onClick={(event) => event.stopPropagation()}>
            <div className="modal-head">
              <div>
                <h3>{detail.title}</h3>
                <div style={{ color: '#64748b', fontSize: 12, marginTop: 4 }}>
                  {detail.category} · section {detail.chunk_index + 1} · pertinence {(detail.score * 100).toFixed(0)}%
                </div>
              </div>
              <button className="icon-btn" onClick={() => setDetail(null)}>✕</button>
            </div>
            <div className="modal-body">
              <div className="prose">{detail.excerpt}</div>
            </div>
          </div>
        </div>
      )}
    </div>
  )
}
