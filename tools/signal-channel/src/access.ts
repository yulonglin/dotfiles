/**
 * Who may reach Claude through the channel.
 *
 * - The owner, writing in Note to Self, always (handled by the caller).
 * - Contacts in `allowFrom`, keyed by ACI.
 * - Nobody else. A stranger's text is dropped silently: this account is the
 *   owner's personal number, so it never auto-replies with a pairing code.
 *
 * Pairing runs the other way round from the Telegram plugin: the owner mints a
 * code in a terminal (`signal-channel pair`), hands it to the contact out of
 * band, and the contact sends it as a message. The first sender of a live code
 * is paired. Codes are 8 characters from a 31-letter alphabet (~39 bits), live
 * for an hour by default, and are single-use.
 */

import { randomBytes } from 'crypto'
import { mkdirSync, readFileSync, renameSync, writeFileSync } from 'fs'
import { dirname } from 'path'

export type Contact = { uuid: string; number?: string | null; name?: string | null; pairedAt: string }
export type PendingCode = { createdAt: number; expiresAt: number; label?: string }
export type Access = {
  allowFrom: Contact[]
  pending: Record<string, PendingCode>
}

// No 0/O/1/I/L: codes get read aloud and retyped on phones.
const ALPHABET = 'ABCDEFGHJKMNPQRSTUVWXYZ23456789'

export function emptyAccess(): Access {
  return { allowFrom: [], pending: {} }
}

export function readAccess(file: string): Access {
  let raw: string
  try {
    raw = readFileSync(file, 'utf8')
  } catch (err) {
    if ((err as NodeJS.ErrnoException).code === 'ENOENT') return emptyAccess()
    throw err
  }
  try {
    const p = JSON.parse(raw) as Partial<Access>
    return {
      allowFrom: Array.isArray(p.allowFrom) ? p.allowFrom.filter(c => c && typeof c.uuid === 'string') : [],
      pending: p.pending && typeof p.pending === 'object' ? p.pending : {},
    }
  } catch {
    // Fail closed: a corrupt file admits nobody, and is kept for inspection.
    try { renameSync(file, `${file}.corrupt-${Date.now()}`) } catch {}
    return emptyAccess()
  }
}

export function writeAccess(file: string, a: Access): void {
  mkdirSync(dirname(file), { recursive: true, mode: 0o700 })
  const tmp = `${file}.tmp-${process.pid}`
  writeFileSync(tmp, JSON.stringify(a, null, 2) + '\n', { mode: 0o600 })
  renameSync(tmp, file)
}

export function mintCode(): string {
  const bytes = randomBytes(8)
  let s = ''
  for (const b of bytes) s += ALPHABET[b % ALPHABET.length]
  return s
}

/** Accept "pair ABCD-EFGH", "abcd efgh", "ABCDEFGH". */
export function normaliseCode(text: string): string | null {
  const t = text.trim().replace(/^pair\s+/i, '').replace(/[\s-]/g, '').toUpperCase()
  return /^[A-Z0-9]{8}$/.test(t) ? t : null
}

export function pruneExpired(a: Access, now = Date.now()): boolean {
  let changed = false
  for (const [code, p] of Object.entries(a.pending)) {
    if (!p || typeof p.expiresAt !== 'number' || p.expiresAt < now) {
      delete a.pending[code]
      changed = true
    }
  }
  return changed
}

export function isAllowed(a: Access, uuid: string): boolean {
  return a.allowFrom.some(c => c.uuid === uuid)
}

export type GateResult =
  | { action: 'deliver' }
  | { action: 'drop' }
  | { action: 'paired'; contact: Contact }

/** Gate a direct (1:1) message from someone other than the owner. Mutates and saves on pairing. */
export function gateDirect(
  file: string,
  msg: { senderUuid: string; senderNumber: string | null; senderName: string | null; text: string },
  now = Date.now(),
): GateResult {
  const a = readAccess(file)
  const pruned = pruneExpired(a, now)
  if (isAllowed(a, msg.senderUuid)) {
    if (pruned) writeAccess(file, a)
    return { action: 'deliver' }
  }
  const code = normaliseCode(msg.text)
  if (code && a.pending[code]) {
    delete a.pending[code]
    const contact: Contact = {
      uuid: msg.senderUuid,
      number: msg.senderNumber,
      name: msg.senderName,
      pairedAt: new Date(now).toISOString(),
    }
    a.allowFrom.push(contact)
    writeAccess(file, a)
    return { action: 'paired', contact }
  }
  if (pruned) writeAccess(file, a)
  return { action: 'drop' }
}
