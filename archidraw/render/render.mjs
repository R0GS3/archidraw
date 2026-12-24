// Рендер .drawio движком самого draw.io в headless Chromium → PNG и PDF.
// Запуск: node render.mjs <папка_выхода> <масштаб> файл.drawio…
// Пути к движку и Chromium готовит setup.sh (кэш ~/.cache/archidraw).
import fs from 'node:fs';
import os from 'node:os';
import path from 'node:path';
import { pathToFileURL } from 'node:url';

const CACHE = process.env.ARCHIDRAW_CACHE || path.join(os.homedir(), '.cache', 'archidraw');
const req = (await import('node:module')).createRequire(path.join(CACHE, 'npm', 'x.js'));
const puppeteer = req('puppeteer-core');
const chromium = (await import(pathToFileURL(req.resolve('@sparticuz/chromium')).href)).default;

const [outDir, scaleArg, ...files] = process.argv.slice(2);
const only = JSON.parse(process.env.ONLY || '[]');
const stems = JSON.parse(process.env.STEMS);          // номер листа → имя файла
const links = JSON.parse(process.env.LINKS || '{}');  // номер листа → [[место, номер листа-цели]]
const scale = Number(scaleArg) || 2;
const albumName = process.env.ALBUM_NAME || 'Архитектура';   // имя общего PDF со всеми листами
const web = path.join(CACHE, 'drawio', 'src', 'main', 'webapp');
const fonts = path.join(CACHE, 'npm', 'node_modules', 'pdfjs-dist', 'standard_fonts');
const face = (f, w) => `@font-face{font-family:Helvetica;font-weight:${w};src:url("${pathToFileURL(path.join(fonts, f)).href}")}`;
const css = face('LiberationSans-Regular.ttf', 'normal') + face('LiberationSans-Bold.ttf', 'bold');

fs.mkdirSync(outDir, { recursive: true });
// места кликов храним рядом с картинками: альбом собирается и после рендера одного листа
const clicksFile = path.join(outDir, 'links.json');
const clicksAt = fs.existsSync(clicksFile) ? JSON.parse(fs.readFileSync(clicksFile, 'utf8')) : {};
const browser = await puppeteer.launch({
  args: [...(process.env.CHROME ? [] : chromium.args), '--allow-file-access-from-files'],
  executablePath: process.env.CHROME || await chromium.executablePath(),
  headless: 'shell',
});
for (const file of files) {
  const xml = fs.readFileSync(file, 'utf8');
  const names = [...xml.matchAll(/<diagram id="([^"]*)" name="([^"]*)"/g)];
  for (let i = 0; i < names.length; i++) {
    if (only.length && !only.includes(names[i][2].split(' ')[0])) continue;
    const page = await browser.newPage();
    await page.setViewport({ width: 1600, height: 1200, deviceScaleFactor: scale });
    page.on('pageerror', e => console.error('pageerror', String(e).slice(0, 200)));
    await page.goto(pathToFileURL(path.join(web, 'export3.html')).href);
    await page.addStyleTag({ content: css });
    await page.evaluate(() => Promise.all([
      document.fonts.load('12px Helvetica', 'Ая'), document.fonts.load('bold 12px Helvetica', 'Ая')]));
    await page.evaluate((x, n) => render({ xml: x, format: 'png', pageId: n, scale: 1, border: 24, w: 0, h: 0, bg: '#FFFFFF' }), xml, names[i][1]);
    await page.waitForSelector('#LoadingComplete', { timeout: 60000 });
    const b = await page.$eval('#LoadingComplete', e => JSON.parse(e.getAttribute('bounds')));
    const w = Math.ceil(b.width) + 48, h = Math.ceil(b.height) + 48;
    // Chromium рисует снимок не длиннее 8192 px: дальше он молча повторяет начало листа
    const fit = Math.min(scale, Math.floor(8192 / Math.max(w, h) * 100) / 100);
    await page.setViewport({ width: w, height: h, deviceScaleFactor: fit });
    const num = names[i][2].split(' ')[0], base = path.join(outDir, stems[num]);
    // где на листе стоят блоки с кодами: эти места станут кликабельными в общем PDF.
    // Координаты из раскладки отсчитаны от угла заголовка — находим его на странице
    const o = await page.evaluate(t => {
      const e = [...document.querySelectorAll('b')].find(x => x.textContent.replace(/\s+/g, ' ') === t);
      if (!e) return null;
      const q = e.getBoundingClientRect();
      return { x: q.x, y: q.y + q.height / 2 - 15 };
    }, stems[num]);
    if (!o) console.error('заголовок не найден, кликов не будет: ' + stems[num]);
    const hot = o ? (links[num] || []).map(([[x, y, bw, bh], to]) =>
      ({ to, x: Math.round(o.x + x), y: Math.round(h + 1 - o.y - y - bh), w: bw, h: bh })) : [];
    clicksAt[stems[num]] = hot;
    await page.screenshot({ path: base + '.png', clip: { x: 0, y: 0, width: w, height: h } });
    await page.pdf({ path: base + '.pdf', width: w + 'px', height: (h + 1) + 'px', printBackground: true, pageRanges: '1' });
    console.log(`${base}.png ${w}x${h}`);
    await page.close();
  }
}
await browser.close();

// все листы одним файлом: удобно листать и показывать
const { PDFDocument, PDFName } = req('pdf-lib');
const album = await PDFDocument.create();
album.setTitle(albumName);
for (const k of Object.keys(clicksAt)) if (!Object.values(stems).includes(k)) delete clicksAt[k];
fs.writeFileSync(clicksFile, JSON.stringify(clicksAt) + '\n');
const pages = {}, hots = [];
for (const num of Object.keys(stems).sort((a, b) => stems[a] < stems[b] ? -1 : 1)) {
  const p = path.join(outDir, stems[num]);
  if (!fs.existsSync(p + '.pdf')) continue;
  const doc = await PDFDocument.load(fs.readFileSync(p + '.pdf'));
  const [pg] = await album.copyPages(doc, [0]);
  pages[num] = album.addPage(pg);
  hots.push([pg, clicksAt[stems[num]] || []]);
}
let clicks = 0;
for (const [pg, hot] of hots) {
  const k = 0.75;                                      // px → pt
  const annots = hot.filter(a => pages[a.to] && pages[a.to] !== pg).map(a => {
    clicks++;
    return album.context.register(album.context.obj({
      Type: 'Annot', Subtype: 'Link', Border: [0, 0, 0],
      Rect: [a.x * k, a.y * k, (a.x + a.w) * k, (a.y + a.h) * k],
      Dest: [pages[a.to].ref, 'Fit'],
    }));
  });
  if (annots.length) pg.node.set(PDFName.of('Annots'), album.context.obj(annots));
}
fs.writeFileSync(path.join(outDir, '..', albumName + '.pdf'), await album.save());
console.log(`альбом: ${Object.keys(pages).length} листов, ссылок между листами ${clicks}`);
