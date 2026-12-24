/**
 * Classify a signal-cli receive envelope into something the channel may act on.
 *
 * The rule that matters most: signal-cli runs as a device LINKED to the owner's
 * main account, so every message the owner sends from the phone — to anyone —
 * arrives here as `syncMessage.sentMessage` with the owner as source. Only the
 * ones addressed to the owner's own account (Note to Self) may reach Claude.
 * Every Signal channel port surveyed on 2026-11-27 forwarded all of them.
 */

export type Self = { number: string; uuid?: string }

export type Attachment = {
  id: string
  contentType: string
  filename: string | null
  size: number | null
}

export type Inbound = {
  /** note_to_self: the owner, writing to themself. direct: a 1:1 message from someone else. group: any group message. */
  kind: 'note_to_self' | 'direct' | 'group'
  /** 'self' for Note to Self, the sender's ACI for a direct message, 'group:<id>' for a group. */
  chatId: string
  senderUuid: string | null
  senderNumber: string | null
  senderName: string | null
  text: string
  /** The message's own timestamp: Signal's message identifier, needed to react to it. */
  timestamp: number
  attachments: Attachment[]
}

type AnyObj = Record<string, any>

function isObj(v: unknown): v is AnyObj {
  return typeof v === 'object' && v !== null && !Array.isArray(v)
}

/** signal-cli wraps the envelope differently in daemon and subscribeReceive mode. */
export function envelopeOf(params: unknown): AnyObj | null {
  if (!isObj(params)) return null
  if (isObj(params.envelope)) return params.envelope
  if (isObj(params.result) && isObj(params.result.envelope)) return params.result.envelope
  return null
}

function attachmentsOf(msg: AnyObj): Attachment[] {
  const raw = Array.isArray(msg.attachments) ? msg.attachments : []
  const out: Attachment[] = []
  for (const a of raw) {
    if (!isObj(a) || typeof a.id !== 'string' || !a.id) continue
    out.push({
      id: a.id,
      contentType: typeof a.contentType === 'string' ? a.contentType : 'application/octet-stream',
      filename: typeof a.filename === 'string' ? a.filename : null,
      size: typeof a.size === 'number' ? a.size : null,
    })
  }
  return out
}

export function isFromSelf(env: AnyObj, self: Self): boolean {
  const num = env.sourceNumber ?? env.source
  if (typeof num === 'string' && num === self.number) return true
  return !!self.uuid && env.sourceUuid === self.uuid
}

export function classify(env: AnyObj | null, self: Self): Inbound | null {
  if (!env) return null
  const fromSelf = isFromSelf(env, self)

  const sent = isObj(env.syncMessage) && isObj(env.syncMessage.sentMessage) ? env.syncMessage.sentMessage : null
  if (sent) {
    // A sync message can only come from the owner's own devices; insist anyway.
    if (!fromSelf) return null
    // The owner's own sends to a group: never a prompt.
    if (isObj(sent.groupInfo) || isObj(sent.groupV2)) return null
    const destUuid = sent.destinationUuid
    const destNumber = sent.destinationNumber ?? sent.destination
    const toSelf =
      (typeof destUuid === 'string' && destUuid !== '' &&
        (destUuid === env.sourceUuid || destUuid === self.uuid)) ||
      (typeof destNumber === 'string' && destNumber === self.number)
    // THE leak fix: a DM the owner sent to someone else is dropped here.
    if (!toSelf) return null
    const text = typeof sent.message === 'string' ? sent.message : ''
    const attachments = attachmentsOf(sent)
    if (!text.trim() && attachments.length === 0) return null
    return {
      kind: 'note_to_self',
      chatId: 'self',
      senderUuid: typeof env.sourceUuid === 'string' ? env.sourceUuid : null,
      senderNumber: self.number,
      senderName: typeof env.sourceName === 'string' ? env.sourceName : null,
      text,
      timestamp: Number(sent.timestamp ?? env.timestamp ?? 0),
      attachments,
    }
  }

  const data = isObj(env.dataMessage) ? env.dataMessage : null
  if (!data) return null // receipts, typing, calls, stories, edits
  // A normal (non-sync) message from our own account comes from another of the
  // owner's devices sending with --notify-self; the owner speaks via Note to Self.
  if (fromSelf) return null
  if (isObj(data.reaction)) return null
  const text = typeof data.message === 'string' ? data.message : ''
  const attachments = attachmentsOf(data)
  if (!text.trim() && attachments.length === 0) return null
  const groupId = isObj(data.groupInfo) ? data.groupInfo.groupId : null
  const senderUuid = typeof env.sourceUuid === 'string' && env.sourceUuid ? env.sourceUuid : null
  const base = {
    senderUuid,
    senderNumber: typeof (env.sourceNumber ?? env.source) === 'string' ? (env.sourceNumber ?? env.source) : null,
    senderName: typeof env.sourceName === 'string' ? env.sourceName : null,
    text,
    timestamp: Number(data.timestamp ?? env.timestamp ?? 0),
    attachments,
  }
  if (typeof groupId === 'string' && groupId) {
    return { kind: 'group', chatId: `group:${groupId}`, ...base }
  }
  // Access is keyed on the ACI, which a contact cannot change; a number alone is not enough.
  if (!senderUuid) return null
  return { kind: 'direct', chatId: senderUuid, ...base }
}
