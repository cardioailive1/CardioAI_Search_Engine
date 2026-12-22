// Search engine optimisation. The site is drawn in the browser, so the server writes each public page's title,
// description, share preview, structured data and readable text into the HTML before sending it.
import { readFileSync } from 'node:fs';
import express from 'express';
import { cfg } from './config.js';
import { q, one } from './db.js';

const SITE = 'CardioAI Search';
const HOME = 'Search every CardioAI product: ECG risk, claims risk, wearable monitoring and more. Heart matters.';
const esc = (s) => String(s ?? '').replace(/[&<>"']/g, (c) => ({ '&': '&amp;', '<': '&lt;', '>': '&gt;', '"': '&quot;', "'": '&#39;' })[c]);
const json = (o) => JSON.stringify(o).replace(/</g, '\\u003c'); // cannot close the script tag early
const short = (s, n = 160) => { const t = String(s || '').replace(/\s+/g, ' ').trim(); return t.length <= n ? t : `${t.slice(0, n - 1).replace(/\s+\S*$/, '')}…`; };
const org = () => ({ '@type': 'Organization', '@id': `${cfg.appUrl}/#org`, name: 'CardioAI', url: cfg.appUrl, logo: `${cfg.appUrl}/logo.svg`, slogan: 'Heart matters' });
const crumbs = (name, path) => ({ '@type': 'BreadcrumbList', itemListElement: [['Home', '/'], [name, path]].map(([n, p], i) => ({ '@type': 'ListItem', position: i + 1, name: n, item: cfg.appUrl + p })) });
const links = (ps) => `<ul>${ps.map((p) => `<li><a href="/p/${esc(p.slug)}">${esc(p.name)}</a>: ${esc(p.tagline)}</li>`).join('')}</ul>`;
const products = () => q('SELECT slug,name,tagline FROM products WHERE active ORDER BY sort, id');

/** What a given address should tell a search engine. */
export async function page(path) {
  const [, a = '', b = '', extra] = path.split('/');
  if (!a) {
    const ps = await products();
    return { status: 200, path: '/', title: 'CardioAI: AI tools for heart health | CardioAI Search', description: HOME,
      data: [org(), { '@type': 'WebSite', name: SITE, url: cfg.appUrl, publisher: { '@id': `${cfg.appUrl}/#org` }, potentialAction: { '@type': 'SearchAction', target: { '@type': 'EntryPoint', urlTemplate: `${cfg.appUrl}/search?q={search_term_string}` }, 'query-input': 'required name=search_term_string' } }],
      body: `<h1>Find the CardioAI product for the job</h1><p>${esc(HOME)}</p>${links(ps)}` };
  }
  if (a === 'p' && b && !extra) {
    const p = await one('SELECT slug,name,tagline,description,features FROM products WHERE slug=$1 AND active', [b]);
    if (p) return { status: 200, path: `/p/${p.slug}`, title: `${p.name} | ${SITE}`, description: short(`${p.tagline}. ${p.description}`),
      data: [org(), { '@type': 'SoftwareApplication', name: p.name, description: p.description, applicationCategory: 'HealthApplication', operatingSystem: 'Web', url: `${cfg.appUrl}/p/${p.slug}`, publisher: { '@id': `${cfg.appUrl}/#org` } }, crumbs(p.name, `/p/${p.slug}`)],
      body: `<h1>${esc(p.name)}</h1><p>${esc(p.tagline)}</p><p>${esc(p.description)}</p><ul>${(p.features || []).map((f) => `<li>${esc(f)}</li>`).join('')}</ul><p><a href="/">All CardioAI products</a></p>` };
  }
  if (a === 'a' && /^\d{1,9}$/.test(b) && !extra) {
    const c = await one("SELECT id,title,body,created_at FROM content WHERE id=$1 AND status='published'", [Number(b)]);
    if (c) return { status: 200, path: `/a/${c.id}`, title: `${c.title} | ${SITE}`, description: short(c.body.replace(/[#*_>`]/g, '')), type: 'article',
      data: [org(), { '@type': 'Article', headline: c.title, datePublished: new Date(c.created_at).toISOString(), author: { '@id': `${cfg.appUrl}/#org` }, publisher: { '@id': `${cfg.appUrl}/#org` }, mainEntityOfPage: `${cfg.appUrl}/a/${c.id}` }, crumbs(c.title, `/a/${c.id}`)],
      body: `<article><h1>${esc(c.title)}</h1>${c.body.split(/\n{2,}/).map((x) => `<p>${esc(x.replace(/^#+\s*/, ''))}</p>`).join('')}</article>` };
  }
  // Working pages: usable, but kept out of search results.
  const hidden = ['search', 'quote', 'pay', 'unsubscribe', 'login', 'app'].includes(a);
  return { status: hidden ? 200 : 404, path: null, title: hidden ? SITE : `Page not found | ${SITE}`, description: HOME, data: [], body: '' };
}

export function html(template, m) {
  const url = m.path ? cfg.appUrl + m.path : '';
  const head = [
    m.path ? `<link rel="canonical" href="${esc(url)}">` : '<meta name="robots" content="noindex">',
    ...(m.path ? Object.entries({ 'og:site_name': SITE, 'og:type': m.type || 'website', 'og:title': m.title, 'og:description': m.description, 'og:url': url, 'og:image': `${cfg.appUrl}/og.png`, 'og:image:width': '1200', 'og:image:height': '630' })
      .map(([k, v]) => `<meta property="${k}" content="${esc(v)}">`) : []),
    ...(m.path ? ['<meta name="twitter:card" content="summary_large_image">'] : []),
    cfg.googleVerification ? `<meta name="google-site-verification" content="${esc(cfg.googleVerification)}">` : '',
    m.data.length ? `<script type="application/ld+json">${json({ '@context': 'https://schema.org', '@graph': m.data })}</script>` : '',
  ].filter(Boolean).join('\n');
  // Replacement functions, so that "$" in product or article text is never read as a pattern.
  return template
    .replace(/<title>[^<]*<\/title>/, () => `<title>${esc(m.title)}</title>`)
    .replace(/<meta name="description" content="[^"]*">/, () => `<meta name="description" content="${esc(m.description)}">`)
    .replace('</head>', () => `${head}\n</head>`)
    .replace('<div id="root"></div>', () => `<div id="root">${m.body ? `<main class="seo">${m.body}</main>` : ''}</div>`);
}

export function mountSeo(app, dist) {
  const template = readFileSync(`${dist}/index.html`, 'utf8');
  app.get('/robots.txt', (req, res) => res.type('text/plain').send(`User-agent: *\nDisallow: /app\nDisallow: /api/\nAllow: /api/public/\n\nSitemap: ${cfg.appUrl}/sitemap.xml\n`));
  app.get('/sitemap.xml', async (req, res, next) => {
    try {
      const urls = [['/'], ...(await products()).map((p) => [`/p/${p.slug}`]), ...(await q("SELECT id,created_at FROM content WHERE status='published' ORDER BY id")).map((c) => [`/a/${c.id}`, new Date(c.created_at).toISOString().slice(0, 10)])];
      res.type('application/xml').send(`<?xml version="1.0" encoding="UTF-8"?>\n<urlset xmlns="http://www.sitemaps.org/schemas/sitemap/0.9">\n${urls.map(([u, d]) => `<url><loc>${esc(cfg.appUrl + u)}</loc>${d ? `<lastmod>${d}</lastmod>` : ''}</url>`).join('\n')}\n</urlset>\n`);
    } catch (e) { next(e); }
  });
  app.get('/index.html', (req, res) => res.redirect(301, '/'));
  app.use(express.static(dist, { index: false }));
  app.get('*', async (req, res) => {
    try { const m = await page(req.path); if (!m.path) res.set('X-Robots-Tag', 'noindex'); res.status(m.status).type('html').send(html(template, m)); }
    catch (e) { console.error('[seo]', e.message); res.type('html').send(template); }
  });
}
