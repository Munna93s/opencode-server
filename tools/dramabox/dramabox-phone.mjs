#!/usr/bin/env node
// dramabox-phone.mjs — Dramabox episode downloader (phone/PC, residential IP)
// Install:  npm i @zhadev/dramabox
// Usage:    node dramabox-phone.mjs <bookId> [fromEp] [toEp] [outDir]
// Example:  node dramabox-phone.mjs 42000021499 1 10 /sdcard/Download/Dramabox
//
// Personal offline viewing only. VIP/locked episodes are skipped.

import { DramaboxWrapper, DramaboxScraper, Downloader } from '@zhadev/dramabox';
import { mkdirSync, existsSync, statSync } from 'node:fs';
import { join } from 'node:path';

const bookId = process.argv[2] || '42000021499';
const from = Number(process.argv[3] || 1);
const to = Number(process.argv[4] || from);
const outDir = process.argv[5] || '.';
const lang = process.env.LANG_CODE || 'en';

mkdirSync(outDir, { recursive: true });

const api = new DramaboxWrapper({ language: lang });
const web = new DramaboxScraper({ language: lang });

async function getMp4(ep) {
  // 1) mobile API (best quality / freshest)
  try {
    const r = await api.getStreamUrl(bookId, ep);
    const u = r?.data?.chapter?.video?.mp4;
    if (r?.success && u) return u;
  } catch { /* try next */ }
  // 2) web scraper fallback
  try {
    const r = await web.stream(bookId, ep, lang);
    const u = r?.data?.mp4 || r?.data?.video?.mp4;
    if (r?.success && u) return u;
  } catch { /* give up on this ep */ }
  return null;
}

let ok = 0, fail = 0;
for (let ep = from; ep <= to; ep++) {
  const dest = join(outDir, `EP${String(ep).padStart(3, '0')}.mp4`);
  if (existsSync(dest) && statSync(dest).size > 0) {
    console.log(`EP${ep}: already exists, skip`);
    ok++;
    continue;
  }
  const url = await getMp4(ep);
  if (!url) {
    console.log(`EP${ep}: no stream (locked/VIP, or network blocked)`);
    fail++;
    continue;
  }
  console.log(`EP${ep}: downloading…`);
  try {
    const dl = new Downloader({ url, dest });
    await dl.download({
      onProgress: ({ received, total }) => {
        if (total) {
          process.stdout.write(`\r  EP${ep}  ${(received / 1048576).toFixed(1)} / ${(total / 1048576).toFixed(1)} MB   `);
        }
      },
    });
    process.stdout.write('\n');
    ok++;
  } catch (e) {
    console.log(`\nEP${ep}: download failed — ${e.message}`);
    fail++;
  }
}
console.log(`\nDone. ok=${ok}  fail=${fail}  ->  ${outDir}`);
