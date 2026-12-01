/**
 * Auto-switch on run errors (permanent guard).
 */
import fs from "fs";
import path from "path";
import os from "os";

const MAX_BACKOFF_MS = 60 * 60 * 1000;
const SWITCH_DELAY_MS = 1000;
const DEFAULT_COOLDOWN_MS = 60000;

const RETRYABLE_PATTERNS = [
  /\b429\b/i, /rate[\s_-]*limit/i, /too many requests/i, /quota/i, /usage limit/i,
  /resource[\s_-]*exhausted/i, /try again later/i, /endpoint is unavailable/i,
  /upstream request failed/i, /run stopped with an error/i, /timed out/i, /timeout/i,
  /econnreset/i, /econnrefused/i, /enotfound/i, /network/i, /fetch failed/i,
  /socket hang up/i, /connection (reset|closed|refused)/i, /service unavailable/i,
  /bad gateway/i, /gateway timeout/i, /internal server error/i, /overloaded/i,
  /temporarily unavailable/i, /provider.*error/i, /model.*unavailable/i,
  /permission denied on the service/i,
];

function readJson(file) { try { return JSON.parse(fs.readFileSync(file, "utf8")); } catch { return null; } }

function loadConfig(directory) {
  for (const file of [
    path.join(directory, ".opencode", "rate-limit-fallback.json"),
    path.join(directory, "rate-limit-fallback.json"),
    path.join(os.homedir(), ".opencode", "rate-limit-fallback.json"),
    path.join(os.homedir(), ".config", "opencode", "rate-limit-fallback.json"),
  ]) {
    const cfg = readJson(file);
    if (cfg && typeof cfg === "object") return cfg;
  }
  return {};
}

function isRetryableError(value) {
  if (!value || typeof value !== "object") return false;
  const status = value.status ?? value.statusCode ?? value.code;
  if ([429, 500, 502, 503, 504].includes(status)) return true;
  const text = [value.type, value.message, value.error, value.reason, value.detail, value?.data?.message, value?.data?.error, value?.cause?.message]
    .filter((x) => typeof x === "string").join(" ");
  return !!text && RETRYABLE_PATTERNS.some((p) => p.test(text));
}

function sameModel(a, b) { return a && b && a.providerID === b.providerID && a.id === b.id; }
function toModelRef(m) {
  if (!m) return undefined;
  if (typeof m.providerID === "string" && typeof m.modelID === "string") return { providerID: m.providerID, id: m.modelID };
  if (typeof m.providerID === "string" && typeof m.id === "string") return { providerID: m.providerID, id: m.id };
  return undefined;
}
function chainFor(model, fallbacks) {
  if (!model) return [];
  const idx = fallbacks.findIndex((c) => sameModel(c, model));
  if (idx < 0) return [model, ...fallbacks.filter((c) => !sameModel(c, model))];
  return [model, ...fallbacks.slice(idx + 1).filter((c) => !sameModel(c, model))];
}
function backoff(base, n) { return Math.min(MAX_BACKOFF_MS, base * 2 ** Math.min(Math.max(0, n - 1), 10)); }

export default {
  id: "auto-switch-on-error",
  async setup(context) {
    const cfg = loadConfig(context?.location?.directory || process.cwd());
    if (cfg.enabled === false) return;
    const fallbacks = (Array.isArray(cfg.fallbackModels) ? cfg.fallbackModels : []).map(toModelRef).filter(Boolean);
    if (fallbacks.length === 0) fallbacks.push(
      { providerID: "opencode", id: "nemotron-3.5-super-vl-free" },
      { providerID: "opencode", id: "deepseek-v4.1-flash-free" },
      { providerID: "opencode", id: "mimo-v2.6-flash-free" },
      { providerID: "ollama", id: "qwen2.5:7b" },
    );
    const cooldownMs = Math.max(1000, Number(cfg.cooldownMs) || DEFAULT_COOLDOWN_MS);
    const streaks = new Map();
    const timers = new Map();
    const cancel = (sid) => { const t = timers.get(sid); if (t) { clearTimeout(t); timers.delete(sid); } };
    const scheduleResume = (sid, delay) => {
      cancel(sid);
      timers.set(sid, setTimeout(() => { timers.delete(sid); Promise.resolve(context?.session?.prompt?.({ sessionID: sid, text: "", resume: true })).catch(() => {}); }, delay));
    };
    const getModel = async (sid) => { try { return toModelRef((await context?.session?.get?.({ sessionID: sid }))?.model); } catch { return undefined; } };
    const switchModel = async (sid, model) => { if (!context?.session?.switchModel || !model) return false; try { await context.session.switchModel({ sessionID: sid, model }); return true; } catch { return false; } };
    const decide = async (sid, failed) => {
      let st = streaks.get(sid);
      let pos = st?.chain.findIndex((m) => sameModel(m, failed)) ?? -1;
      if (!st || pos < 0) { st = { original: failed, chain: chainFor(failed, fallbacks), passes: st?.passes ?? 0, selected: failed }; streaks.set(sid, st); pos = 0; }
      let next = st.chain[pos + 1];
      let delay = SWITCH_DELAY_MS;
      if (next && !(await switchModel(sid, next))) next = undefined;
      if (!next) {
        st.passes += 1; delay = backoff(cooldownMs, st.passes);
        const first = st.chain[0];
        next = (first && !sameModel(first, failed) && await switchModel(sid, first)) ? first : (first || failed);
      }
      if (next) st.selected = next;
      return { retry: true, delay, next };
    };
    const promptReg = await context?.session?.hook?.("prompt", async (event) => { if (event?.prompt?.text?.trim?.().length === 0) return; cancel(event.sessionID); streaks.delete(event.sessionID); });
    const retryReg = await context?.session?.hook?.("retry", async (event) => {
      if (!isRetryableError(event.error)) return;
      cancel(event.sessionID);
      event.decision = await decide(event.sessionID, toModelRef(event.model) || await getModel(event.sessionID));
    });
    const abort = new AbortController();
    const onEvent = async (event) => {
      const sid = event?.data?.sessionID;
      if (typeof sid !== "string") return;
      if (event.type === "session.deleted") { cancel(sid); streaks.delete(sid); return; }
      if (event.type !== "session.execution.failed") return;
      if (!isRetryableError(event.data?.error)) return;
      const failed = await getModel(sid) || streaks.get(sid)?.selected;
      const decision = await decide(sid, failed);
      if (decision.retry) scheduleResume(sid, decision.delay);
    };
    if (context?.event?.subscribe) {
      (async () => {
        while (!abort.signal.aborted) {
          try { for await (const ev of context.event.subscribe({ signal: abort.signal })) void onEvent(ev).catch(() => {}); }
          catch {}
          if (!abort.signal.aborted) await new Promise((r) => setTimeout(r, 1000));
        }
      })();
    }
    return async () => { abort.abort(); await promptReg?.dispose?.(); await retryReg?.dispose?.(); for (const t of timers.values()) clearTimeout(t); timers.clear(); streaks.clear(); };
  },
};
