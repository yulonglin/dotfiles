import { expect, test } from 'claude-code/testing'
import type { Engine } from 'claude-code/testing'

const REPLY = [
  '**Short answer: yes.** Plain words with `code` after.',
  '',
  '- ✅ **Done** in a [link](https://example.com) item',
  '  - nested **deep** item',
  '1. ordered with no bold',
  '',
  '> **Decision:** a quote',
  '',
  '| a | b |',
  '|---|---|',
  '| **cell** | x |',
  '',
  '```py',
  'x = "**not bold**"',
  '',
  'y = 2',
  '```',
  '',
  'A plain paragraph.',
].join('\n')

const mount = ($: Engine, text: string, surface = 'terminal') =>
  $.ui.mount({
    plugin: 'bold-color',
    surface,
    component: 'AssistantMessage',
    props: { text, isFirstOfReply: true },
  } as never)

test('bold in prose, lists and quotes is drawn in the bold colour', async $ => {
  const ui = await mount($, REPLY)
  const bold = await ui.findAll({ type: 'Text' })
  const coloured = bold.filter(t => t.props.color === 'claude').map(t => t.text)

  expect(coloured).toEqual(['Short answer: yes.', 'Done', 'deep', 'Decision:'])
  expect((await ui.find({ type: 'Link' }))?.props.href).toBe('https://example.com')
  const code = bold.find(t => t.text === 'code')
  expect(code?.props.color).toBe('permission')
  await ui.unmount()
})

test('tables, fences and plain paragraphs stay with the engine renderer', async $ => {
  const ui = await mount($, REPLY)
  const md = (await ui.findAll({ type: 'Markdown' })).map(m => m.text)

  expect(md).toHaveLength(1)
  expect(md[0]).toContain('| **cell** | x |')
  expect(md[0]).toContain('x = "**not bold**"\n\ny = 2')
  expect(md[0]).toContain('A plain paragraph.')
  await ui.unmount()
})

test('a reply with no bold, or bold only in code, is left to the engine', async $ => {
  for (const text of ['no bold here', 'only `**code**` and\n```\n**fence**\n```']) {
    const ui = await mount($, text)
    expect(await ui.find({ type: 'Text', text: /fence|code/ })).toBeUndefined()
    await ui.unmount()
  }
})

test('desktop is left alone', async $ => {
  const ui = await mount($, '**bold**', 'desktop')
  const coloured = (await ui.findAll({ type: 'Text' })).filter(t => t.props.color === 'claude')
  expect(coloured).toHaveLength(0)
  await ui.unmount()
})

test('switched off in the config menu, it draws nothing of its own', { options: { enabled: false } }, async $ => {
  const ui = await mount($, '**bold** text')
  const coloured = (await ui.findAll({ type: 'Text' })).filter(t => t.props.color === 'claude')
  expect(coloured).toHaveLength(0)
  await ui.unmount()
})

test('italics are coloured, also in a block with no bold, but snake_case is not italic', async $ => {
  const ui = await mount($, 'An *aside* and _another_ in my_var_name text.')
  const italic = (await ui.findAll({ type: 'Text' })).filter(t => t.props.color === 'merged').map(t => t.text)
  expect(italic).toEqual(['aside', 'another'])
  expect(await ui.find({ type: 'Text', text: 'my_var_name' })).toBeDefined()
  await ui.unmount()
})

test('with italics switched off, an italic-only block is left to the engine', { options: { italics: false } }, async $ => {
  const ui = await mount($, 'An *aside* only.')
  const italic = (await ui.findAll({ type: 'Text' })).filter(t => t.props.color === 'merged')
  expect(italic).toHaveLength(0)
  await ui.unmount()
})

test('a path with # links to the whole path', async $ => {
  const ui = await mount($, '**Open** `/tmp/Q#1.md`')
  expect((await ui.find({ type: 'Link' }))?.props.href).toBe('file:///tmp/Q%231.md')
  await ui.unmount()
})
