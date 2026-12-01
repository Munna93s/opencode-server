#!/usr/bin/env node
/**
 * dramabox-dl — Dramabox link / bookId / title -> episode mp4 downloader.
 *
 * Personal offline viewing only. Episodes marked VIP/locked by the service are
 * listed but skipped — nothing here bypasses a paywall, and nothing is uploaded
 * anywhere. Do not redistribute downloaded files.
 *
 * Usage:
 *   node dramabox-dl.mjs "<dramabox link | bookId | drama title>"
 *   node dramabox-dl.mjs 41000107296 --list
 *   node dramabox-dl.mjs 41000107296 --from 1 --to 10 --out ./my-drama
 *
 * Options:
 *   --list              only print the episode list, download nothing
 *   --from N            first episode (default 1)
 *   --to N              last episode (default: last available)
 *   --out DIR           output folder (default ./dramabox/<bookId>-<slug>)
 *   --lang in|en        API language (default in)
 *   --proxy URL         HTTP(S) proxy, e.g. http://user:pass@1.2.3.4:8080
 *   --retry N           download retries per file (default 3)
 *   --force             re-download even if the file already exists
 *   --json              print a machine-readable result at the end
 *   --selftest          exercise the download engine on a public sample file
 *   -h, --help          this help
 */
import { createRequire } from 'node:module';
import fs from 'node:fs';
import fsp from 'node:fs/promises';
import path from 'node:path';

const require = createRequire(import.meta.url);

/* ------------------------------------------------------------------ *
 * Proxy must be wired into node:https BEFORE the library loads, because
 * the library resolves `https` lazily through an ESM namespace snapshot.
 * Patching the CommonJS module object first is what makes that work.
 * ------------------------------------------------------------------ */
const httpsCjs = require('node:https');
const httpCjs = require('node:http');
const rawRequest = httpsCjs.request.bind(httpsCjs);
let proxyAgent = null;
httpsCjs.request = function patchedRequest(options, cb) {
    if (proxyAgent && options && typeof options === 'object' && !(options instanceof URL)) {
        options = { ...options, agent: proxyAgent };
    }
    return rawRequest(options, cb);
};

const APP_UA = 'okhttp/4.10.0';
/* --selftest spins up its own local HTTP server, so it needs no network. */

/* ----------------------------- args ------------------------------- */

function parseArgs(argv) {
    const opts = {
        input: null,
        list: false,
        from: null,
        to: null,
        out: null,
        lang: 'in',
        proxy: null,
        retry: 3,
        force: false,
        json: false,
        selftest: false,
        help: false
    };
    const takesValue = new Set(['--from', '--to', '--out', '--lang', '--proxy', '--retry']);
    for (let i = 0; i < argv.length; i++) {
        const arg = argv[i];
        if (arg === '-h' || arg === '--help') opts.help = true;
        else if (arg === '--list') opts.list = true;
        else if (arg === '--force') opts.force = true;
        else if (arg === '--json') opts.json = true;
        else if (arg === '--selftest') opts.selftest = true;
        else if (takesValue.has(arg)) {
            const value = argv[++i];
            if (value === undefined) throw new Error(`${arg} needs a value`);
            const key = arg.slice(2);
            opts[key] = ['from', 'to', 'retry'].includes(key) ? Number(value) : value;
        } else if (arg.startsWith('--')) throw new Error(`unknown option: ${arg}`);
        else if (!opts.input) opts.input = arg;
        else throw new Error(`unexpected extra argument: ${arg}`);
    }
    if (opts.from !== null && (!Number.isFinite(opts.from) || opts.from < 1)) throw new Error('--from must be >= 1');
    if (opts.to !== null && (!Number.isFinite(opts.to) || opts.to < 1)) throw new Error('--to must be >= 1');
    if (opts.retry !== null && (!Number.isFinite(opts.retry) || opts.retry < 0)) throw new Error('--retry must be >= 0');
    return opts;
}

const HELP = `dramabox-dl — Dramabox link/bookId -> episode mp4 downloader

  node dramabox-dl.mjs "<link | bookId | title>" [options]

  --list          episode list only (no download)
  --from N        first episode (default 1)
  --to N          last episode (default last)
  --out DIR       output folder (default ./dramabox/<bookId>-<slug>)
  --lang in|en    API language (default in)
  --proxy URL     HTTP(S) proxy (residential proxy needed on datacenter IPs)
  --retry N       retries per file (default 3)
  --force         re-download existing files
  --json          machine-readable summary
  --selftest      test the download engine on a public sample file
`;

/* --------------------------- utilities ---------------------------- */

const slug = (s) =>
    String(s || '')
        .normalize('NFKD')
        .replace(/[\u0300-\u036f]/g, '')
        .replace(/[^a-zA-Z0-9]+/g, '-')
        .replace(/^-+|-+$/g, '')
        .slice(0, 60)
        .toLowerCase() || 'drama';

const human = (bytes) => {
    if (!Number.isFinite(bytes)) return '?';
    const units = ['B', 'KB', 'MB', 'GB'];
    let i = 0;
    let n = bytes;
    while (n >= 1024 && i < units.length - 1) {
        n /= 1024;
        i++;
    }
    return `${n.toFixed(n >= 100 || i === 0 ? 0 : 1)}${units[i]}`;
};

const wait = (ms) => new Promise((r) => setTimeout(r, ms));

function extractBookId(input) {
    const text = String(input || '').trim();
    if (/^\d{6,}$/.test(text)) return text;
    let decoded = text;
    try {
        decoded = decodeURIComponent(text);
    } catch {
        /* keep raw */
    }
    const byParam = decoded.match(/[?&](?:bookId|book_id|bid|id|bookid)=(\d{6,})/i);
    if (byParam) return byParam[1];
    const byPath = decoded.match(/\/(\d{8,})(?:[/?#]|$)/);
    if (byPath) return byPath[1];
    const anywhere = decoded.match(/\b(\d{8,})\b/);
    if (anywhere) return anywhere[1];
    return null;
}

/* -------------------------- proxy setup --------------------------- */

async function installProxy(proxyUrl) {
    let mod;
    try {
        mod = await import('https-proxy-agent');
    } catch {
        throw new Error('--proxy needs the https-proxy-agent package: run npm install inside tools/dramabox');
    }
    const Agent = mod.HttpsProxyAgent || mod.default?.HttpsProxyAgent;
    proxyAgent = new Agent(proxyUrl);
}

/* ------------------------- http download -------------------------- */

function connectOnce(url, { rangeFrom = null, redirects = 0 } = {}) {
    return new Promise((resolve, reject) => {
        const target = new URL(url);
        const secure = target.protocol !== 'http:';
        const transport = secure ? httpsCjs : httpCjs;
        const headers = {
            'user-agent': APP_UA,
            accept: '*/*',
            'accept-encoding': 'identity'
        };
        if (rangeFrom !== null) headers.range = `bytes=${rangeFrom}-`;

        const req = transport.request(
            {
                hostname: target.hostname,
                port: target.port || (secure ? 443 : 80),
                path: `${target.pathname}${target.search}`,
                method: 'GET',
                headers,
                timeout: 40000
            },
            (res) => {
                const redirect = [301, 302, 303, 307, 308].includes(res.statusCode) && res.headers.location;
                if (redirect && redirects < 5) {
                    res.resume();
                    const next = new URL(res.headers.location, target).href;
                    return resolve(connectOnce(next, { rangeFrom, redirects: redirects + 1 }));
                }
                resolve(res);
            }
        );
        req.on('timeout', () => req.destroy(new Error('timeout')));
        req.on('error', reject);
        req.end();
    });
}

/**
 * Download one file with resume support. Returns { ok, bytes, skipped?, reason? }.
 */
async function downloadFile(url, destPath, { retry = 3, force = false, label = '' } = {}) {
    const partPath = `${destPath}.part`;
    if (!force) {
        try {
            const existing = await fsp.stat(destPath);
            if (existing.size > 0) return { ok: true, bytes: existing.size, skipped: true };
        } catch {
            /* not there */
        }
    } else {
        await fsp.rm(destPath, { force: true });
        await fsp.rm(partPath, { force: true });
    }

    const showProgress = Boolean(process.stdout.isTTY);
    if (!showProgress) process.stdout.write(`  ${label} downloading…\n`);

    let lastError = null;
    for (let attempt = 0; attempt <= retry; attempt++) {
        let startAt = 0;
        try {
            const stat = await fsp.stat(partPath);
            startAt = stat.size;
        } catch {
            startAt = 0;
        }

        try {
            const res = await connectOnce(url, { rangeFrom: startAt > 0 ? startAt : null });
            const status = res.statusCode;

            if (status === 403) {
                res.resume();
                const err = new Error('HTTP 403 (signed link expired or blocked)');
                err.fatal = true;
                throw err;
            }
            if (status === 404) {
                res.resume();
                const err = new Error('HTTP 404 (episode gone)');
                err.fatal = true;
                throw err;
            }
            if (status !== 200 && status !== 206) {
                res.resume();
                throw new Error(`HTTP ${status}`);
            }

            const resuming = status === 206 && startAt > 0;
            const already = resuming ? startAt : 0;
            const length = Number(res.headers['content-length'] || 0);
            const total = already + length;
            const startedAt = Date.now();
            let received = already;

            const out = fs.createWriteStream(partPath, { flags: resuming ? 'a' : 'w' });
            await new Promise((resolve, reject) => {
                res.on('data', (chunk) => {
                    received += chunk.length;
                    if (total && showProgress) {
                        const pct = ((received / total) * 100).toFixed(1);
                        const speed = received - already > 0 ? (received - already) / ((Date.now() - startedAt) / 1000) : 0;
                        process.stdout.write(
                            `\r  ${label} ${pct}%  ${human(received)}/${human(total)}  ${human(speed)}/s   `
                        );
                    }
                });
                res.pipe(out);
                out.on('finish', resolve);
                out.on('error', reject);
                res.on('error', reject);
            });
            if (showProgress) process.stdout.write('\r' + ' '.repeat(70) + '\r');

            if (total && received < total) throw new Error(`incomplete: ${received}/${total} bytes`);
            await fsp.rename(partPath, destPath);
            return { ok: true, bytes: received };
        } catch (error) {
            lastError = error;
            if (error.fatal) break;
            if (attempt < retry) await wait(1500 * (attempt + 1));
        }
    }
    return { ok: false, bytes: 0, reason: lastError ? lastError.message : 'unknown error' };
}

/* --------------------------- metadata ---------------------------- */

async function resolveTarget(client, input) {
    const bookId = extractBookId(input);
    if (bookId) return { bookId, matchedBy: 'id/link' };

    const found = await client.searchDrama(input, 1, 10);
    if (!found?.success) throw new Error(found?.message || 'search failed');
    const books = found?.data?.book || [];
    if (!books.length) throw new Error(`no drama found for "${input}"`);
    return { bookId: books[0].id, matchedBy: 'title', book: books[0], alternatives: books.slice(1) };
}

async function fetchDrama(client, bookId) {
    const detailRes = await client.getDramaDetail(bookId);
    const detail = detailRes?.success ? detailRes.data?.detail : null;

    const chaptersRes = await client.getChapters(bookId);
    if (!chaptersRes?.success || !chaptersRes.data) {
        throw new Error(chaptersRes?.message || 'could not load episode list');
    }
    const chapters = chaptersRes.data.chapters || [];

    return {
        name: detail?.bookName || null,
        totalChapters: chaptersRes.data.totalChapters || chapters.length,
        chapters
    };
}

/* ----------------------------- main ------------------------------ */

async function makeClient(opts) {
    // Dev-only escape hatch: DRAMABOX_DL_FIXTURE=<json> replays a recorded
    // response set so the orchestration can be tested without hitting the API.
    const fixture = process.env.DRAMABOX_DL_FIXTURE;
    if (fixture) {
        const data = JSON.parse(await fsp.readFile(fixture, 'utf8'));
        return {
            async searchDrama(keyword) {
                return { success: true, data: { book: data.search || [{ id: data.bookId, name: keyword }] } };
            },
            async getDramaDetail() {
                return { success: true, data: { detail: data.detail || { bookName: data.name } } };
            },
            async getChapters() {
                const chapters = data.chapters || [];
                return { success: true, data: { totalChapters: chapters.length, chapters } };
            },
            async getStreamUrl(_bookId, episode) {
                const chapter = (data.chapters || []).find((c) => c.chapterIndex === episode);
                return { success: true, data: { data: { chapter: { video: { mp4: chapter?.videoPath } } } } };
            }
        };
    }
    const { default: DramaboxClient } = await import('@zhadev/dramabox');
    return new DramaboxClient({ language: opts.lang, maxRetries: 2, timeout: 30000 });
}

async function main() {
    const opts = parseArgs(process.argv.slice(2));
    if (opts.help) {
        process.stdout.write(HELP);
        return 0;
    }
    if (opts.selftest) return selftest();
    if (!opts.input) {
        process.stderr.write(HELP);
        return 2;
    }
    if (opts.proxy) await installProxy(opts.proxy);

    const client = await makeClient(opts);

    const target = await resolveTarget(client, opts.input);
    const drama = await fetchDrama(client, target.bookId);
    const name = drama.name || target.book?.name || target.bookId;
    const episodes = drama.chapters;

    if (opts.json) {
        // keep stdout clean for machine consumers
    } else {
        console.log(`\n  ${name}  (bookId ${target.bookId})`);
        console.log(`  episodes: ${drama.totalChapters}   matched by: ${target.matchedBy}\n`);
    }

    const from = opts.from ?? 1;
    const to = opts.to ?? (episodes.length ? Math.max(...episodes.map((e) => e.chapterIndex)) : 0);
    const wanted = episodes.filter((e) => e.chapterIndex >= from && e.chapterIndex <= to);

    if (opts.list) {
        for (const ep of wanted) {
            const state = ep.isLocked || ep.isCharge ? 'LOCKED' : ep.videoPath ? 'ready ' : 'no-url';
            if (opts.json) continue;
            console.log(`  ${String(ep.chapterIndex).padStart(3, '0')}  ${state}  ${ep.chapterName || ''}`);
        }
        if (opts.json) console.log(JSON.stringify({ bookId: target.bookId, name, total: drama.totalChapters, episodes: wanted.map((e) => ({ index: e.chapterIndex, name: e.chapterName, locked: !!(e.isLocked || e.isCharge), hasUrl: !!e.videoPath })) }, null, 2));
        return 0;
    }

    const outDir = path.resolve(opts.out || path.join('dramabox', `${target.bookId}-${slug(name)}`));
    await fsp.mkdir(outDir, { recursive: true });

    const results = [];
    for (const ep of wanted) {
        const label = `EP${String(ep.chapterIndex).padStart(3, '0')}`;
        if (ep.isLocked || ep.isCharge || !ep.videoPath) {
            results.push({ index: ep.chapterIndex, name: ep.chapterName, status: 'locked', bytes: 0 });
            if (!opts.json) console.log(`  ${label}  skipped (VIP/locked)`);
            continue;
        }
        const dest = path.join(outDir, `${label}.mp4`);
        let stream = ep.videoPath;
        // Signed URLs can expire while a drama is downloading; refresh on 403.
        let result = await downloadFile(stream, dest, { retry: opts.retry, force: opts.force, label });
        if (!result.ok && /403/.test(result.reason || '')) {
            const fresh = await client.getStreamUrl(target.bookId, ep.chapterIndex);
            const freshUrl = fresh?.data?.data?.chapter?.video?.mp4;
            if (freshUrl && freshUrl !== stream) {
                stream = freshUrl;
                result = await downloadFile(stream, dest, { retry: 1, force: opts.force, label });
            }
        }
        results.push({
            index: ep.chapterIndex,
            name: ep.chapterName,
            status: result.ok ? (result.skipped ? 'exists' : 'downloaded') : 'failed',
            bytes: result.bytes,
            file: path.basename(dest),
            reason: result.reason
        });
        if (!opts.json) {
            const tag = result.ok ? (result.skipped ? 'already there' : 'ok') : `FAILED (${result.reason})`;
            console.log(`  ${label}  ${tag}  ${result.bytes ? human(result.bytes) : ''}`);
        }
    }

    const manifestPath = path.join(outDir, '_manifest.json');
    await fsp.writeFile(
        manifestPath,
        JSON.stringify(
            {
                bookId: target.bookId,
                name,
                language: opts.lang,
                fetchedAt: new Date().toISOString(),
                source: 'https://github.com/zhadev/dramabox (unofficial client)',
                episodes: results
            },
            null,
            2
        )
    );

    const summary = {
        bookId: target.bookId,
        name,
        outDir,
        manifest: manifestPath,
        downloaded: results.filter((r) => r.status === 'downloaded').length,
        existing: results.filter((r) => r.status === 'exists').length,
        locked: results.filter((r) => r.status === 'locked').length,
        failed: results.filter((r) => r.status === 'failed').length,
        bytes: results.reduce((n, r) => n + (r.status === 'downloaded' ? r.bytes : 0), 0)
    };

    if (opts.json) {
        console.log(JSON.stringify({ summary, episodes: results }, null, 2));
    } else {
        console.log(
            `\n  done: ${summary.downloaded} downloaded, ${summary.existing} already there, ` +
                `${summary.locked} locked, ${summary.failed} failed  (${human(summary.bytes)})`
        );
        console.log(`  folder: ${outDir}\n`);
    }
    return summary.failed > 0 ? 1 : 0;
}

/* ---------------------------- selftest ---------------------------- */

async function selftest() {
    // Self-contained: a tiny local HTTP server (with Range support) stands in
    // for the video CDN, so the engine can be verified without relying on any
    // outside host being reachable.
    const dir = await fsp.mkdtemp(path.join(process.env.TMPDIR || '/tmp', 'dramabox-selftest-'));
    const payload = Buffer.alloc(3 * 1024 * 1024);
    for (let i = 0; i < payload.length; i += 4096) payload.writeUInt32LE(i >>> 0, i);

    const server = httpCjs.createServer((req, res) => {
        const range = req.headers.range;
        if (range) {
            const start = Number(String(range).replace(/[^0-9]/g, '').split('-')[0] || 0);
            res.writeHead(206, {
                'content-length': payload.length - start,
                'content-range': `bytes ${start}-${payload.length - 1}/${payload.length}`,
                'accept-ranges': 'bytes'
            });
            res.end(payload.subarray(start));
        } else {
            res.writeHead(200, { 'content-length': payload.length, 'accept-ranges': 'bytes' });
            res.end(payload);
        }
    });
    await new Promise((resolve) => server.listen(0, '127.0.0.1', resolve));
    const url = `http://127.0.0.1:${server.address().port}/sample.mp4`;

    try {
        const file = path.join(dir, 'sample.mp4');
        console.log(`selftest: local server ${url} (${human(payload.length)})`);

        const first = await downloadFile(url, file, { label: 'sample' });
        const size1 = first.ok ? (await fsp.stat(file)).size : 0;
        console.log(`  fresh download: ${first.ok ? `ok ${human(size1)}` : `FAILED (${first.reason})`}`);

        // resume path: keep a half-written .part and confirm it appends
        const partial = `${file}.part`;
        const full = await fsp.readFile(file);
        await fsp.writeFile(partial, full.subarray(0, Math.floor(full.length / 2)));
        await fsp.rm(file, { force: true });
        const second = await downloadFile(url, file, { label: 'sample' });
        const after = second.ok ? await fsp.readFile(file) : Buffer.alloc(0);
        const resumeOk = second.ok && after.length === payload.length && after.equals(payload);
        console.log(`  resume from 50%: ${second.ok ? 'ok' : `FAILED (${second.reason})`} — bytes identical: ${resumeOk}`);

        // skip path: an existing complete file must not be re-downloaded
        const third = await downloadFile(url, file, { label: 'sample' });
        console.log(`  skip existing: ${third.skipped ? 'ok' : 'FAILED (re-downloaded)'}`);

        const pass = first.ok && size1 === payload.length && resumeOk && third.skipped;
        console.log(`selftest: ${pass ? 'PASS' : 'FAIL'}`);
        return pass ? 0 : 1;
    } finally {
        server.close();
        await fsp.rm(dir, { recursive: true, force: true });
    }
}

main()
    .then((code) => process.exit(code))
    .catch((error) => {
        const raw = String(error && error.message ? error.message : error);
        const firstLine = raw.split('\n')[0].replace(/\s+/g, ' ').trim();
        const message = firstLine.length > 180 ? `${firstLine.slice(0, 180)}…` : firstLine;
        console.error(`\n  error: ${message}`);
        if (/403|Access Denied/i.test(raw)) {
            console.error(
                '  hint: the Dramabox API blocked this network (Akamai 403). Datacenter/VPS IPs are\n' +
                    '        blocked — run this on a home/mobile connection, or pass --proxy with a\n' +
                    '        residential proxy.'
            );
        }
        process.exit(1);
    });
