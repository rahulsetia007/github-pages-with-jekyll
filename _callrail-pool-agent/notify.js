#!/usr/bin/env node
// Sends a Slack DM to the user in config.json (slack_user_id) via chat.postMessage.
// The bot token (xoxb-) is injected by the environment's network proxy for slack.com.
// Usage: node notify.js <message-file>    (message text in Slack mrkdwn)
const { execFileSync } = require('child_process');
const fs = require('fs');
const path = require('path');

const cfg = JSON.parse(fs.readFileSync(path.join(__dirname, 'config.json'), 'utf8'));
const text = fs.readFileSync(process.argv[2], 'utf8');
const body = JSON.stringify({ channel: cfg.slack_user_id, text, unfurl_links: false });
const out = execFileSync('curl', ['-s', '-X', 'POST', 'https://slack.com/api/chat.postMessage',
  '-H', 'Content-Type: application/json; charset=utf-8', '-d', body], { encoding: 'utf8' });
const res = JSON.parse(out);
if (!res.ok) { console.error('Slack DM failed:', res.error); process.exit(1); }
console.log('Slack DM sent, ts', res.ts);
