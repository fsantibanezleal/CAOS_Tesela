/** Every formula of the repository wiki parses (ADR-0056); their written form is held by `scripts/check_wiki_math.py`. */
import { readFileSync, readdirSync } from 'node:fs'
import { join, relative, resolve } from 'node:path'
import katex from 'katex'
import { describe, expect, it } from 'vitest'

const ROOT = resolve(__dirname, '../../..')
const DOCS = join(ROOT, 'docs')

function pages(folder: string): string[] {
  return readdirSync(folder, { withFileTypes: true }).flatMap((entry) =>
    entry.isDirectory() ? pages(join(folder, entry.name)) : entry.name.endsWith('.md') ? [join(folder, entry.name)] : [],
  )
}

function formulas(text: string): { tex: string; display: boolean }[] {
  const display: string[] = []
  const prose = text.replace(/\r\n/g, '\n').replace(/^([ \t>]*)(`{3,}|~{3,})([^\n]*)\n([\s\S]*?)^[ \t>]*\2[ \t]*$/gm, (_all, _indent, _fence, info, body) => {
    if (info.trim() === 'math') display.push(body.replace(/^[ \t]*(?:>[ \t]?)+/gm, ''))
    return ''
  })
  const inline = [...prose.matchAll(/\$`([^`\n]+)`\$/g)].map((m) => m[1])
  return [...display.map((tex) => ({ tex, display: true })), ...inline.map((tex) => ({ tex, display: false }))]
}

const WRITTEN = [...pages(DOCS), join(ROOT, 'README.md')]
  .map((path) => ({ page: relative(ROOT, path).replaceAll('\\', '/'), found: formulas(readFileSync(path, 'utf-8')) }))
  .filter(({ found }) => found.length > 0)

describe('the mathematics of the wiki', () => {
  it('is written on the pages of the methods', () => {
    expect(WRITTEN.filter(({ page }) => page.startsWith('docs/methodologies/')).length).toBeGreaterThan(0)
  })

  it.each(WRITTEN)('parses on $page', ({ found }) => {
    const broken = found.flatMap(({ tex, display }) => {
      try {
        katex.renderToString(tex, { displayMode: display, throwOnError: true, strict: 'ignore' })
        return []
      } catch (error) {
        return [`${tex.trim().slice(0, 80)}: ${(error as Error).message}`]
      }
    })
    expect(broken).toEqual([])
  })
})
