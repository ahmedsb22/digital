import { useState } from 'react'
import { api } from './api.js'

function tokenFromHash() {
  const query = window.location.hash.split('?')[1] || ''
  return new URLSearchParams(query).get('token') || ''
}

export default function ResetPasswordPage({ onDone }) {
  const [email, setEmail] = useState('')
  const [token, setToken] = useState(tokenFromHash())
  const [password, setPassword] = useState('')
  const [confirmation, setConfirmation] = useState('')
  const [message, setMessage] = useState('')
  const [error, setError] = useState('')
  const [busy, setBusy] = useState(false)

  async function requestLink(event) {
    event.preventDefault()
    setBusy(true)
    setError('')
    setMessage('')
    try {
      await api('/auth/password-reset/request', {
        method: 'POST',
        body: JSON.stringify({ email: email.trim() }),
      })
      setMessage('Si un compte existe pour cette adresse, un lien valable 30 minutes vient d’être envoyé.')
    } catch (err) {
      setError(err.message)
    } finally {
      setBusy(false)
    }
  }

  async function confirmReset(event) {
    event.preventDefault()
    setError('')
    setMessage('')
    if (password !== confirmation) {
      setError('Les deux mots de passe ne correspondent pas.')
      return
    }
    setBusy(true)
    try {
      await api('/auth/password-reset/confirm', {
        method: 'POST',
        body: JSON.stringify({ token: token.trim(), newPassword: password }),
      })
      setMessage('Mot de passe modifié. Vous pouvez maintenant vous connecter.')
      setToken('')
      setPassword('')
      setConfirmation('')
    } catch (err) {
      setError(err.message)
    } finally {
      setBusy(false)
    }
  }

  return (
    <div className="auth-page" style={{ gridTemplateColumns: '1fr' }}>
      <div className="auth-panel" style={{ margin: 'auto', width: 'min(460px, 92vw)' }}>
        <h2>Réinitialiser le mot de passe</h2>
        <p className="subtle">
          Recevez un lien à usage unique, puis choisissez un nouveau mot de passe.
        </p>

        {error && <div className="alert">{error}</div>}
        {message && <div className="alert" style={{ background: '#ecfdf5', color: '#065f46' }}>{message}</div>}

        <form onSubmit={requestLink}>
          <div className="field">
            <label>Adresse email</label>
            <input className="input" type="email" required value={email}
                   onChange={(event) => setEmail(event.target.value)}
                   placeholder="prenom.nom@smartdesk.io" autoComplete="email" />
          </div>
          <button className="btn btn-primary btn-block" disabled={busy}>
            {busy ? <><span className="spinner" /> Envoi…</> : 'Envoyer le lien'}
          </button>
        </form>

        <hr style={{ border: 0, borderTop: '1px solid #e2e8f0', margin: '20px 0' }} />

        <form onSubmit={confirmReset}>
          <div className="field">
            <label>Jeton reçu par email</label>
            <input className="input" required value={token}
                   onChange={(event) => setToken(event.target.value)}
                   placeholder="Jeton du lien" autoComplete="one-time-code" />
          </div>
          <div className="field">
            <label>Nouveau mot de passe</label>
            <input className="input" type="password" required minLength={8} maxLength={100}
                   value={password} onChange={(event) => setPassword(event.target.value)}
                   autoComplete="new-password" />
          </div>
          <div className="field">
            <label>Confirmation</label>
            <input className="input" type="password" required minLength={8} maxLength={100}
                   value={confirmation} onChange={(event) => setConfirmation(event.target.value)}
                   autoComplete="new-password" />
          </div>
          <button className="btn btn-primary btn-block" disabled={busy}>
            {busy ? <><span className="spinner" /> Validation…</> : 'Changer le mot de passe'}
          </button>
        </form>

        <div className="auth-switch">
          <button type="button" onClick={onDone}>Retour à la connexion</button>
        </div>
      </div>
    </div>
  )
}
