export const ROLE_LABELS = {
  COLLABORATOR: 'Collaborateur',
  AGENT: 'Agent support',
  ADMIN: 'Administrateur',
}

export const STATUS_LABELS = {
  OPEN: 'Ouvert',
  IN_PROGRESS: 'En cours',
  RESOLVED: 'Résolu',
  CLOSED: 'Fermé',
}

export const PRIORITY_LABELS = {
  LOW: 'Basse',
  MEDIUM: 'Moyenne',
  HIGH: 'Haute',
  URGENT: 'Urgente',
}

export const CATEGORY_LABELS = {
  HARDWARE: 'Matériel',
  SOFTWARE: 'Logiciel',
  NETWORK: 'Réseau',
  ACCESS: 'Accès / comptes',
  EMAIL: 'Messagerie',
  OTHER: 'Autre',
}

export const DOC_STATUS_LABELS = {
  PENDING: 'En attente',
  INDEXED: 'Indexé',
  FAILED: 'Échec',
}

export function formatDate(value) {
  if (!value) return '—'
  const date = new Date(value)
  if (Number.isNaN(date.getTime())) return '—'
  return date.toLocaleString('fr-FR', {
    day: '2-digit', month: 'short', year: 'numeric', hour: '2-digit', minute: '2-digit',
  })
}

export function timeAgo(value) {
  if (!value) return ''
  const diff = Date.now() - new Date(value).getTime()
  const minutes = Math.round(diff / 60000)
  if (minutes < 1) return "à l'instant"
  if (minutes < 60) return `il y a ${minutes} min`
  const hours = Math.round(minutes / 60)
  if (hours < 24) return `il y a ${hours} h`
  return `il y a ${Math.round(hours / 24)} j`
}

export function initials(name = '') {
  return name
    .split(/\s+/)
    .filter(Boolean)
    .slice(0, 2)
    .map((part) => part[0].toUpperCase())
    .join('') || '?'
}

export function isSupport(user) {
  return user?.role === 'AGENT' || user?.role === 'ADMIN'
}

export const NOTIFICATION_META = {
  TICKET_CREATED: { icon: '✦', tone: 'indigo', label: 'Nouveau ticket' },
  TICKET_ASSIGNED: { icon: '◉', tone: 'cyan', label: 'Assignation' },
  TICKET_STATUS: { icon: '●', tone: 'amber', label: 'Statut' },
}
export function notifMeta(type) {
  return NOTIFICATION_META[type] || { icon: '🔔', tone: 'slate', label: 'Notification' }
}
