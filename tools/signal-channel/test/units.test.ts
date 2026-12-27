import { describe, expect, test } from 'bun:test'
import { createCipheriv, pbkdf2Sync } from 'crypto'
import { mkdtempSync, readdirSync, writeFileSync } from 'fs'
import { tmpdir } from 'os'
import { join } from 'path'

import { gateDirect, mintCode, normaliseCode, readAccess, writeAccess } from '../src/access'
import { likeLit, lit, unwrapSafeStorage } from '../src/desktop'
import { classify, envelopeOf } from '../src/envelope'
import { History, ORIGIN_TTL_MS } from '../src/history'
import { parseRecipient } from '../src/recipient'

const OWNER = '+15550000001'
const OWNER_ACI = '11111111-1111-4111-8111-111111111111'
const FRIEND = '+15550000002'
const FRIEND_ACI = '22222222-2222-4222-8222-222222222222'
const self = { number: OWNER, uuid: OWNER_ACI }

const sync = (dest: Record<string, unknown>, extra: Record<string, unknown> = {}) => ({
  source: OWNER, sourceNumber: OWNER, sourceUuid: OWNER_ACI, sourceDevice: 1, timestamp: 1700000000000,
  syncMessage: { sentMessage: { timestamp: 1700000000000, message: 'hello', ...dest, ...extra } },
})
const data = (from: { number: string | null; uuid: string | null }, extra: Record<string, unknown> = {}) => ({
  source: from.number, sourceNumber: from.number, sourceUuid: from.uuid, sourceName: 'Friend', sourceDevice: 1,
  timestamp: 1700000000001, dataMessage: { timestamp: 1700000000001, message: 'hi Claude', ...extra },
})

describe('classify', () => {
  test('Note to Self from the phone is delivered as the owner', () => {
    const m = classify(sync({ destination: OWNER, destinationNumber: OWNER, destinationUuid: OWNER_ACI }), self)
    expect(m?.kind).toBe('note_to_self')
    expect(m?.chatId).toBe('self')
    expect(m?.text).toBe('hello')
  })

  test('Note to Self is recognised by number alone and by ACI alone', () => {
    expect(classify(sync({ destinationNumber: OWNER }), { number: OWNER })?.kind).toBe('note_to_self')
    expect(classify(sync({ destinationUuid: OWNER_ACI }), { number: OWNER })?.kind).toBe('note_to_self')
  })

  test("the owner's own DM to someone else is never a prompt (the leak every surveyed port had)", () => {
    expect(classify(sync({ destination: FRIEND, destinationNumber: FRIEND, destinationUuid: FRIEND_ACI }), self)).toBeNull()
    expect(classify(sync({ destinationUuid: FRIEND_ACI }), self)).toBeNull()
    expect(classify(sync({}), self)).toBeNull()
  })

  test("the owner's group sends are dropped even with a self destination", () => {
    expect(classify(sync({ destinationNumber: OWNER }, { groupInfo: { groupId: 'g==' } }), self)).toBeNull()
  })

  test('a sync message claiming another source is dropped', () => {
    const env = { ...sync({ destinationNumber: FRIEND }), source: FRIEND, sourceNumber: FRIEND, sourceUuid: FRIEND_ACI }
    expect(classify(env, self)).toBeNull()
  })

  test("a contact's DM is keyed on their ACI", () => {
    const m = classify(data({ number: FRIEND, uuid: FRIEND_ACI }), self)
    expect(m?.kind).toBe('direct')
    expect(m?.chatId).toBe(FRIEND_ACI)
    expect(m?.senderNumber).toBe(FRIEND)
  })

  test('a DM with no ACI is dropped', () => {
    expect(classify(data({ number: FRIEND, uuid: null }), self)).toBeNull()
  })

  test('a normal message from our own account (another device, notify-self) is dropped', () => {
    expect(classify(data({ number: OWNER, uuid: OWNER_ACI }), self)).toBeNull()
  })

  test('group messages are tagged as group', () => {
    const m = classify(data({ number: FRIEND, uuid: FRIEND_ACI }, { groupInfo: { groupId: 'abc==' } }), self)
    expect(m?.kind).toBe('group')
    expect(m?.chatId).toBe('group:abc==')
  })

  test('reactions, receipts and empty messages are dropped', () => {
    expect(classify(data({ number: FRIEND, uuid: FRIEND_ACI }, { reaction: { emoji: '👍' } }), self)).toBeNull()
    expect(classify(data({ number: FRIEND, uuid: FRIEND_ACI }, { message: '  ' }), self)).toBeNull()
    expect(classify({ source: FRIEND, sourceUuid: FRIEND_ACI, receiptMessage: { isDelivery: true } }, self)).toBeNull()
  })

  test('an attachment-only message is kept', () => {
    const m = classify(
      data({ number: FRIEND, uuid: FRIEND_ACI }, { message: null, attachments: [{ id: 'a1.jpg', contentType: 'image/jpeg' }] }),
      self,
    )
    expect(m?.attachments).toEqual([{ id: 'a1.jpg', contentType: 'image/jpeg', filename: null, size: null }])
  })

  test('both daemon notification shapes unwrap', () => {
    const env = { source: FRIEND }
    expect(envelopeOf({ envelope: env })).toBe(env)
    expect(envelopeOf({ subscription: 0, result: { envelope: env } })).toBe(env)
    expect(envelopeOf({})).toBeNull()
  })
})

describe('access', () => {
  const fresh = () => join(mkdtempSync(join(tmpdir(), 'sig-acc-')), 'access.json')
  const msg = (text: string) => ({ senderUuid: FRIEND_ACI, senderNumber: FRIEND, senderName: 'Friend', text })

  test('a stranger is dropped and nothing is written', () => {
    const f = fresh()
    expect(gateDirect(f, msg('hello?')).action).toBe('drop')
    expect(readdirSync(join(f, '..'))).toEqual([])
  })

  test('a minted code pairs its first sender once, in any common spelling', () => {
    const f = fresh()
    const code = mintCode()
    const now = Date.now()
    writeAccess(f, { allowFrom: [], pending: { [code]: { createdAt: now, expiresAt: now + 60000 } } })
    const spelled = `pair ${code.slice(0, 4).toLowerCase()}-${code.slice(4)}`
    const r = gateDirect(f, msg(spelled), now)
    expect(r.action).toBe('paired')
    expect(readAccess(f).pending).toEqual({})
    expect(gateDirect(f, msg('now I am in'), now).action).toBe('deliver')
    const other = { ...msg(code), senderUuid: '33333333-3333-4333-8333-333333333333' }
    expect(gateDirect(f, other, now).action).toBe('drop')
  })

  test('an expired code pairs nobody and is pruned', () => {
    const f = fresh()
    const code = mintCode()
    writeAccess(f, { allowFrom: [], pending: { [code]: { createdAt: 0, expiresAt: 1000 } } })
    expect(gateDirect(f, msg(code), 5000).action).toBe('drop')
    expect(readAccess(f).pending).toEqual({})
  })

  test('a corrupt access file admits nobody and is moved aside', () => {
    const f = fresh()
    writeFileSync(f, '{not json')
    expect(readAccess(f).allowFrom).toEqual([])
    expect(readdirSync(join(f, '..')).some(n => n.startsWith('access.json.corrupt-'))).toBe(true)
  })

  test('codes are 8 characters without look-alikes', () => {
    for (let i = 0; i < 200; i++) expect(mintCode()).toMatch(/^[A-HJKMNP-Z2-9]{8}$/)
    expect(normaliseCode('hello there')).toBeNull()
  })
})

describe('history scope', () => {
  test('a contact message confines reads to that chat; the owner reopens them', () => {
    const h = new History()
    expect(h.confinedTo()).toBeNull()
    h.noteDelivered(FRIEND_ACI, 'direct', 1000)
    expect(h.confinedTo(2000)).toBe(FRIEND_ACI)
    expect(() => h.assertReadable('self', 2000)).toThrow(/confined/)
    expect(() => h.assertReadable(null, 2000)).toThrow(/confined/)
    h.assertReadable(FRIEND_ACI, 2000)
    h.noteDelivered('self', 'note_to_self', 3000)
    h.assertReadable('self', 4000)
  })

  test('confinement lapses after the TTL', () => {
    const h = new History()
    h.noteDelivered(FRIEND_ACI, 'direct', 0)
    expect(h.confinedTo(ORIGIN_TTL_MS + 1)).toBeNull()
  })
})

describe('recipients', () => {
  test('ACI, number and username parse; junk is refused', () => {
    expect(parseRecipient(FRIEND_ACI.toUpperCase())).toEqual({ recipient: [FRIEND_ACI] })
    expect(parseRecipient(FRIEND)).toEqual({ recipient: [FRIEND] })
    expect(parseRecipient('@alice.42')).toEqual({ username: ['alice.42'] })
    expect(() => parseRecipient('alice')).toThrow()
    expect(() => parseRecipient('+1; rm -rf /')).toThrow()
  })
})

describe('Signal Desktop key and SQL quoting', () => {
  test('safeStorage v10 unwrap matches Chromium OSCrypt on macOS', () => {
    const password = 'keychain-password'
    const dbKey = 'ab'.repeat(32)
    const c = createCipheriv('aes-128-cbc', pbkdf2Sync(password, 'saltysalt', 1003, 16, 'sha1'), Buffer.alloc(16, 0x20))
    const wrapped = Buffer.concat([Buffer.from('v10'), c.update(dbKey, 'utf8'), c.final()]).toString('hex')
    expect(unwrapSafeStorage(wrapped, password)).toBe(dbKey)
    expect(() => unwrapSafeStorage(wrapped, 'wrong')).toThrow()
  })

  test('literals cannot break out of their quotes', () => {
    expect(lit("O'Brien")).toBe("'O''Brien'")
    expect(likeLit('50%_off')).toBe("'%50\\%\\_off%' ESCAPE '\\'")
    expect(() => lit('a\0b')).toThrow()
  })
})
