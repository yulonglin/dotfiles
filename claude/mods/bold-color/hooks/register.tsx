import type { Register, RenderChildren } from 'claude-code'

import { hasEmphasis, inline, needsWholeMessage, split } from './parse'
import type { Group, Inline, Row } from './parse'

// Claude Code's own orange accent: a theme key, so it follows the light and dark
// themes (Yulong, 2026-12-05). Ghostty's `bold-color` in config/ghostty.conf is the
// fixed-hex equivalent, #ff9e64.
const BOLD_COLOR = 'claude'
// Claude Code draws inline code in this theme colour; matched so redrawn rows look native.
const CODE_COLOR = 'permission'
// Italics in Claude Code's purple accent: unlike `suggestion`, which equals the code
// colour in every built-in theme, it differs from code, quote grey and bold orange.
const ITALIC_COLOR = 'merged'
// Past this many redrawn rows in one block, the engine draws it natively (see parse()).
const MAX_STYLED_ROWS = 100

// Set by `register` from the config menu (userConfig `italics`); a change there reloads the module.
let italics = true

// Parses keyed by reply text: a block re-runs on scroll and resize, and its text
// does not change, so a re-run skips the parse. Bounded so a long session stays small.
const parsed = new Map<string, Group[] | null>()

function parse(text: string): Group[] | null {
  let groups = parsed.get(text)
  if (groups === undefined) {
    groups = hasEmphasis(text, italics) && !needsWholeMessage(text) ? split(text, italics) : null
    // A very long block goes back to the engine: redrawn rows cost ~70 µs each to check,
    // so the cap bounds one block at a few ms while ordinary replies keep their colour.
    const styledRows = groups?.reduce((n, g) => n + (g.kind === 'styled' ? g.rows.length : 0), 0) ?? 0
    if (styledRows === 0 || styledRows > MAX_STYLED_ROWS) {
      groups = null
    }
    if (parsed.size >= 256) {
      parsed.delete(parsed.keys().next().value as string)
    }
    parsed.set(text, groups)
  }
  return groups
}

export const register: Register = (on, options) => {
  // The off switch: a row in the config menu (userConfig `enabled`); a change reloads this module.
  if (options.enabled === false) {
    return
  }
  italics = options.italics !== false
  parsed.clear()

  // A literal matcher, so the engine itself skips every block with no bold or italic
  // marker (and every other surface) without calling into the mod. It is BOLD|ITALIC
  // from parse.ts; with italics off, an italic-only block enters and returns at once.
  on(
    'ui.render',
    {
      component: 'AssistantMessage',
      surface: 'terminal',
      props: {
        text: /\*\*[^*\n]+?\*\*|(^|[^\w])__[^_\n]+?__(?!\w)|(^|[^*\w])\*(?![\s*])[^*\n]+?\*(?!\*)|(^|[^\w])_(?![\s_])[^_\n]+?_(?!\w)/,
      },
    },
    ($, e, next) => {
    // Summaries keep their mark.
    const groups = e.props.isSummary ? null : parse(e.props.text)
    if (!groups) {
      return next(e)
    }

    const { Box, Text, Link, Markdown } = $.ui.resolve(e)

    const runs = (nodes: Inline[], k: string): RenderChildren[] =>
      nodes.map((n, i) => {
        const key = `${k}.${i}`
        switch (n.t) {
          case 'text':
            return n.v
          case 'code': {
            const code = (
              <Text key={key} color={CODE_COLOR}>
                {n.v}
              </Text>
            )
            // An absolute path in backticks stays clickable, as the engine links it.
            return /^\/\S+$/.test(n.v) ? (
              <Link key={key} href={`file://${n.v.split('/').map(encodeURIComponent).join('/')}`}>
                {code}
              </Link>
            ) : (
              code
            )
          }
          case 'bold':
            return (
              <Text key={key} bold color={BOLD_COLOR}>
                {runs(n.c, key)}
              </Text>
            )
          case 'italic':
            return (
              <Text key={key} italic {...(italics ? { color: ITALIC_COLOR } : {})}>
                {runs(n.c, key)}
              </Text>
            )
          case 'strike':
            return (
              <Text key={key} strikethrough>
                {runs(n.c, key)}
              </Text>
            )
          case 'link':
            // A bare URL is its own text: childless, so a terminal without OSC 8
            // prints it once rather than text-then-URL.
            if (n.c.length === 1 && n.c[0]?.t === 'text' && n.c[0].v === n.href) {
              return <Link key={key} href={n.href} />
            }
            return (
              <Link key={key} href={n.href}>
                {runs(n.c, key)}
              </Link>
            )
        }
      })

    const marker = (row: Row): string => {
      switch (row.marker?.kind) {
        case 'bullet':
          return '- '
        case 'ordered':
          return `${row.marker.n} `
        case 'quote':
          return '▎ '
        default:
          return ''
      }
    }

    // Few elements per row: the engine checks every element of the tree, and that check,
    // not the parse, is most of the cost on a long reply.
    const row = (r: Row, k: string) => {
      if (!r.marker && r.depth === 0) {
        return <Text key={k}>{runs(inline(r.text), k)}</Text>
      }
      return (
        <Box key={k} flexDirection="row" marginLeft={r.depth * 2}>
          <Text dimColor={r.marker?.kind === 'quote'}>{marker(r)}</Text>
          <Text italic={r.marker?.kind === 'quote'}>{runs(inline(r.text), k)}</Text>
        </Box>
      )
    }

    // An own tree replaces the whole row, so redraw the engine's gutter: the reply's
    // opening `⏺` on its first block, two columns of indent on every block.
    return (
      <Box flexDirection="row">
        <Box width={2} flexShrink={0}>
          <Text color="text">{e.props.isFirstOfReply ? '⏺' : ' '}</Text>
        </Box>
        <Box flexDirection="column" flexShrink={1}>
          {groups.map((g, gi) => (
            <Box key={`g${gi}`} flexDirection="column" marginTop={gi === 0 ? 0 : 1}>
              {g.kind === 'markdown' ? <Markdown text={g.text} /> : g.rows.map((r, ri) => row(r, `g${gi}.${ri}`))}
            </Box>
          ))}
        </Box>
      </Box>
    )
},
  )
}
