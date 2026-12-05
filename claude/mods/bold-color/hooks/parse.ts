// Pure markdown splitting for the bold-color mod: no engine calls, so tests can drive it directly.

export type Inline =
  | { t: 'text'; v: string }
  | { t: 'code'; v: string }
  | { t: 'bold'; c: Inline[] }
  | { t: 'italic'; c: Inline[] }
  | { t: 'strike'; c: Inline[] }
  | { t: 'link'; href: string; c: Inline[] }

export type Row = {
  /** Spaces of list nesting, already divided down to levels. */
  depth: number
  /** What precedes the text: a list marker, a quote bar, or nothing. */
  marker: { kind: 'bullet' } | { kind: 'ordered'; n: string } | { kind: 'quote' } | null
  text: string
}

export type Group = { kind: 'markdown'; text: string } | { kind: 'styled'; rows: Row[] }

const FENCE = /^\s*(```|~~~)/
const TABLE = /^\s*\|/
const HEADING = /^\s{0,3}#{1,6}\s/
const LIST = /^(\s*)([-*+]|\d{1,9}[.)])\s+(.*)$/
const QUOTE = /^\s{0,3}>\s?(.*)$/

/** True when the text holds a `**` or `__` bold span outside code. */
export function hasBold(text: string): boolean {
  const withoutCode = text.replace(/(```|~~~)[\s\S]*?(\1|$)/g, '').replace(/`[^`\n]*`/g, '')
  return /\*\*[^*\n]+?\*\*|(^|[^\w])__[^_\n]+?__(?!\w)/.test(withoutCode)
}

/**
 * Splits a reply into blank-line-separated chunks. A chunk that holds bold and is
 * prose, a list or a quote becomes `styled`; every other chunk (fences, tables,
 * headings, text with no bold) stays markdown for the engine to draw, and
 * neighbouring markdown chunks merge so the engine keeps its own spacing.
 */
export function split(text: string): Group[] {
  const chunks: string[][] = []
  let current: string[] = []
  let inFence = false

  for (const line of text.split('\n')) {
    if (FENCE.test(line)) {
      inFence = !inFence
      current.push(line)
      continue
    }
    if (!inFence && line.trim() === '') {
      if (current.length > 0) {
        chunks.push(current)
      }
      current = []
      continue
    }
    current.push(line)
  }
  if (current.length > 0) {
    chunks.push(current)
  }

  const groups: Group[] = []
  for (const chunk of chunks) {
    const body = chunk.join('\n')
    const isPlain = chunk.some(l => FENCE.test(l) || TABLE.test(l) || HEADING.test(l)) || !hasBold(body)
    const last = groups[groups.length - 1]

    if (isPlain) {
      if (last?.kind === 'markdown') {
        last.text += `\n\n${body}`
      } else {
        groups.push({ kind: 'markdown', text: body })
      }
    } else {
      groups.push({ kind: 'styled', rows: toRows(chunk) })
    }
  }

  return groups
}

const prev = (rows: Row[]): Row | undefined => rows[rows.length - 1]

function toRows(lines: string[]): Row[] {
  const rows: Row[] = []

  for (const line of lines) {
    const list = LIST.exec(line)
    const quote = QUOTE.exec(line)

    if (list) {
      const [, indent = '', mark = '', rest = ''] = list
      rows.push({
        depth: Math.floor(indent.replace(/\t/g, '  ').length / 2),
        marker: /\d/.test(mark) ? { kind: 'ordered', n: mark } : { kind: 'bullet' },
        text: rest,
      })
    } else if (quote) {
      rows.push({ depth: 0, marker: { kind: 'quote' }, text: quote[1] ?? '' })
    } else if (prev(rows) && !/ {2}$|\\$/.test(prev(rows)!.text)) {
      // A continuation line joins the row above, as markdown joins soft breaks.
      const last = prev(rows)!
      last.text = `${last.text} ${line.trim()}`
    } else {
      rows.push({ depth: 0, marker: null, text: line.trim() })
    }
  }

  return rows
}

/** Parses one row's inline markdown into nested runs. */
export function inline(s: string): Inline[] {
  const out: Inline[] = []
  let plain = ''
  let i = 0

  const flush = () => {
    if (plain) {
      out.push({ t: 'text', v: plain })
      plain = ''
    }
  }

  while (i < s.length) {
    const rest = s.slice(i)
    let m: RegExpExecArray | null

    if ((m = /^`([^`]+)`/.exec(rest))) {
      flush()
      out.push({ t: 'code', v: m[1] ?? '' })
    } else if ((m = /^\*\*(.+?)\*\*/.exec(rest)) || (m = /^__(.+?)__(?!\w)/.exec(rest))) {
      flush()
      out.push({ t: 'bold', c: inline(m[1] ?? '') })
    } else if ((m = /^~~(.+?)~~/.exec(rest))) {
      flush()
      out.push({ t: 'strike', c: inline(m[1] ?? '') })
    } else if ((i === 0 || /\s|\(/.test(s[i - 1] ?? ' ')) && (m = /^https?:\/\/[^\s<>()]*[^\s<>().,;:!?'"]/.exec(rest))) {
      // A bare URL stays clickable, as the engine's renderer makes it.
      flush()
      out.push({ t: 'link', href: m[0], c: [{ t: 'text', v: m[0] }] })
    } else if ((m = /^\[([^\]]+)\]\(([^)\s]+)\)/.exec(rest))) {
      flush()
      out.push({ t: 'link', href: m[2] ?? '', c: inline(m[1] ?? '') })
    } else if (
      (m = /^\*(?!\s)([^*]+?)\*(?!\*)/.exec(rest)) ||
      ((i === 0 || /\W/.test(s[i - 1] ?? ' ')) && (m = /^_(?!\s)([^_]+?)_(?!\w)/.exec(rest)))
    ) {
      flush()
      out.push({ t: 'italic', c: inline(m[1] ?? '') })
    } else {
      plain += s[i] ?? ''
      i += 1
      continue
    }
    i += m[0].length
  }
  flush()

  return out
}
