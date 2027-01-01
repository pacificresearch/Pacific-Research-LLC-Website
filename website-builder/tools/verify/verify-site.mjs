import { execFileSync } from 'node:child_process'
import { createReadStream } from 'node:fs'
import { mkdir, realpath, stat, writeFile } from 'node:fs/promises'
import { createServer } from 'node:http'
import { createRequire } from 'node:module'
import { extname, join, resolve, sep } from 'node:path'
import { pipeline } from 'node:stream/promises'
import { parseArgs } from 'node:util'

const root = resolve(import.meta.dirname, '../..')
const desktop = { width: 1440, height: 900 }
const viewports = [{ width: 360, height: 780 }, { width: 768, height: 1024 }, desktop]

function command(name, args, stdio = 'pipe') {
  // Windows exposes npm and pnpm as .cmd shims. Only fixed or validated args reach cmd.
  return execFileSync(name, args, {
    cwd: root, encoding: 'utf8', stdio, shell: process.platform === 'win32',
  })
}

function playwright() {
  const local = createRequire(resolve('package.json'))
  try {
    return local('playwright')
  } catch (error) {
    if (error.code !== 'MODULE_NOT_FOUND') throw error
  }
  for (const manager of ['npm', 'pnpm']) {
    try {
      const modules = command(manager, ['root', '-g']).trim()
      if (modules) return createRequire(join(modules, 'lookup.cjs'))('playwright')
    } catch {
      // A global package manager or its Playwright package may be absent.
    }
  }
  throw new Error('Playwright is required. Make playwright available from the working directory or globally.')
}

const mime = {
  '.html': 'text/html', '.css': 'text/css', '.js': 'text/javascript', '.mjs': 'text/javascript',
  '.json': 'application/json', '.wasm': 'application/wasm', '.svg': 'image/svg+xml',
  '.jpg': 'image/jpeg', '.jpeg': 'image/jpeg', '.png': 'image/png', '.webp': 'image/webp',
  '.avif': 'image/avif', '.gif': 'image/gif', '.woff2': 'font/woff2', '.woff': 'font/woff',
  '.mp4': 'video/mp4', '.webm': 'video/webm', '.glb': 'model/gltf-binary',
}

function staticServer(dist) {
  return createServer(async (req, res) => {
    try {
      const path = decodeURIComponent(new URL(req.url, 'http://localhost').pathname)
      if (/[\\:\0]/.test(path) || path.split('/').includes('..')) return res.writeHead(400).end()
      let file = join(dist, path)
      if (!(await stat(file).catch(error => {
        if (error.code !== 'ENOENT' && error.code !== 'ENOTDIR') throw error
      }))?.isFile()) {
        if (path === '/favicon.ico') return res.writeHead(204).end()
        if (extname(path) && !req.headers.accept?.includes('text/html')) return res.writeHead(404).end()
        file = join(dist, 'index.html')
      }
      file = await realpath(file)
      if (!file.startsWith(dist + sep)) return res.writeHead(403).end()
      res.setHeader('Content-Type', mime[extname(file).toLowerCase()] ?? 'application/octet-stream')
      await pipeline(createReadStream(file), res)
    } catch {
      if (!res.headersSent) res.writeHead(400)
      res.end()
    }
  })
}

// Runs in Chromium. Keep all measurement helpers inside the serialized function.
function inspect() {
  const describe = el => ({
    tag: el.localName, id: el.id, class: el.getAttribute('class'),
    'data-component': el.getAttribute('data-component'),
  })
  const offenders = []
  for (const el of document.querySelectorAll('*')) {
    const { right } = el.getBoundingClientRect()
    if (right <= innerWidth + 1) continue
    let parent = el.parentElement
    while (parent && !['hidden', 'clip'].includes(getComputedStyle(parent).overflowX)) {
      parent = parent.parentElement
    }
    if (!parent) offenders.push({ ...describe(el), right })
  }

  // Normalize CSS colors (including modern color spaces) to sRGB for WCAG.
  const ctx = document.createElement('canvas').getContext('2d', { willReadFrequently: true })
  function rgba(css) {
    ctx.clearRect(0, 0, 1, 1)
    ctx.fillStyle = css
    ctx.fillRect(0, 0, 1, 1)
    return ctx.getImageData(0, 0, 1, 1).data
  }
  function luminance(rgb) {
    const [r, g, b] = Array.from(rgb, value => {
      const c = value / 255
      return c <= 0.04045 ? c / 12.92 : ((c + 0.055) / 1.055) ** 2.4
    })
    return 0.2126 * r + 0.7152 * g + 0.0722 * b
  }
  function background(el) {
    for (let parent = el.parentElement; parent; parent = parent.parentElement) {
      const style = getComputedStyle(parent)
      if (style.backgroundImage !== 'none') return null
      const color = rgba(style.backgroundColor)
      if (color[3]) return color[3] === 255 ? color : null
    }
    return null
  }

  const sections = Array.from(document.querySelectorAll('section[data-component]'), el => ({
    ...describe(el), height: el.getBoundingClientRect().height,
  }))
  const contrast = []
  for (const el of document.querySelectorAll('section :is(h1,h2,h3,p)')) {
    const section = el.closest('section')
    const item = { ...describe(el), section: section.dataset.component, text: el.innerText.slice(0, 100) }
    const bg = section.querySelector('canvas') ? null : background(el)
    if (!bg) {
      contrast.push({ ...item, status: 'over-graphics: manual check' })
      continue
    }
    const color = getComputedStyle(el).color
    const fg = rgba(color)
    const blended = Array.from(bg, (v, i) => v + (fg[i] - v) * fg[3] / 255)
    const a = luminance(blended)
    const b = luminance(bg)
    const ratio = (Math.max(a, b) + 0.05) / (Math.min(a, b) + 0.05)
    const minimum = el.localName === 'p' ? 4.5 : 3
    contrast.push({ ...item, color, background: Array.from(bg.slice(0, 3)), ratio, minimum,
      status: ratio < minimum ? 'fail' : 'pass' })
  }
  const visibleCanvases = [...document.querySelectorAll('canvas')]
    .filter(el => el.checkVisibility({ opacityProperty: true, visibilityProperty: true })
      && el.getBoundingClientRect().width > 0 && el.getBoundingClientRect().height > 0)
    .map(describe)
  return { scrollWidth: document.documentElement.scrollWidth, innerWidth, offenders, sections, contrast, visibleCanvases }
}

async function exercise(page, url, out, row) {
  page.on('pageerror', error => row.pageErrors.push(error.stack || error.message))
  page.on('console', message => {
    if (message.type() === 'error') row.consoleErrors.push(message.text())
  })
  await page.goto(url, { waitUntil: 'load' })
  await page.evaluate(async () => {
    await document.fonts.ready
    const step = Math.floor(innerHeight * 0.75)
    for (let y = 0; ; y += step) {
      scrollTo({ top: y, behavior: 'instant' })
      await new Promise(resolve => setTimeout(resolve, 100))
      if (y + innerHeight >= document.documentElement.scrollHeight) break
    }
  })
  await page.waitForTimeout(1500)
  Object.assign(row, await page.evaluate(inspect))
  const screenshot = row.name + '.png'
  await page.screenshot({ path: join(out, screenshot), fullPage: true })
  row.screenshot = screenshot
}

async function check(browser, viewport, url, out, fallback = false) {
  const name = fallback ? 'no-webgl' : `${viewport.width}x${viewport.height}`
  const row = { name, viewport, pageErrors: [], consoleErrors: [], failures: [] }
  let timer, context
  try {
    const timeout = new Promise((_, reject) => {
      timer = setTimeout(() => reject(new Error('Page exceeded 60s')), 60_000)
    })
    const run = async () => {
      context = await browser.newContext({ viewport, deviceScaleFactor: 1 })
      context.setDefaultTimeout(60_000)
      await exercise(await context.newPage(), url, out, row)
    }
    await Promise.race([run(), timeout])
  } catch (error) {
    row.failures.push(error.message)
  } finally {
    clearTimeout(timer)
    await context?.close()
  }
  if (row.pageErrors.length) row.failures.push('page errors')
  if (row.consoleErrors.length) row.failures.push('console errors')
  if (row.sections) {
    if (!row.sections.length || row.sections.some(s => s.height <= 0)) row.failures.push('sections')
    if (fallback) {
      if (row.visibleCanvases.length) row.failures.push('visible canvas')
    } else {
      if (row.scrollWidth > row.innerWidth + 1 || row.offenders.length) row.failures.push('overflow')
      if (row.contrast.some(item => item.status === 'fail')) row.failures.push('contrast')
    }
  }
  return row
}

async function runBrowsers(chromium, url, out, rows) {
  for (const fallback of [false, true]) {
    let browser
    try {
      browser = fallback
        ? await chromium.launch({ args: ['--disable-webgl', '--disable-3d-apis'] })
        : await chromium.launch()
      for (const viewport of fallback ? [desktop] : viewports) {
        const row = await check(browser, viewport, url, out, fallback)
        if (fallback && row.sections && rows.at(-1)?.sections) {
          const components = r => r.sections.map(s => s['data-component']).sort()
          if (JSON.stringify(components(row)) !== JSON.stringify(components(rows.at(-1)))) {
            row.failures.push('section list changed')
          }
        }
        rows.push(row)
      }
    } catch (error) {
      if (!browser) throw new Error('Cannot launch Playwright Chromium. Ensure its matching browser is available. ' +
        error.message.split('\n')[0])
      throw error
    } finally {
      await browser?.close()
    }
  }
}

async function main() {
  // pnpm forwards a literal `--` (`pnpm verify -- --site=x`); drop it before strict parsing.
  const { values } = parseArgs({ args: process.argv.slice(2).filter(a => a !== '--'), options: {
    site: { type: 'string' }, 'no-build': { type: 'boolean' }, out: { type: 'string' },
  } })
  const { site } = values
  if (!site || !/^[a-z0-9-]+$/.test(site)) throw new Error('Expected --site=<name> using only [a-z0-9-].')
  const sites = join(root, 'sites')
  const dir = join(sites, site)
  if (!(await stat(dir).catch(() => null))?.isDirectory() || await realpath(dir) !== join(await realpath(sites), site)) {
    throw new Error(`Expected an existing site directory at sites/${site}.`)
  }
  const out = values.out ? resolve(values.out) : join(import.meta.dirname, 'out', site)
  await mkdir(out, { recursive: true })
  const report = { site, runs: [] }
  let server
  try {
    if (!values['no-build']) command('pnpm', ['--filter', './sites/' + site, 'build'], 'inherit')
    const dist = await realpath(join(dir, 'dist'))
    if (!(await stat(join(dist, 'index.html'))).isFile()) throw new Error('Expected dist/index.html')
    const { chromium } = playwright()
    server = staticServer(dist)
    await new Promise((resolve, reject) => {
      server.once('error', reject)
      server.listen(0, '127.0.0.1', resolve)
    })
    await runBrowsers(chromium, 'http://127.0.0.1:' + server.address().port, out, report.runs)
  } catch (error) {
    report.error = error.message
    console.error(report.error)
  } finally {
    if (server) {
      server.close()
      server.closeAllConnections()
    }
  }
  report.pass = !report.error && report.runs.length === 4 && report.runs.every(r => !r.failures.length)
  const file = join(out, 'report.json')
  await writeFile(file, JSON.stringify(report, null, 2) + '\n')
  console.log('Viewport    Result  Manual  Failures')
  for (const row of report.runs) {
    const manual = row.contrast?.filter(c => c.status.startsWith('over-graphics')).length ?? '-'
    console.log(row.name.padEnd(11), row.failures.length ? 'FAIL   ' : 'PASS   ',
      String(manual).padEnd(7), row.failures.join(', ') || '-')
  }
  console.log(report.pass ? 'PASS' : 'FAIL', file)
  if (!report.pass) process.exitCode = 1
}

main().catch(error => {
  console.error(error.message)
  process.exitCode = 1
})
