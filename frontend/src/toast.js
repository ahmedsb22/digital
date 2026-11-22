export function notify(message, type = 'success') {
  window.dispatchEvent(new CustomEvent('smartdesk:toast', { detail: { message, type } }))
}
