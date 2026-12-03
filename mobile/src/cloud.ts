/** Optional Lotus account on the phone: the same Firebase project, Firestore
 *  layout and rules as desktop (lotus/account.py + lotus/cloudsync.py).
 *
 *  Syncs: accent colour (two-way), personality (two-way, mapped between the
 *  phone's presets and desktop's traits), memories (pulled, read-only here),
 *  device list. Never syncs: the Gemini key, chat history, scans, privacy
 *  tracker, app lock.
 *
 *  During the beta, synced items are plain Firestore documents; other users
 *  can't read them, but the developer can see them in the Firebase console.
 */
import * as SecureStore from "expo-secure-store";
import AsyncStorage from "@react-native-async-storage/async-storage";
import { Platform } from "react-native";
import { Memory, Personality, getPersonality, getTheme, getThemeUpdated, installId, setMemories, setPersonality, setTheme } from "./store";
import { isThemeName } from "./theme";

const PROJECT_ID = "lotus-updates";
const API_KEY = "AIzaSyBXE8i4-oKlncRmsgjoW_pnlfQlFQ-HiJc"; // public web key, not a secret
const AUTH = "https://identitytoolkit.googleapis.com/v1/accounts";
const TOKEN = "https://securetoken.googleapis.com/v1/token";
const DOC_ROOT = `projects/${PROJECT_ID}/databases/(default)/documents`;
const FS = `https://firestore.googleapis.com/v1/${DOC_ROOT}`;
const SESSION_KEY = "lotus.account";
const KEY_LAST_SYNC = "lotus.sync_last";
const KEY_SYNC_UID = "lotus.sync_uid";
export const MIN_PASSWORD = 8;
const TIMEOUT_MS = 20000;

export const DEV_ACCESS =
  "During the beta, synced items are stored as plain cloud documents on Google Firebase. Other users can't read " +
  "them, but the Lotus developer can see them in the Firebase console, which makes fixing sync problems easier " +
  "while Lotus is in development.";

const FRIENDLY: Record<string, string> = {
  EMAIL_EXISTS: "An account with that email already exists. Sign in instead.",
  EMAIL_NOT_FOUND: "Wrong email or password.",
  INVALID_PASSWORD: "Wrong email or password.",
  INVALID_LOGIN_CREDENTIALS: "Wrong email or password.",
  INVALID_EMAIL: "That email address doesn't look right.",
  MISSING_PASSWORD: "Enter a password.",
  WEAK_PASSWORD: `Use a password of at least ${MIN_PASSWORD} characters.`,
  TOO_MANY_ATTEMPTS_TRY_LATER: "Too many attempts. Wait a few minutes and try again.",
  USER_DISABLED: "This account has been disabled.",
  TOKEN_EXPIRED: "Your sign-in expired. Sign in again.",
  INVALID_REFRESH_TOKEN: "Your sign-in expired. Sign in again.",
  USER_NOT_FOUND: "This account no longer exists. Sign in again.",
};

export class AccountError extends Error {}
export class SignedOut extends AccountError {}

type Session = { uid: string; email: string; idToken: string; refreshToken: string; expiresAt: number };

export const utcNow = () => new Date().toISOString().slice(0, 19) + "+00:00";
const later = (a?: string, b?: string) => (a || "") > (b || "");

// ── Session ────────────────────────────────────────────────────────────────
async function loadSession(): Promise<Session | null> {
  try {
    const raw = await SecureStore.getItemAsync(SESSION_KEY);
    const s = raw ? (JSON.parse(raw) as Session) : null;
    return s?.uid && s?.refreshToken ? s : null;
  } catch {
    return null;
  }
}

async function saveSession(s: Session): Promise<void> {
  await SecureStore.setItemAsync(SESSION_KEY, JSON.stringify(s));
}

export async function currentAccount(): Promise<{ uid: string; email: string } | null> {
  const s = await loadSession();
  return s ? { uid: s.uid, email: s.email } : null;
}

// ── HTTP ───────────────────────────────────────────────────────────────────
async function errorText(res: Response): Promise<string> {
  let message = "";
  try {
    const body = await res.json();
    message = String(body?.error?.message || "");
  } catch {}
  const code = message.split(" ")[0].split(":")[0].trim();
  if (FRIENDLY[code]) return FRIENDLY[code];
  if (res.status === 403) return "Lotus Cloud refused that request.";
  return `Lotus Cloud error (${res.status}). Try again later.`;
}

async function request(url: string, init: RequestInit): Promise<Response> {
  try {
    return await fetch(url, { ...init, signal: AbortSignal.timeout(TIMEOUT_MS) });
  } catch {
    throw new AccountError("Couldn't reach Lotus Cloud. Check your internet connection.");
  }
}

async function post(url: string, body: unknown, form = false): Promise<any> {
  const res = await request(url, form
    ? { method: "POST", headers: { "Content-Type": "application/x-www-form-urlencoded" }, body: String(body) }
    : { method: "POST", headers: { "Content-Type": "application/json" }, body: JSON.stringify(body) });
  if (!res.ok) throw new AccountError(await errorText(res));
  return res.json().catch(() => ({}));
}

async function storeTokens(p: any, email?: string): Promise<Session> {
  const prev = await loadSession();
  const s: Session = {
    uid: p.localId || p.user_id || prev?.uid || "",
    email: email || p.email || prev?.email || "",
    idToken: p.idToken || p.id_token,
    refreshToken: p.refreshToken || p.refresh_token,
    expiresAt: Date.now() + (Number(p.expiresIn || p.expires_in || 3600) - 120) * 1000,
  };
  await saveSession(s);
  return s;
}

// ── Auth ───────────────────────────────────────────────────────────────────
export async function signUp(email: string, password: string) {
  email = email.trim();
  if (!/^[^@\s]+@[^@\s]+\.[^@\s]+$/.test(email)) throw new AccountError(FRIENDLY.INVALID_EMAIL);
  if (password.length < MIN_PASSWORD) throw new AccountError(FRIENDLY.WEAK_PASSWORD);
  const s = await storeTokens(await post(`${AUTH}:signUp?key=${API_KEY}`, { email, password, returnSecureToken: true }), email);
  post(`${AUTH}:sendOobCode?key=${API_KEY}`, { requestType: "VERIFY_EMAIL", idToken: s.idToken }).catch(() => {});
  return { uid: s.uid, email: s.email };
}

export async function signIn(email: string, password: string) {
  email = email.trim();
  if (!email || !password) throw new AccountError("Enter your email and password.");
  const s = await storeTokens(await post(`${AUTH}:signInWithPassword?key=${API_KEY}`, { email, password, returnSecureToken: true }), email);
  return { uid: s.uid, email: s.email };
}

export async function sendPasswordReset(email: string) {
  try {
    await post(`${AUTH}:sendOobCode?key=${API_KEY}`, { requestType: "PASSWORD_RESET", email: email.trim() });
  } catch (e: any) {
    if (!String(e?.message).includes("Wrong email")) throw e; // don't reveal whether an account exists
  }
}

export async function signOut() {
  await SecureStore.deleteItemAsync(SESSION_KEY);
}

async function idToken(): Promise<string> {
  const s = await loadSession();
  if (!s) throw new SignedOut("You're signed out.");
  if (s.idToken && Date.now() < s.expiresAt) return s.idToken;
  try {
    const p = await post(`${TOKEN}?key=${API_KEY}`,
      `grant_type=refresh_token&refresh_token=${encodeURIComponent(s.refreshToken)}`, true);
    return (await storeTokens(p)).idToken;
  } catch (e: any) {
    const msg = String(e?.message || e);
    if (/expired|no longer exists|disabled/.test(msg)) {
      await signOut();
      throw new SignedOut(msg);
    }
    throw e;
  }
}

// ── Firestore REST ─────────────────────────────────────────────────────────
function encode(v: any): any {
  if (typeof v === "boolean") return { booleanValue: v };
  if (typeof v === "number") return Number.isInteger(v) ? { integerValue: String(v) } : { doubleValue: v };
  if (v === null || v === undefined) return { nullValue: null };
  if (Array.isArray(v)) return { arrayValue: { values: v.map(encode) } };
  if (typeof v === "object") return { mapValue: { fields: toFields(v) } };
  return { stringValue: String(v) };
}

function decode(v: any): any {
  if ("stringValue" in v) return v.stringValue;
  if ("booleanValue" in v) return v.booleanValue;
  if ("integerValue" in v) return Number(v.integerValue);
  if ("doubleValue" in v) return v.doubleValue;
  if ("timestampValue" in v) return v.timestampValue;
  if ("mapValue" in v) return fromFields(v.mapValue.fields || {});
  if ("arrayValue" in v) return (v.arrayValue.values || []).map(decode);
  return null;
}

const toFields = (o: Record<string, any>) => Object.fromEntries(Object.entries(o).map(([k, v]) => [k, encode(v)]));
const fromFields = (f: Record<string, any>) => Object.fromEntries(Object.entries(f).map(([k, v]) => [k, decode(v)]));
const fromDoc = (d: any) => ({ ...fromFields(d.fields || {}), _path: String(d.name || "").split("/documents/")[1] || "" });

async function fs(method: string, url: string, body?: unknown): Promise<Response> {
  const res = await request(url, {
    method,
    headers: { Authorization: `Bearer ${await idToken()}`, "Content-Type": "application/json" },
    body: body === undefined ? undefined : JSON.stringify(body),
  });
  if (res.status === 404 && method === "GET") return res;
  if (!res.ok) throw new AccountError(await errorText(res));
  return res;
}

async function fsGet(path: string): Promise<any | null> {
  const res = await fs("GET", `${FS}/${path}`);
  return res.status === 404 ? null : fromDoc(await res.json());
}

async function fsSet(path: string, data: Record<string, any>) {
  await fs("PATCH", `${FS}/${path}`, { fields: toFields(data) });
}

async function fsDelete(path: string) {
  await fs("DELETE", `${FS}/${path}`);
}

async function listDocs(path: string): Promise<any[]> {
  const out: any[] = [];
  let token = "";
  for (;;) {
    const q = `pageSize=300${token ? `&pageToken=${encodeURIComponent(token)}` : ""}`;
    const res = await fs("GET", `${FS}/${path}?${q}`);
    if (res.status === 404) return out;
    const body = await res.json();
    out.push(...(body.documents || []).map(fromDoc));
    token = body.nextPageToken || "";
    if (!token) return out;
  }
}

// ── Personality mapping (phone presets <-> desktop traits) ─────────────────
const TRAITS = ["formality", "verbosity", "humor", "proactivity", "technical_depth"] as const;
const PRESET_TRAITS: Record<string, Record<string, number>> = {
  neutral: { formality: 0.5, verbosity: 0.5, humor: 0.3, proactivity: 0.5, technical_depth: 0.5 },
  analyst: { formality: 0.7, verbosity: 0.6, humor: 0.2, proactivity: 0.4, technical_depth: 0.9 },
  friendly: { formality: 0.2, verbosity: 0.5, humor: 0.7, proactivity: 0.7, technical_depth: 0.5 },
  "strict-pro": { formality: 0.9, verbosity: 0.4, humor: 0.1, proactivity: 0.3, technical_depth: 0.8 },
};

export function nearestPreset(traits: Record<string, number>): string {
  let best = "neutral";
  let bestDist = Infinity;
  for (const [name, t] of Object.entries(PRESET_TRAITS)) {
    const d = TRAITS.reduce((sum, k) => sum + Math.abs((traits[k] ?? 0.5) - t[k]), 0);
    if (d < bestDist) { best = name; bestDist = d; }
  }
  return best;
}

// ── Device ─────────────────────────────────────────────────────────────────
async function deviceInfo() {
  const iid = await installId();
  const ios = Platform.OS === "ios";
  const name = ios ? ((Platform as any).isPad ? "iPad" : "iPhone") : "Android phone";
  return {
    id: `${Platform.OS}-${iid}`,
    name,
    platform: `${ios ? "iOS" : "Android"} ${Platform.Version ?? ""}`.trim().slice(0, 60),
    kind: "mobile",
  };
}

export type Device = { id: string; name: string; platform: string; app_version: string; last_seen: string; thisDevice: boolean };

export async function devices(): Promise<Device[]> {
  const me = await currentAccount();
  if (!me) return [];
  const mine = (await deviceInfo()).id;
  const list = (await listDocs(`users/${me.uid}/devices`)).map((d) => {
    const id = d._path.split("/").pop() || "";
    return { id, name: d.name || "", platform: d.platform || "", app_version: d.app_version || "", last_seen: d.last_seen || "", thisDevice: id === mine };
  });
  return list.sort((a, b) => Number(b.thisDevice) - Number(a.thisDevice) || (b.last_seen > a.last_seen ? 1 : -1));
}

export async function forgetDevice(id: string) {
  const me = await currentAccount();
  if (me) await fsDelete(`users/${me.uid}/devices/${id}`);
}

// ── Sync ───────────────────────────────────────────────────────────────────
export type SyncResult = { theme?: string; personality?: "pulled" | "pushed"; memories: number };

export async function sync(appVersion: string): Promise<SyncResult> {
  const me = await currentAccount();
  if (!me) throw new SignedOut("You're signed out.");
  const uid = me.uid;
  const first = (await AsyncStorage.getItem(KEY_SYNC_UID)) !== uid;
  const result: SyncResult = { memories: 0 };

  const profile = await fsGet(`users/${uid}`);
  await fsSet(`users/${uid}`, { email: me.email, created: profile?.created || utcNow(), updated: utcNow() });

  const dev = await deviceInfo();
  const devPath = `users/${uid}/devices/${dev.id}`;
  const existing = await fsGet(devPath);
  await fsSet(devPath, { name: dev.name, platform: dev.platform, kind: dev.kind, app_version: appVersion,
    last_seen: utcNow(), created: existing?.created || utcNow() });

  // Accent colour. The desktop-only auto-scan value is kept as it is.
  const localTheme = await getTheme();
  const localThemeAt = await getThemeUpdated();
  const remote = await fsGet(`users/${uid}/state/settings`);
  const values = remote?.values || {};
  if (remote && isThemeName(values.ui_theme) && (first || later(remote.updated, localThemeAt))) {
    if (values.ui_theme !== localTheme) result.theme = values.ui_theme;
    await setTheme(values.ui_theme, remote.updated || utcNow());
  } else if (!remote || (values.ui_theme !== localTheme && later(localThemeAt, remote.updated))) {
    await fsSet(`users/${uid}/state/settings`, { values: { scan_interval_min: 0, ...values, ui_theme: localTheme },
      updated: localThemeAt || utcNow() });
  }

  // Personality: presets on the phone, traits on desktop.
  const person = await getPersonality();
  const rp = await fsGet(`users/${uid}/state/personality`);
  let rTraits: Record<string, number> = {};
  try { rTraits = JSON.parse(rp?.traits || "{}"); } catch {}
  const same = !!rp && nearestPreset(rTraits) === person.archetype && (rp.notes || "") === person.notes;
  if (!same) {
    if (rp && (first || later(rp.updated, person.updated))) {
      const next: Personality = { archetype: nearestPreset(rTraits), notes: String(rp.notes || "").slice(0, 800), updated: rp.updated };
      await setPersonality(next);
      result.personality = "pulled";
    } else if (!rp || later(person.updated, rp.updated)) {
      await fsSet(`users/${uid}/state/personality`, {
        traits: JSON.stringify(PRESET_TRAITS[person.archetype] || PRESET_TRAITS.neutral),
        notes: person.notes.slice(0, 4000), updated: person.updated || utcNow() });
      result.personality = "pushed";
    }
  }

  // Memories: read-only copy for the phone's prompts.
  const mems: Memory[] = (await listDocs(`users/${uid}/memories`))
    .filter((m) => !m.deleted && m.category && m.key)
    .map((m) => ({ category: m.category, key: m.key, value: String(m.value || ""), updated: m.updated || "" }))
    .sort((a, b) => (a.category + a.key).localeCompare(b.category + b.key));
  await setMemories(mems);
  result.memories = mems.length;

  await AsyncStorage.setItem(KEY_SYNC_UID, uid);
  await AsyncStorage.setItem(KEY_LAST_SYNC, utcNow());
  return result;
}

export async function lastSync(): Promise<string> {
  return (await AsyncStorage.getItem(KEY_LAST_SYNC)) || "";
}

export async function deleteAccount(password: string) {
  const me = await currentAccount();
  if (!me) throw new SignedOut("You're signed out.");
  await signIn(me.email, password);
  for (const sub of ["memories", "devices", "state"]) {
    for (const d of await listDocs(`users/${me.uid}/${sub}`)) await fsDelete(d._path);
  }
  await fsDelete(`users/${me.uid}`);
  await post(`${AUTH}:delete?key=${API_KEY}`, { idToken: await idToken() });
  await signOut();
  await setMemories([]);
}

/** Memories as a prompt block (same categories desktop uses). */
export function memoryPrompt(mems: Memory[], maxChars = 3000): string {
  const keep = new Set(["profile", "preferences", "user_facts", "notes", "lessons"]);
  const lines: string[] = [];
  let total = 0;
  for (const m of mems) {
    if (!keep.has(m.category)) continue;
    const line = `- ${m.category}/${m.key}: ${m.value}`;
    if (total + line.length > maxChars) break;
    lines.push(line);
    total += line.length + 1;
  }
  return lines.length ? `Known memories/preferences (synced from the user's Lotus account):\n${lines.join("\n")}` : "";
}
