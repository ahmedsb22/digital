import { useEffect, useRef, useState } from 'react'

const ICONS = { success: '✓', error: '!', info: 'i' }

export default function Toaster() {
  const [toasts, setToasts] = useState([])
  const timers = useRef(new Map())

  useEffect(() => {
    function onToast(event) {
      const id = `${Date.now()}-${Math.random().toString(16).slice(2)}`
      setToasts((current) => [...current, { id, ...event.detail }])
      const timer = window.setTimeout(() => dismiss(id), 4000)
      timers.current.set(id, timer)
    }
    function dismiss(id) {
      setToasts((current) => current.filter((toast) => toast.id !== id))
      window.clearTimeout(timers.current.get(id))
      timers.current.delete(id)
    }
    window.addEventListener('smartdesk:toast', onToast)
    return () => {
      window.removeEventListener('smartdesk:toast', onToast)
      timers.current.forEach((timer) => window.clearTimeout(timer))
    }
  }, [])

  return (
    <div className="toaster" aria-live="polite">
      {toasts.map((toast) => (
        <div key={toast.id} className={`toast toast-${toast.type || 'success'}`}>
          <span className="toast-icon">{ICONS[toast.type] || ICONS.success}</span>
          <span>{toast.message}</span>
        </div>
      ))}
    </div>
  )
}
