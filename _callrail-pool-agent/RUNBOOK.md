# CallRail website-pool agent — runbook

Purpose: when a CallRail App Alert says a website (session) number pool is too
small, raise that pool's size for the Google Ads / Meta Ads clients listed in
the "Google Ads" and "Meta Ads" tabs of the account sheet. **Change nothing
else.** DM Rahul on Slack only when a pool size is actually increased.

## Requirements (environment "Agents")
- Network secret for `api.callrail.com` (CallRail API key) — already saved.
- Environment variables `CALLRAIL_EMAIL`, `CALLRAIL_PASSWORD`
  (+ `CALLRAIL_TOTP_SECRET` if the login uses an authenticator app).
- Connectors: Slack (and Google Sheets to re-check the account list).

## Each run
1. `git fetch origin claude/clever-maxwell-aqp4fe && git checkout FETCH_HEAD -- _callrail-pool-agent`
2. Dry run: `node _callrail-pool-agent/agent.js` → read `_callrail-pool-agent/out/result.json`.
3. If `changes` is empty: stop. No Slack message.
4. If `changes` is non-empty: `node _callrail-pool-agent/agent.js --apply`.
5. For every entry in `result.json` → `changes` with `applied: true`, send ONE
   Slack DM to user `U0BRA6F0AHY` listing account, tracker, old → new pool size
   and the alert text. If `errors` is non-empty after an apply, include them.
6. Never edit config.json scope, trackers, call flows, numbers, or anything else
   in CallRail. Never decrease a pool. Never exceed 50 numbers.

## Safety built into agent.js
- Dry run unless `--apply`.
- Only website pools of the CallRail companies listed in `config.json` (built from
  the account sheet); pools are looked up live each run, so new ones are covered.
- Only pools named by a current "pool too small" App Alert; ambiguous alerts are
  reported, not acted on.
- Target size = CallRail's recommendation if available, else +2; capped at
  +10 per run and 50 total. Pools already at CallRail's recommended size are
  skipped, and only alerts from the last 24h are considered, so an alert is
  never acted on twice. Without a CallRail recommendation the +2 fallback is
  used only for alerts under 3h old (the agent runs every 2 hours). The only write is `PUT trackers/{id}.json {pool_size}`.
