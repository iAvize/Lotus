import AsyncStorage from "@react-native-async-storage/async-storage";
import * as SecureStore from "expo-secure-store";

const KEY_HISTORY = "lotus.chat.history";
const KEY_INSTALL = "lotus.install_id";
const KEY_API = "lotus.gemini_key";
const KEY_THEME = "lotus.theme";
const KEY_PERSONALITY = "lotus.personality";
const KEY_PRIVACY = "lotus.privacy_brokers";

const KEY_THEME_UPDATED = "lotus.theme_updated";
const KEY_SCANS = "lotus.scan_history";
const KEY_LOCK = "lotus.app_lock";
const KEY_MEMORIES = "lotus.synced_memories";
const KEY_ONBOARDED = "lotus.onboarded";

export type Msg = { role: "user" | "assistant"; content: string };
/** `updated` (UTC ISO) is when the user last saved it; used by account sync. */
export type Personality = { archetype: string; notes: string; updated?: string };
export type PrivacyState = Record<string, string>;

export async function loadHistory(): Promise<Msg[]> {
  try {
    const raw = await AsyncStorage.getItem(KEY_HISTORY);
    return raw ? (JSON.parse(raw) as Msg[]) : [];
  } catch {
    return [];
  }
}

export async function saveHistory(msgs: Msg[]): Promise<void> {
  try {
    await AsyncStorage.setItem(KEY_HISTORY, JSON.stringify(msgs.slice(-200)));
  } catch {}
}

export async function getKey(): Promise<string> {
  return (await SecureStore.getItemAsync(KEY_API)) || "";
}

export async function setKey(key: string): Promise<void> {
  if (key.trim()) await SecureStore.setItemAsync(KEY_API, key.trim());
  else await SecureStore.deleteItemAsync(KEY_API);
}

export async function installId(): Promise<string> {
  let id = await AsyncStorage.getItem(KEY_INSTALL);
  if (!id) {
    id = Math.random().toString(16).slice(2, 14);
    await AsyncStorage.setItem(KEY_INSTALL, id);
  }
  return id;
}

export async function getTheme(): Promise<string> {
  return (await AsyncStorage.getItem(KEY_THEME)) || "purple";
}

export async function setTheme(theme: string, updated = new Date().toISOString().slice(0, 19) + "+00:00"): Promise<void> {
  await AsyncStorage.setItem(KEY_THEME, theme);
  await AsyncStorage.setItem(KEY_THEME_UPDATED, updated);
}

export async function getThemeUpdated(): Promise<string> {
  return (await AsyncStorage.getItem(KEY_THEME_UPDATED)) || "";
}

export async function getPersonality(): Promise<Personality> {
  try {
    const raw = await AsyncStorage.getItem(KEY_PERSONALITY);
    if (!raw) return { archetype: "neutral", notes: "" };
    const parsed = JSON.parse(raw);
    return {
      archetype: typeof parsed?.archetype === "string" ? parsed.archetype : "neutral",
      notes: typeof parsed?.notes === "string" ? parsed.notes : "",
      updated: typeof parsed?.updated === "string" ? parsed.updated : "",
    };
  } catch {
    return { archetype: "neutral", notes: "" };
  }
}

export async function setPersonality(personality: Personality): Promise<void> {
  await AsyncStorage.setItem(KEY_PERSONALITY, JSON.stringify(personality));
}

export async function getPrivacyState(): Promise<PrivacyState> {
  try {
    const raw = await AsyncStorage.getItem(KEY_PRIVACY);
    return raw ? (JSON.parse(raw) as PrivacyState) : {};
  } catch {
    return {};
  }
}

export async function setPrivacyState(state: PrivacyState): Promise<void> {
  await AsyncStorage.setItem(KEY_PRIVACY, JSON.stringify(state));
}

async function getJSON<T>(key: string, fallback: T): Promise<T> {
  try {
    const raw = await AsyncStorage.getItem(key);
    return raw ? (JSON.parse(raw) as T) : fallback;
  } catch {
    return fallback;
  }
}

async function setJSON(key: string, value: unknown): Promise<void> {
  await AsyncStorage.setItem(key, JSON.stringify(value));
}

/** One finished scan, kept on the device for the Home dashboard. */
export type ScanRecord = {
  at: string;              // UTC ISO
  kind: "app" | "files" | "github";
  target: string;
  scanned: number;
  findings: number;
  high: number;
  top: { path: string; kind: string; severity: string }[];
};

export async function getScanHistory(): Promise<ScanRecord[]> {
  return getJSON<ScanRecord[]>(KEY_SCANS, []);
}

export async function addScanRecord(record: ScanRecord): Promise<ScanRecord[]> {
  const next = [...(await getScanHistory()), record].slice(-200);
  await setJSON(KEY_SCANS, next);
  return next;
}

export type LockSettings = { enabled: boolean; graceSec: number };

export async function getLockSettings(): Promise<LockSettings> {
  const s = await getJSON<Partial<LockSettings>>(KEY_LOCK, {});
  return { enabled: !!s.enabled, graceSec: typeof s.graceSec === "number" ? s.graceSec : 0 };
}

export async function setLockSettings(s: LockSettings): Promise<void> {
  await setJSON(KEY_LOCK, s);
}

/** Memories pulled from the user's Lotus account (read-only on the phone). */
export type Memory = { category: string; key: string; value: string; updated: string };

export async function getMemories(): Promise<Memory[]> {
  return getJSON<Memory[]>(KEY_MEMORIES, []);
}

export async function setMemories(list: Memory[]): Promise<void> {
  await setJSON(KEY_MEMORIES, list);
}

export async function isOnboarded(): Promise<boolean> {
  return (await AsyncStorage.getItem(KEY_ONBOARDED)) === "1";
}

export async function setOnboarded(): Promise<void> {
  await AsyncStorage.setItem(KEY_ONBOARDED, "1");
}
