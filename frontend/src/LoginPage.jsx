import { useState } from 'react'
import { api, storeSession } from './api.js'
import { notify } from './toast.js'

const DEMO_ACCOUNTS = [
  { label: 'Administrateur', email: 'admin@smartdesk.io', password: 'Admin@12345' },
  { label: 'Agent support', email: 'agent@smartdesk.io', password: 'Agent@12345' },
  { label: 'Collaboratrice', email: 'sara.benali@smartdesk.io', password: 'User@12345' },
]

export default function LoginPage({ onAuthenticated }) {
  const [mode, setMode] = useState('login')
  const [form, setForm] = useState({ email: '', password: '', fullName: '', department: '' })
  const [error, setError] = useState('')
  const [busy, setBusy] = useState(false)
  const [showPassword, setShowPassword] = useState(false)

  const update = (key) => (event) => setForm({ ...form, [key]: event.target.value })

  async function submit(event) {
    event.preventDefault()
    setError('')
    setBusy(true)
    try {
      const path = mode === 'login' ? '/auth/login' : '/auth/register'
      const payload = mode === 'login'
        ? { email: form.email.trim(), password: form.password }
        : {
            email: form.email.trim(),
            password: form.password,
            fullName: form.fullName.trim(),
            department: form.department.trim() || null,
          }
      const auth = await api(path, { method: 'POST', body: JSON.stringify(payload) })
      storeSession(auth)
      notify(`Bienvenue ${auth.user.fullName?.split(' ')[0] || ''} !`)
      onAuthenticated(auth.user)
    } catch (err) {
      setError(err.message)
    } finally {
      setBusy(false)
    }
  }

  return (
    <div className="auth-page">
      <div className="auth-hero">
        <div>
          <div className="brand-mark">
            <div className="brand-logo">S</div>
            <span>SmartDesk</span>
          </div>
          <h1>Le support IT,<br />augmenté par l'IA.</h1>
          <p>
            Un guichet unique pour vos demandes informatiques : réponses instantanées issues de
            la base de connaissances, suivi des tickets et collaboration avec les agents.
          </p>
          <div className="auth-points">
            <div className="auth-point"><span className="dot">✦</span><span>Assistant RAG connecté à vos procédures internes</span></div>
            <div className="auth-point"><span className="dot">◉</span><span>Suivi des tickets en temps réel et notifications</span></div>
            <div className="auth-point"><span className="dot">◈</span><span>Microservices sécurisés : JWT, rôles et isolation des données</span></div>
          </div>
        </div>
        <div style={{ color: '#64748b', fontSize: 12 }}>
          Projet PFE — Architecture microservices Spring Boot · FastAPI · pgvector
        </div>
      </div>

      <div className="auth-panel">
        <h2>{mode === 'login' ? 'Connexion' : 'Créer un compte'}</h2>
        <p className="subtle">
          {mode === 'login'
            ? 'Accédez à votre espace de support SmartDesk.'
            : 'Rejoignez le portail support de votre organisation.'}
        </p>

        {error && <div className="alert">{error}</div>}

        <form onSubmit={submit}>
          {mode === 'register' && (
            <>
              <div className="field">
                <label>Nom complet</label>
                <input className="input" value={form.fullName} onChange={update('fullName')}
                       placeholder="Sara Benali" required maxLength={150} />
              </div>
              <div className="field">
                <label>Département</label>
                <input className="input" value={form.department} onChange={update('department')}
                       placeholder="Finance" maxLength={120} />
              </div>
            </>
          )}
          <div className="field">
            <label>Adresse email</label>
            <input className="input" type="email" value={form.email} onChange={update('email')}
                   placeholder="prenom.nom@smartdesk.io" required autoComplete="email" />
          </div>
          <div className="field">
            <label>Mot de passe</label>
            <div className="password-wrap">
              <input className="input" type={showPassword ? 'text' : 'password'} value={form.password}
                     onChange={update('password')} placeholder="••••••••" required
                     minLength={mode === 'register' ? 8 : 1}
                     autoComplete={mode === 'login' ? 'current-password' : 'new-password'} />
              <button type="button" className="password-toggle"
                      onClick={() => setShowPassword((value) => !value)}
                      aria-label={showPassword ? 'Masquer le mot de passe' : 'Afficher le mot de passe'}>
                {showPassword ? 'Masquer' : 'Afficher'}
              </button>
            </div>
          </div>
          <button className="btn btn-primary btn-block" disabled={busy}>
            {busy ? <><span className="spinner" /> Connexion…</> : mode === 'login' ? 'Se connecter' : 'Créer mon compte'}
          </button>
        </form>

        {mode === 'login' && (
          <div className="auth-switch">
            <button type="button" onClick={() => { window.location.hash = '#/reset' }}>
              Mot de passe oublié ?
            </button>
          </div>
        )}

        <div className="auth-switch">
          {mode === 'login' ? 'Pas encore de compte ?' : 'Vous avez déjà un compte ?'}{' '}
          <button type="button" onClick={() => { setMode(mode === 'login' ? 'register' : 'login'); setError('') }}>
            {mode === 'login' ? 'Créer un compte' : 'Se connecter'}
          </button>
        </div>

        {mode === 'login' && (
          <div className="demo-accounts">
            <h4>Comptes de démonstration</h4>
            {DEMO_ACCOUNTS.map((account) => (
              <button key={account.email} type="button" className="demo-account"
                      onClick={() => setForm({ ...form, email: account.email, password: account.password })}>
                <span>{account.label}</span>
                <span>{account.email}</span>
              </button>
            ))}
          </div>
        )}
      </div>
    </div>
  )
}
