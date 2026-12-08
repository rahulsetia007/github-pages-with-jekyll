#!/usr/bin/env node
// CallRail website-pool agent.
// Reads CallRail App Alerts (browser login), finds "pool too small" alerts for
// the in-scope trackers in config.json, and (only with --apply) raises pool_size
// on those trackers through the CallRail API. Nothing else is ever changed.
//
// Env: CALLRAIL_EMAIL, CALLRAIL_PASSWORD, optional CALLRAIL_TOTP_SECRET (base32).
// The CallRail API key is injected by the environment's network proxy.
//
// Usage: node agent.js [--apply] [--only TRK...] [--out DIR]

const { chromium } = require('playwright');
const { execFileSync } = require('child_process');
const crypto = require('crypto');
const fs = require('fs');
const path = require('path');

const args = process.argv.slice(2);
const APPLY = args.includes('--apply');
const ONLY = args.includes('--only') ? args[args.indexOf('--only') + 1] : null;
const OUT = args.includes('--out') ? args[args.indexOf('--out') + 1] : path.join(__dirname, 'out');
const cfg = JSON.parse(fs.readFileSync(path.join(__dirname, 'config.json'), 'utf8'));
fs.mkdirSync(OUT, { recursive: true });

const POOL_RE = /pool/i;
const SMALL_RE = /(too small|not enough|insufficient|more numbers|increase|add (more )?numbers|undersized|running out|exhaust|reused|recycl)/i;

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

// Flatten any JSON into "alert-like" objects: objects with some text field.
function collectAlertObjects(node, acc = []) {
  if (Array.isArray(node)) node.forEach(n => collectAlertObjects(n, acc));
  else if (node && typeof node === 'object') {
    const text = Object.values(node).filter(v => typeof v === 'string').join(' | ');
    if (POOL_RE.test(text) && SMALL_RE.test(text)) acc.push({ text, raw: node });
    Object.values(node).forEach(v => { if (v && typeof v === 'object') collectAlertObjects(v, acc); });
  }
  return acc;
}

function matchTracker(text) {
  const t = text.replace(/​/g, '');
  const byId = cfg.trackers.filter(x => t.includes(x.tracker_id));
  if (byId.length) return { trackers: byId, how: 'tracker id' };
  const byCompany = cfg.trackers.filter(x => t.toLowerCase().includes(x.company_name.toLowerCase()));
  if (!byCompany.length) return { trackers: [], how: 'no in-scope company named' };
  const companies = new Set(byCompany.map(x => x.company_id));
  const byName = byCompany.filter(x => t.toLowerCase().includes(x.tracker_name.toLowerCase()));
  if (byName.length === 1) return { trackers: byName, how: 'company + tracker name' };
  if (companies.size === 1 && byCompany.length === 1) return { trackers: byCompany, how: 'company (single pool)' };
  return { trackers: [], how: `ambiguous: ${byCompany.length} pools for this company`, candidates: byCompany.map(x => x.tracker_name) };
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
    await login(page);
    await page.waitForTimeout(4000);
    const pageText = await page.evaluate(() => document.body.innerText);
    fs.writeFileSync(path.join(OUT, 'app_alerts_page.txt'), pageText);
    fs.writeFileSync(path.join(OUT, 'app_alerts_json.json'), JSON.stringify(jsonResponses, null, 2));

    // Alerts from the app's own JSON, plus from visible text blocks as a fallback.
    let found = [];
    for (const r of jsonResponses) found.push(...collectAlertObjects(r.body));
    const blocks = await page.$$eval('*', els => els.filter(e => e.children.length < 8 && e.innerText && e.innerText.length < 600).map(e => {
      const links = [...e.querySelectorAll('a')].map(a => a.href).join(' ');
      return e.innerText + ' ' + links;
    }));
    for (const b of blocks) if (POOL_RE.test(b) && SMALL_RE.test(b)) found.push({ text: b, raw: null });
    const seen = new Set();
    found = found.filter(f => { const k = f.text.slice(0, 200); if (seen.has(k)) return false; seen.add(k); return true; });
    result.alerts_seen = found.length;

    const targets = new Map();
    for (const f of found) {
      const m = matchTracker(f.text + ' ' + JSON.stringify(f.raw || {}));
      result.pool_alerts.push({ text: f.text.slice(0, 400), matched: m.trackers.map(x => x.tracker_id), how: m.how, candidates: m.candidates });
      for (const tr of m.trackers) if (!ONLY || tr.tracker_id === ONLY) targets.set(tr.tracker_id, tr);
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
      let target = recommended && recommended > current ? recommended : current + cfg.default_increase;
      target = Math.min(target, current + cfg.max_increase_per_run, cfg.max_pool_size);
      if (target <= current) { result.skipped.push({ tracker: tr, current, reason: 'already at max size' }); continue; }

      const change = { sheet_account: tr.sheet_account, company: tr.company_name, tracker: tr.tracker_name, tracker_id: tr.tracker_id, from: current, to: target, recommended };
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
