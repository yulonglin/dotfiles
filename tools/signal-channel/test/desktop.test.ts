/**
 * Builds a small SQLCipher database with Signal Desktop's column names, wraps
 * its key the way Electron safeStorage does, and reads it back through
 * SignalDesktop and the real `sqlcipher` CLI.
 */
import { beforeAll, describe, expect, test } from 'bun:test'
import { spawnSync } from 'child_process'
import { createCipheriv, pbkdf2Sync, randomBytes } from 'crypto'
import { existsSync, mkdirSync, mkdtempSync, writeFileSync } from 'fs'
import { tmpdir } from 'os'
import { join } from 'path'

import { SignalDesktop } from '../src/desktop'

const SQLCIPHER = '/opt/homebrew/bin/sqlcipher'
const FRIEND_ACI = '22222222-2222-4222-8222-222222222222'
const dir = mkdtempSync(join(tmpdir(), 'sig-desk-'))
const password = 'keychain-pw'
const dbKey = randomBytes(32).toString('hex')

beforeAll(() => {
  if (!existsSync(SQLCIPHER)) return
  const c = createCipheriv('aes-128-cbc', pbkdf2Sync(password, 'saltysalt', 1003, 16, 'sha1'), Buffer.alloc(16, 0x20))
  const wrapped = Buffer.concat([Buffer.from('v10'), c.update(dbKey, 'utf8'), c.final()]).toString('hex')
  writeFileSync(join(dir, 'config.json'), JSON.stringify({ encryptedKey: wrapped }))
  mkdirSync(join(dir, 'sql'))
  const sql = `PRAGMA key = "x'${dbKey}'";
CREATE TABLE conversations (id TEXT PRIMARY KEY, type TEXT, name TEXT, profileName TEXT, profileFullName TEXT, e164 TEXT, serviceId TEXT, active_at INTEGER);
CREATE TABLE messages (id TEXT PRIMARY KEY, conversationId TEXT, sent_at INTEGER, type TEXT, body TEXT, hasAttachments INTEGER, sourceServiceId TEXT);
INSERT INTO conversations VALUES ('c-friend','private','Friend',NULL,NULL,'+15550000002','${FRIEND_ACI}',300);
INSERT INTO conversations VALUES ('c-other','private',NULL,'O''Brien',NULL,'+15550000003','33333333-3333-4333-8333-333333333333',200);
INSERT INTO messages VALUES ('m1','c-friend',100,'incoming','dinner at 7?',0,'${FRIEND_ACI}');
INSERT INTO messages VALUES ('m2','c-friend',110,'outgoing','yes, 50% sure',1,NULL);
INSERT INTO messages VALUES ('m3','c-other',120,'incoming','line one
line two',0,'33333333-3333-4333-8333-333333333333');
INSERT INTO messages VALUES ('m4','c-other',130,'keychange',NULL,0,NULL);
`
  const r = spawnSync(SQLCIPHER, [join(dir, 'sql', 'db.sqlite')], { input: sql, encoding: 'utf8' })
  if (r.status !== 0) throw new Error(r.stderr)
})

describe.skipIf(!existsSync(SQLCIPHER))('SignalDesktop on a real SQLCipher database', () => {
  const d = () => new SignalDesktop(dir, () => password)

  test('lists conversations by recency and filters by name', () => {
    expect(d().conversations({ limit: 10 }).map(c => c.id)).toEqual(['c-friend', 'c-other'])
    expect(d().conversations({ limit: 10, query: "o'bri" }).map(c => c.id)).toEqual(['c-other'])
    expect(d().conversations({ limit: 10, onlyServiceId: FRIEND_ACI }).map(c => c.name)).toEqual(['Friend'])
  })

  test('reads one chat oldest first, names senders, skips system rows', () => {
    const rows = d().messages({ conversationId: 'c-friend', limit: 10 })
    expect(rows.map(r => [r.sender, r.body])).toEqual([
      ['Friend', 'dinner at 7?'],
      ['me', 'yes, 50% sure'],
    ])
    expect(d().messages({ conversationId: 'c-other', limit: 10 }).length).toBe(1)
  })

  test('search treats % and quotes as text', () => {
    expect(d().messages({ query: '50%', limit: 10 }).map(r => r.body)).toEqual(['yes, 50% sure'])
    expect(d().messages({ query: "'; DROP TABLE messages; --", limit: 10 })).toEqual([])
    expect(d().messages({ query: 'line', limit: 10 }).length).toBe(1)
  })

  test('a wrong Keychain password fails loudly', () => {
    expect(() => new SignalDesktop(dir, () => 'nope').conversations({ limit: 1 })).toThrow()
  })
})
