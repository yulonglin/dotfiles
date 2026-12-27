export type Target = { noteToSelf: true } | { recipient: string[] } | { username: string[] }

const ACI = /^[0-9a-f]{8}-[0-9a-f]{4}-[0-9a-f]{4}-[0-9a-f]{4}-[0-9a-f]{12}$/i

/** Resolve a send_message recipient: an ACI, a +E164 number, or a Signal username (name.01). */
export function parseRecipient(r: string): Target {
  const s = r.trim()
  if (ACI.test(s)) return { recipient: [s.toLowerCase()] }
  if (/^\+[1-9]\d{6,14}$/.test(s)) return { recipient: [s] }
  const u = s.replace(/^u:/, '').replace(/^@/, '')
  if (/^[a-z_][a-z0-9_]{2,31}\.\d{2,10}$/i.test(u)) return { username: [u] }
  throw new Error(`recipient must be an ACI, a +E164 number or a username like name.01, got: ${r}`)
}

export function targetFor(chatId: string): Target {
  return chatId === 'self' ? { noteToSelf: true } : { recipient: [chatId] }
}
