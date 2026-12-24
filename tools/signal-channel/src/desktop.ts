/**
 * Read-only access to Signal Desktop's message history.
 *
 * Signal Desktop keeps its history in an SQLCipher database. The database key
 * sits in config.json as `encryptedKey`, wrapped with Electron safeStorage,
 * whose password is the "Signal Safe Storage" item in the login Keychain. On
 * macOS, safeStorage is Chromium's OSCrypt: AES-128-CBC, key = PBKDF2-SHA1(
 * password, "saltysalt", 1003 rounds, 16 bytes), IV = 16 spaces, "v10" prefix.
 *
 * The unwrapped key lives only in this process's memory. It goes to the
 * `sqlcipher` CLI on stdin, never in argv (visible to `ps`) and never on disk.
 */

import { spawnSync } from 'child_process'
import { createDecipheriv, pbkdf2Sync } from 'crypto'
import { existsSync, readFileSync } from 'fs'
import { homedir } from 'os'
import { join } from 'path'

export const DESKTOP_DIR = process.env.SIGNAL_DESKTOP_DIR ?? join(homedir(), 'Library', 'Application Support', 'Signal')
const SQLCIPHER = process.env.SQLCIPHER_BIN ?? '/opt/homebrew/bin/sqlcipher'

export function unwrapSafeStorage(encryptedHex: string, password: string): string {
  const buf = Buffer.from(encryptedHex, 'hex')
  if (buf.subarray(0, 3).toString('latin1') !== 'v10') {
    throw new Error('encryptedKey has no v10 prefix; this Signal Desktop key format is not supported')
  }
  const key = pbkdf2Sync(password, 'saltysalt', 1003, 16, 'sha1')
  const iv = Buffer.alloc(16, 0x20)
  const d = createDecipheriv('aes-128-cbc', key, iv)
  return Buffer.concat([d.update(buf.subarray(3)), d.final()]).toString('utf8')
}

/** SQL string literal. The CLI has no bound parameters, so every value goes through here. */
export function lit(s: string): string {
  if (s.includes('\0')) throw new Error('NUL in query value')
  return `'${s.replace(/'/g, "''")}'`
}

export function likeLit(s: string): string {
  return lit(`%${s.replace(/[\\%_]/g, c => `\\${c}`)}%`) + ` ESCAPE '\\'`
}

export type DesktopConversation = {
  id: string
  type: string
  name: string | null
  e164: string | null
  serviceId: string | null
  activeAt: number | null
}

export type DesktopMessage = {
  sentAt: number
  outgoing: boolean
  body: string | null
  sender: string | null
  hasAttachments: boolean
  conversationId: string
}

export class SignalDesktop {
  private dbKey: string | null = null

  constructor(
    private dir = DESKTOP_DIR,
    private keychain: () => string = defaultKeychain,
  ) {}

  private key(): string {
    if (this.dbKey) return this.dbKey
    const cfgPath = join(this.dir, 'config.json')
    if (!existsSync(cfgPath)) throw new Error(`Signal Desktop config not found at ${cfgPath}`)
    const cfg = JSON.parse(readFileSync(cfgPath, 'utf8')) as { key?: string; encryptedKey?: string }
    const k = cfg.encryptedKey ? unwrapSafeStorage(cfg.encryptedKey, this.keychain()) : cfg.key
    if (!k || !/^[0-9a-f]{64}$/i.test(k)) throw new Error('Signal Desktop database key has an unexpected format')
    this.dbKey = k
    return k
  }

  query<T = Record<string, unknown>>(sql: string): T[] {
    const db = join(this.dir, 'sql', 'db.sqlite')
    if (!existsSync(db)) throw new Error(`Signal Desktop database not found at ${db}`)
    const input = `PRAGMA key = "x'${this.key()}'";\n.mode json\n${sql.trim().replace(/;?$/, ';')}\n`
    const res = spawnSync(SQLCIPHER, ['-readonly', '-batch', db], { input, encoding: 'utf8', maxBuffer: 64 * 1024 * 1024 })
    if (res.error) throw new Error(`cannot run ${SQLCIPHER}: ${res.error.message}`)
    if (res.status !== 0) throw new Error(`sqlcipher failed: ${(res.stderr || '').trim().slice(0, 300)}`)
    // `PRAGMA key` prints "ok" on its own line in SQLCipher 4; drop everything before the JSON.
    const out = res.stdout
    const start = out.indexOf('[')
    if (start < 0) return []
    return JSON.parse(out.slice(start)) as T[]
  }

  conversations(opts: { query?: string; limit: number; onlyId?: string; onlyServiceId?: string }): DesktopConversation[] {
    const where = ['1=1']
    if (opts.query) {
      const q = likeLit(opts.query)
      where.push(`(name LIKE ${q} OR profileFullName LIKE ${q} OR profileName LIKE ${q} OR e164 LIKE ${q})`)
    }
    if (opts.onlyId) where.push(`id = ${lit(opts.onlyId)}`)
    if (opts.onlyServiceId) where.push(`serviceId = ${lit(opts.onlyServiceId)}`)
    const rows = this.query<any>(`
      SELECT id, type, COALESCE(name, profileFullName, profileName) AS name, e164, serviceId, active_at AS activeAt
      FROM conversations WHERE ${where.join(' AND ')}
      ORDER BY active_at IS NULL, active_at DESC LIMIT ${Math.trunc(opts.limit)}`)
    return rows
  }

  messages(opts: { conversationId?: string; query?: string; limit: number; beforeMs?: number }): DesktopMessage[] {
    const where = ['1=1']
    if (opts.conversationId) where.push(`m.conversationId = ${lit(opts.conversationId)}`)
    if (opts.query) where.push(`m.body LIKE ${likeLit(opts.query)}`)
    if (opts.beforeMs) where.push(`m.sent_at < ${Math.trunc(opts.beforeMs)}`)
    const rows = this.query<any>(`
      SELECT m.sent_at AS sentAt, m.type AS type, m.body AS body, m.hasAttachments AS hasAttachments,
             m.conversationId AS conversationId,
             COALESCE(c.name, c.profileFullName, c.profileName, c.e164, m.sourceServiceId) AS sender
      FROM messages m LEFT JOIN conversations c ON c.serviceId = m.sourceServiceId
      WHERE ${where.join(' AND ')} AND m.type IN ('incoming', 'outgoing')
      ORDER BY m.sent_at DESC LIMIT ${Math.trunc(opts.limit)}`)
    return rows
      .map(r => ({
        sentAt: Number(r.sentAt),
        outgoing: r.type === 'outgoing',
        body: r.body ?? null,
        sender: r.type === 'outgoing' ? 'me' : (r.sender ?? null),
        hasAttachments: !!r.hasAttachments,
        conversationId: String(r.conversationId),
      }))
      .reverse()
  }
}

function defaultKeychain(): string {
  // macOS asks the owner once whether `security` may read this item.
  const res = spawnSync('security', ['find-generic-password', '-w', '-s', 'Signal Safe Storage'], { encoding: 'utf8' })
  if (res.status !== 0) {
    throw new Error(`cannot read "Signal Safe Storage" from the Keychain: ${(res.stderr || '').trim()}`)
  }
  return res.stdout.trim()
}
