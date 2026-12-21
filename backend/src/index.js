import { cfg, status } from './config.js';
import { migrate, pool } from './db.js';
import { ensureAdmin } from './auth.js';
import { loadSecret } from './messages.js';
import { seed } from './seed.js';
import { indexProducts, refreshTerms } from './search.js';
import { startScheduler } from './agents.js';
import { createApp } from './app.js';
import { existsSync } from 'node:fs';
import { execFileSync } from 'node:child_process';

// The website lives in ../frontend. If the host did not build it, build it now (no packages needed), so the site is never missing.
const front = new URL('../../frontend/', import.meta.url);
if (!existsSync(new URL('dist/index.html', front))) {
  try { execFileSync(process.execPath, ['build.js'], { cwd: front, stdio: 'inherit' }); } catch (e) { console.error('[site] could not build the website:', e.message); }
}

await migrate(); await loadSecret(); await seed(); await ensureAdmin(); await indexProducts(); await refreshTerms();
const s = status();
console.log(`[setup] AI: ${s.ai || 'off (templates only)'} | web search: ${s.web ? 'on' : 'off'} | email: ${s.email ? 'on' : 'off'} | card payments: ${s.stripe ? (s.stripeWebhook ? 'on' : 'on, webhook missing') : 'off'}`);
if (cfg.runScheduler) startScheduler();
const server = createApp().listen(cfg.port, () => console.log(`CardioAI Search API on :${cfg.port}, public address ${cfg.appUrl}`));
process.on('SIGTERM', () => server.close(() => pool.end().then(() => process.exit(0))));
