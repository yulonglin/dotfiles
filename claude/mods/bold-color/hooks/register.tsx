import type { Register, RenderChildren } from 'claude-code'

import { hasBold, inline, needsWholeMessage, split } from './parse'
import type { Inline, Row } from './parse'

// Claude Code's own orange accent: a theme key, so it follows the light and dark
// themes (Yulong, 2026-12-05). Ghostty's `bold-color` in config/ghostty.conf is the
// fixed-hex equivalent, #ff9e64.
const BOLD_COLOR = 'claude'
// Claude Code draws inline code in this theme colour; matched so redrawn rows look native.
const CODE_COLOR = 'permission'

export const register: Register = (on, options) => {
  // The off switch: a row in the config menu (userConfig `enabled`); a change reloads this module.
  if (options.enabled === false) {
    return
  }

  on('ui.render', { component: 'AssistantMessage' }, ($, e, next) => {
    // Desktop and mobile style replies through themes; summaries keep their mark.
    if (e.surface !== 'terminal' || e.props.isSummary || !hasBold(e.props.text) || needsWholeMessage(e.props.text)) {
      return next(e)
    }

    const groups = split(e.props.text)
    if (!groups.some(g => g.kind === 'styled')) {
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
              <Text key={key} italic>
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

    const row = (r: Row, k: string) => (
      <Box key={k} flexDirection="row" marginLeft={r.depth * 2}>
        {r.marker ? <Text dimColor={r.marker.kind === 'quote'}>{marker(r)}</Text> : null}
        <Box flexShrink={1}>
          <Text italic={r.marker?.kind === 'quote'}>{runs(inline(r.text), k)}</Text>
        </Box>
      </Box>
    )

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
  })
}
