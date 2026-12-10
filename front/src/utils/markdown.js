/** 极简安全渲染：先转义 HTML，再处理加粗、列表符号与换行。 */
export function formatText(text) {
  if (!text) return ''
  let html = String(text)
    .replace(/&/g, '&amp;')
    .replace(/</g, '&lt;')
    .replace(/>/g, '&gt;')
    .replace(/"/g, '&quot;')
    .replace(/'/g, '&#39;')
  html = html.replace(/\*\*(.+?)\*\*/g, '<strong>$1</strong>')
  html = html.replace(/^#{1,6}\s+(.+)$/gm, '<strong>$1</strong>')
  html = html.replace(/^[-*•]\s+/gm, '• ')
  html = html.replace(/\n/g, '<br>')
  return html
}

export function verdictLabel(verdict) {
  return { ELIGIBLE: '可报名', UNCERTAIN: '需确认', NOT_ELIGIBLE: '不可报名' }[verdict] || '待匹配'
}

export function verdictClass(verdict) {
  return { ELIGIBLE: 'eligible', UNCERTAIN: 'uncertain', NOT_ELIGIBLE: 'ineligible' }[verdict] || ''
}

export function reasonStatusLabel(status) {
  return { PASS: '满足', FAIL: '不满足', UNKNOWN: '需确认' }[status] || status
}
