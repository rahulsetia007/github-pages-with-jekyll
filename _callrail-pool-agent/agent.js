#!/usr/bin/env node
// CallRail website-pool agent.
// Reads CallRail App Alerts (browser login), finds "pool too small" alerts for
// the in-scope trackers in config.json, and (only with --apply) raises pool_size
// on those trackers through the CallRail API. Nothing else is ever changed.
//
// Env: CALLRAIL_EMAIL, CALLRAIL_PASSWORD, optional CALLRAIL_TOTP_SECRET (base32).
// The CallRail API key is injected by the environment's network proxy.
//
// Usage: node agent.js [--apply] [--only TRK...] [--since-hours 24] [--out DIR]

const { chromium } = require('playwright');
const { execFileSync } = require('child_process');
const crypto = require('crypto');
const fs = require('fs');
const path = require('path');

const args = process.argv.slice(2);
const APPLY = args.includes('--apply');
const ONLY = args.includes('--only') ? args[args.indexOf('--only') + 1] : null;
const SINCE_HOURS = args.includes('--since-hours') ? Number(args[args.indexOf('--since-hours') + 1]) : 24;
const OUT = args.includes('--out') ? args[args.indexOf('--out') + 1] : path.join(__dirname, 'out');
const cfg = JSON.parse(fs.readFileSync(path.join(__dirname, 'config.json'), 'utf8'));
fs.mkdirSync(OUT, { recursive: true });


function totp(secret) {
  const alphabet = 'ABCDEFGHIJKLMNOPQRSTUVWXYZ234567';
  let bits = '';
  for (const c of secret.replace(/[\s=]/g, '').toUpperCase()) bits += alphabet.indexOf(c).toString(2).padStart(5, '0');
  const key = Buffer.from(bits.match(/.{8}/g).map(b => parseInt(b, 2)));
  const counter = Buffer.alloc(8);
  counter.writeBigUInt64BE(BigInt(Math.floor(Date.now() / 30000)));
  const h = crypto.createHmac('sha1', key).update(counter).digest();
  const o = h[h.length - 1] & 0xf;
  return String((h.readUInt32BE(o) & 0x7fffffff) % 1e6).padStart(6, '0');
}

// CallRail API through curl (curl honours the proxy that injects the API key).
function api(method, urlPath, body) {
  const a = ['-s', '-X', method, '-H', 'Content-Type: application/json', '-w', '\n%{http_code}'];
  if (body) a.push('-d', JSON.stringify(body));
  a.push(`https://api.callrail.com/v3/a/${cfg.account_id}/${urlPath}`);
  const res = execFileSync('curl', a, { encoding: 'utf8' });
  const i = res.lastIndexOf('\n');
  const code = Number(res.slice(i + 1));
  let json = null; try { json = JSON.parse(res.slice(0, i)); } catch {}
  return { code, json };
}

async function login(page) {
  const target = `https://app.callrail.com/settings/a/${cfg.agency_numeric_id}/account/app-alerts`;
  await page.goto(target, { waitUntil: 'networkidle', timeout: 90000 });
  if (page.url().includes('/authenticate')) {
    if (!process.env.CALLRAIL_EMAIL || !process.env.CALLRAIL_PASSWORD) throw new Error('CALLRAIL_EMAIL / CALLRAIL_PASSWORD are not set');
    await page.fill('input[name=username]', process.env.CALLRAIL_EMAIL);
    await page.fill('input[name=password]', process.env.CALLRAIL_PASSWORD);
    await page.click('button[type=submit]');
    await page.waitForTimeout(5000);
    const code = await page.$('input[name=confirmation_code], input[autocomplete=one-time-code], input[name=code]');
    if (code) {
      if (!process.env.CALLRAIL_TOTP_SECRET) throw new Error('CallRail asked for a 2FA code and CALLRAIL_TOTP_SECRET is not set');
      await code.fill(totp(process.env.CALLRAIL_TOTP_SECRET));
      await page.click('button[type=submit]');
      await page.waitForTimeout(5000);
    }
    await page.waitForLoadState('networkidle', { timeout: 90000 });
    if (page.url().includes('/authenticate')) throw new Error('CallRail login failed (still on the sign-in page)');
    if (!page.url().includes('app-alerts')) await page.goto(target, { waitUntil: 'networkidle', timeout: 90000 });
  }
}

(async () => {
  const result = { ran_at: new Date().toISOString(), mode: APPLY ? 'apply' : 'dry-run', alerts_seen: 0, pool_alerts: [], changes: [], skipped: [], errors: [] };
  const browser = await chromium.launch();
  try {
    const page = await browser.newPage();
    const jsonResponses = [];
    page.on('response', async r => {
      const ct = r.headers()['content-type'] || '';
      if (ct.includes('json') && r.url().includes('callrail.com')) {
        try { jsonResponses.push({ url: r.url(), body: await r.json() }); } catch {}
      }
    });
    // In-scope pools are looked up live each run, so new pools of sheet companies are covered.
    const live = api('GET', 'trackers.json?per_page=250&type=session&status=active');
    if (live.code !== 200) throw new Error(`Could not list CallRail trackers (HTTP ${live.code})`);
    cfg.trackers = live.json.trackers
      .filter(t => Object.prototype.hasOwnProperty.call(cfg.companies, t.company.name))
      .map(t => ({ sheet_account: cfg.companies[t.company.name], company_id: t.company.id, company_name: t.company.name, tracker_id: t.id, tracker_name: t.name.replace(/\u200b/g, '').trim() }));
    result.pools_in_scope = cfg.trackers.length;
    await login(page);
    await page.waitForTimeout(4000);
    const pageText = await page.evaluate(() => document.body.innerText);
    fs.writeFileSync(path.join(OUT, 'app_alerts_page.txt'), pageText);
    fs.writeFileSync(path.join(OUT, 'app_alerts_json.json'), JSON.stringify(jsonResponses, null, 2));

    // The App Alerts list comes from /app-notices.json. "risky_swap" is CallRail's
    // "Numbers in <pool> for your company <company> are swapping too fast" alert.
    const notices = jsonResponses.filter(r => r.url.includes('/app-notices.json') && Array.isArray(r.body)).flatMap(r => r.body);
    if (!notices.length) throw new Error('Could not read the App Alerts list (app-notices.json not loaded)');
    const since = Date.now() - SINCE_HOURS * 3600 * 1000;
    const swaps = notices.filter(n => n.name === 'risky_swap');
    result.alerts_seen = notices.length;
    const norm = s => String(s || '').replace(/​/g, '').replace(/\s+/g, ' ').trim().toLowerCase();

    const targets = new Map();
    for (const n of swaps) {
      const company = n.meta && n.meta.company_name, poolName = n.meta && n.meta.tracker_name;
      const recent = new Date(n.created_at).getTime() >= since;
      const inScope = cfg.trackers.filter(x => norm(x.company_name) === norm(company));
      const match = inScope.filter(x => norm(x.tracker_name) === norm(poolName));
      const entry = { created_at: n.created_at, company, pool: poolName, text: `Numbers in ${poolName} for your company ${company} are swapping too fast.` };
      if (!inScope.length) continue;                       // company not in the sheet: ignore silently
      if (!recent) { result.skipped.push({ ...entry, reason: `alert older than ${SINCE_HOURS}h (already handled or stale)` }); continue; }
      if (match.length !== 1) { result.skipped.push({ ...entry, reason: 'could not match the alert to exactly one in-scope pool; not changed' }); continue; }
      result.pool_alerts.push({ ...entry, tracker_id: match[0].tracker_id });
      if (!ONLY || match[0].tracker_id === ONLY) targets.set(match[0].tracker_id, { ...match[0], alert: entry });
    }

    for (const tr of targets.values()) {
      const cur = api('GET', `trackers/${tr.tracker_id}.json`);
      if (cur.code !== 200) { result.errors.push({ tracker: tr, error: `GET tracker HTTP ${cur.code}` }); continue; }
      if (cur.json.type !== 'session' || cur.json.status !== 'active') { result.skipped.push({ tracker: tr, reason: 'not an active website pool' }); continue; }
      const current = cur.json.tracking_numbers.length;

      // CallRail's own recommendation, fetched with the logged-in browser session.
      let recommended = null;
      for (const u of [`/a/${cfg.agency_numeric_id}/companies/${tr.company_id}/session_trackers/${tr.tracker_id}/pool_size_recommendation.json`,
                       `/companies/${tr.company_id}/session_trackers/${tr.tracker_id}/pool_size_recommendation.json`]) {
        const rec = await page.evaluate(async url => { try { const r = await fetch(url, { headers: { Accept: 'application/json' } }); return r.ok ? await r.json() : null; } catch { return null; } }, u);
        if (rec) { const n = JSON.stringify(rec).match(/"(?:recommended_pool_size|recommended_size|recommendation|pool_size)"\s*:\s*(\d+)/); if (n) { recommended = Number(n[1]); break; } }
      }
      if (recommended !== null && recommended <= current) { result.skipped.push({ tracker: tr, current, recommended, reason: 'pool already at or above CallRail recommended size (alert already handled)' }); continue; }
      if (recommended === null && tr.alert && Date.now() - new Date(tr.alert.created_at).getTime() > 3 * 3600 * 1000) {
        result.skipped.push({ tracker: tr, current, reason: 'no CallRail recommendation and alert older than 3h (already handled by an earlier run)' }); continue;
      }
      let target = recommended && recommended > current ? recommended : current + cfg.default_increase;
      target = Math.min(target, current + cfg.max_increase_per_run, cfg.max_pool_size);
      if (target <= current) { result.skipped.push({ tracker: tr, current, reason: 'already at max size' }); continue; }

      const change = { alert: tr.alert, sheet_account: tr.sheet_account, company: tr.company_name, tracker: tr.tracker_name, tracker_id: tr.tracker_id, from: current, to: target, recommended };
      if (!APPLY) { result.changes.push({ ...change, applied: false }); continue; }
      const put = api('PUT', `trackers/${tr.tracker_id}.json`, { pool_size: target });
      if (put.code === 200) result.changes.push({ ...change, applied: true, numbers_now: (put.json.tracking_numbers || []).length });
      else result.errors.push({ ...change, error: `PUT HTTP ${put.code}: ${JSON.stringify(put.json).slice(0, 300)}` });
    }
  } catch (e) {
    result.errors.push({ error: String(e && e.message || e) });
  } finally {
    await browser.close();
    fs.writeFileSync(path.join(OUT, 'result.json'), JSON.stringify(result, null, 2));
    console.log(JSON.stringify(result, null, 2));
  }
})();
