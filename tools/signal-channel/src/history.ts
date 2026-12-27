/**
 * In-memory message history and the read scope that follows the last sender.
 *
 * signal-cli keeps no history, so the channel buffers what it delivered and
 * what Claude sent, per allowlisted chat. Nothing is written to disk; a restart
 * empties it. Older messages come from Signal Desktop's database (desktop.ts).
 *
 * Scope: a paired contact's text is untrusted input in a session that can read
 * the owner's other chats. After a contact's message is delivered, every
 * history read is limited to that contact's chat, until the owner writes in
 * Note to Self or ORIGIN_TTL_MS passes. The MCP protocol does not say which
 * channel message caused a tool call, so "the most recent delivered message"
 * is the best proxy the server has.
 */

export type Line = { ts: number; who: string; text: string; attachments: number }

export const ORIGIN_TTL_MS = 30 * 60 * 1000
const PER_CHAT = 300

export class History {
  private chats = new Map<string, Line[]>()
  private origin: { chatId: string; kind: 'note_to_self' | 'direct'; at: number } | null = null

  add(chatId: string, line: Line): void {
    let arr = this.chats.get(chatId)
    if (!arr) this.chats.set(chatId, (arr = []))
    arr.push(line)
    if (arr.length > PER_CHAT) arr.splice(0, arr.length - PER_CHAT)
  }

  read(chatId: string, limit: number): Line[] {
    const arr = this.chats.get(chatId) ?? []
    return arr.slice(-limit)
  }

  chatIds(): string[] {
    return [...this.chats.keys()]
  }

  noteDelivered(chatId: string, kind: 'note_to_self' | 'direct', at = Date.now()): void {
    this.origin = { chatId, kind, at }
  }

  /**
   * The chat that history reads are confined to, or null when unrestricted
   * (no channel message yet, the owner spoke last, or the contact's turn expired).
   */
  confinedTo(now = Date.now()): string | null {
    const o = this.origin
    if (!o || o.kind === 'note_to_self') return null
    if (now - o.at > ORIGIN_TTL_MS) return null
    return o.chatId
  }

  /** Throws when the read reaches past the chat the last contact message came from. */
  assertReadable(chatId: string | null, now = Date.now()): void {
    const c = this.confinedTo(now)
    if (c == null) return
    if (chatId !== c) {
      throw new Error(
        `history is confined to chat ${c}: the most recent channel message came from that paired contact. ` +
          'Reads of other chats open again once the owner writes in Note to Self, or after 30 minutes.',
      )
    }
  }
}

export function render(chatLabel: string, lines: Line[]): string {
  const out = [`=== ${chatLabel} ===`]
  let lastDay = ''
  for (const l of lines) {
    const d = new Date(l.ts)
    const day = d.toDateString()
    if (day !== lastDay) {
      out.push(`-- ${day} --`)
      lastDay = day
    }
    // A message with newlines would forge extra rows; flatten it.
    const text = l.text.replace(/[\r\n]+/g, ' ⏎ ')
    const att = l.attachments ? ` [${l.attachments} attachment${l.attachments > 1 ? 's' : ''}]` : ''
    out.push(`[${d.toTimeString().slice(0, 5)}] (ts ${l.ts}) ${l.who}: ${text}${att}`)
  }
  return out.join('\n')
}
