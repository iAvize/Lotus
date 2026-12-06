import React, { useCallback, useEffect, useMemo, useRef, useState } from "react";
import {
  ActivityIndicator,
  Alert,
  AppState,
  BackHandler,
  FlatList,
  Keyboard,
  KeyboardAvoidingView,
  Linking,
  Platform,
  Pressable,
  SafeAreaView,
  ScrollView,
  StatusBar,
  StyleSheet,
  Switch,
  Text,
  TextInput,
  View,
} from "react-native";
import AsyncStorage from "@react-native-async-storage/async-storage";
import { LinearGradient } from "expo-linear-gradient";
import { generateReply } from "./gemini";
import * as Clipboard from "expo-clipboard";
import * as Updates from "expo-updates";
import { SafeAreaProvider, useSafeAreaInsets } from "react-native-safe-area-context";
import { ARCHETYPES, voicePrompt } from "./personality";
import { PATCH_NOTES } from "./patchNotes";
import {
  BROKERS,
  Finding,
  ScanReport,
  StorageReport,
  auditAppStorage,
  breachCheck,
  formatBytes,
  nextPrivacyStatus,
  pickAndScan,
  pickStorageAudit,
  scanAppStorage,
  scanGitHubRepo,
} from "./security";
import {
  LockSettings,
  Memory,
  Msg,
  Personality,
  PrivacyState,
  ScanRecord,
  addScanRecord,
  getKey,
  getLockSettings,
  getMemories,
  getPersonality,
  getPrivacyState,
  getScanHistory,
  getTheme,
  installId,
  isOnboarded,
  loadHistory,
  saveHistory,
  setKey,
  setLockSettings,
  setOnboarded,
  setPersonality,
  setPrivacyState,
  setTheme,
} from "./store";
import { PALETTES, Palette, THEME_NAMES, ThemeName, isThemeName } from "./theme";
import { GRACE_CHOICES, LockCapability, authenticate, capability } from "./lock";
import * as cloud from "./cloud";
import { ago, dailySeries, protections, recentAlerts, weekStats } from "./insights";
import { Bars, Card, CardTitle, GhostButton, GradButton, ListRow, NodeRing, Pill, Reactor, Row, Stat, Sub } from "./ui";

const VERSION = "0.1.0-beta.21";
const AI_STUDIO_URL = "https://aistudio.google.com/apikey";
const SUPPORT_EMAIL = "bizwithavize@outlook.com";
const REPORT_ENDPOINT = `https://formsubmit.co/ajax/${SUPPORT_EMAIL}`;
const SYNC_EVERY_MS = 15 * 60 * 1000;
const SYNCS =
  "Syncs: accent colour, personality, memories from desktop (read-only on the phone) and your device list. " +
  "Never syncs: your Gemini key, chats, scans, the privacy tracker or the app lock.";

type Tab = "home" | "ask" | "scan" | "privacy" | "more";
type SubPage = "" | "personality" | "account" | "security" | "settings" | "patches" | "support";
type GithubReport = ScanReport & { repo?: string; branch?: string; truncated?: boolean };
type BreachResult = { breaches: string[]; pastes: number } | { error: string } | null;
type Account = { uid: string; email: string } | null;

const TABS: { id: Tab; icon: string; label: string }[] = [
  { id: "home", icon: "⌂", label: "Home" },
  { id: "ask", icon: "✦", label: "Ask" },
  { id: "scan", icon: "◎", label: "Scan" },
  { id: "privacy", icon: "◉", label: "Privacy" },
  { id: "more", icon: "≡", label: "More" },
];

const MORE: { id: Exclude<SubPage, "">; title: string; detail: string }[] = [
  { id: "account", title: "Account", detail: "Optional sign-in and sync" },
  { id: "security", title: "App lock", detail: "Face ID, Touch ID or fingerprint" },
  { id: "personality", title: "Personality", detail: "How Lotus talks to you" },
  { id: "settings", title: "Settings", detail: "Gemini key, accent colour, chat history" },
  { id: "patches", title: "Patch notes", detail: "What changed in each update" },
  { id: "support", title: "Support", detail: "Report an error or send feedback" },
];

const SEV_ORDER: Record<string, number> = { high: 0, medium: 1, low: 2 };

export default function App() {
  return <SafeAreaProvider><LotusApp /></SafeAreaProvider>;
}

function LotusApp() {
  // Android 15+ draws edge to edge: pad the tab bar by the gesture/nav bar inset.
  const insets = useSafeAreaInsets();
  // ── state ────────────────────────────────────────────────────────────────
  const [ready, setReady] = useState(false);
  const [onboarding, setOnboarding] = useState(false);
  const [tab, setTab] = useState<Tab>("home");
  const [sub, setSub] = useState<SubPage>("");
  const [msgs, setMsgs] = useState<Msg[]>([]);
  const [draft, setDraft] = useState("");
  const [thinking, setThinking] = useState(false);
  const [key, setKeyState] = useState("");
  const [keyDraft, setKeyDraft] = useState("");
  const [iid, setIid] = useState("");
  const [themeName, setThemeName] = useState<ThemeName>("purple");
  const [person, setPerson] = useState<Personality>({ archetype: "neutral", notes: "" });
  const [personSaved, setPersonSaved] = useState("");
  const [privacyState, setPrivacyStateLocal] = useState<PrivacyState>({});
  const [scans, setScans] = useState<ScanRecord[]>([]);
  const [scanReport, setScanReport] = useState<ScanReport | null>(null);
  const [storageReport, setStorageReport] = useState<StorageReport | null>(null);
  const [storageBusy, setStorageBusy] = useState(false);
  const [storageProgress, setStorageProgress] = useState("");
  const [scanBusy, setScanBusy] = useState(false);
  const [scanProgress, setScanProgress] = useState("");
  const [githubInput, setGithubInput] = useState("");
  const [githubReport, setGithubReport] = useState<GithubReport | null>(null);
  const [githubBusy, setGithubBusy] = useState(false);
  const [privacyEmail, setPrivacyEmail] = useState("");
  const [breach, setBreach] = useState<BreachResult>(null);
  const [privacyBusy, setPrivacyBusy] = useState(false);
  const [lastError, setLastError] = useState("");
  const [reportOpen, setReportOpen] = useState(false);
  const [reportDraft, setReportDraft] = useState("");
  const [reportStatus, setReportStatus] = useState("");
  const [updateReady, setUpdateReady] = useState(false);
  const [updateChecked, setUpdateChecked] = useState(false);
  const [updLog, setUpdLog] = useState("");
  const [kbHeight, setKbHeight] = useState(0);
  // lock
  const [lockSettings, setLockSettingsState] = useState<LockSettings>({ enabled: false, graceSec: 0 });
  const [lockCap, setLockCap] = useState<LockCapability>({ available: false, biometric: false, label: "device passcode" });
  const [locked, setLocked] = useState(false);
  const [lockMsg, setLockMsg] = useState("");
  // account
  const [account, setAccount] = useState<Account>(null);
  const [mems, setMems] = useState<Memory[]>([]);
  const [lastSyncAt, setLastSyncAt] = useState("");
  const [syncBusy, setSyncBusy] = useState(false);
  const [syncMsg, setSyncMsg] = useState("");
  const [devices, setDevices] = useState<cloud.Device[]>([]);
  const [deletePw, setDeletePw] = useState("");

  const listRef = useRef<FlatList>(null);
  const lockRef = useRef({ enabled: false, grace: 0, bgAt: 0, authing: false, locked: false });
  const syncTimer = useRef<ReturnType<typeof setTimeout> | null>(null);
  const syncing = useRef(false);

  const C = PALETTES[themeName] || PALETTES.purple;
  const styles = useMemo(() => createStyles(C), [C]);

  useEffect(() => {
    lockRef.current.enabled = lockSettings.enabled;
    lockRef.current.grace = lockSettings.graceSec;
  }, [lockSettings]);
  useEffect(() => { lockRef.current.locked = locked; }, [locked]);

  // ── updates ──────────────────────────────────────────────────────────────
  // Check, fetch, and offer restart for an OTA update. Retries with backoff so a
  // slow or flaky network (service data) doesn't leave the app stale until the
  // next launch, and re-runs on foreground for the same reason.
  const checkForUpdates = useCallback(async (attempt = 1) => {
    if (!Updates.isEnabled) return;
    try {
      const check = await Updates.checkForUpdateAsync();
      if (check.isAvailable) {
        const fetched = await Updates.fetchUpdateAsync();
        const fetchedId = (fetched.isNew && fetched.manifest?.id) || "";
        const seenId = (await AsyncStorage.getItem("lotus:seen_update")) || "";
        // Offer the restart banner once per update id. Native launch-wait
        // applies it on the next cold start regardless, so never re-prompt —
        // that prevents banner loops if a restart lands on embedded again.
        if (fetched.isNew && fetchedId && fetchedId !== seenId) {
          await AsyncStorage.setItem("lotus:seen_update", fetchedId);
          setUpdateReady(true);
        }
      }
      setUpdateChecked(true);
    } catch {
      if (attempt < 4) setTimeout(() => checkForUpdates(attempt + 1), 8000 * attempt);
    }
  }, []);

  // ── lock ─────────────────────────────────────────────────────────────────
  const tryUnlock = useCallback(async () => {
    if (lockRef.current.authing) return;
    lockRef.current.authing = true;
    setLockMsg("");
    const r = await authenticate("Unlock Lotus");
    lockRef.current.authing = false;
    if (r.ok) {
      lockRef.current.bgAt = 0;
      setLocked(false);
    } else if (r.error && !/cancel/.test(r.error)) {
      setLockMsg("Couldn't verify it's you. Try again.");
    }
  }, []);

  const changeLock = useCallback(async (next: LockSettings) => {
    if (next.enabled !== lockSettings.enabled) {
      const cap = await capability();
      setLockCap(cap);
      if (next.enabled && !cap.available) {
        Alert.alert("Set a device passcode first", "App lock uses Face ID, Touch ID, fingerprint or your device passcode. This device has none set up.");
        return false;
      }
      lockRef.current.authing = true;
      const r = await authenticate(next.enabled ? "Turn on app lock" : "Turn off app lock");
      lockRef.current.authing = false;
      if (!r.ok) return false;
    }
    setLockSettingsState(next);
    await setLockSettings(next);
    return true;
  }, [lockSettings.enabled]);

  // ── account sync ─────────────────────────────────────────────────────────
  const runSync = useCallback(async (manual = false) => {
    if (syncing.current) return;
    const me = await cloud.currentAccount();
    if (!me) return;
    syncing.current = true;
    setSyncBusy(true);
    try {
      const r = await cloud.sync(VERSION);
      if (r.theme && isThemeName(r.theme)) setThemeName(r.theme);
      if (r.personality === "pulled") setPerson(await getPersonality());
      setMems(await getMemories());
      setLastSyncAt(await cloud.lastSync());
      setSyncMsg(manual ? `Synced. ${r.memories} memor${r.memories === 1 ? "y" : "ies"} from your account.` : "");
    } catch (e: any) {
      if (e instanceof cloud.SignedOut) setAccount(null);
      setSyncMsg(String(e?.message || e));
      if (!(e instanceof cloud.AccountError)) setLastError(`sync: ${e?.message || e}`);
    } finally {
      syncing.current = false;
      setSyncBusy(false);
    }
  }, []);

  const syncSoon = useCallback(() => {
    if (syncTimer.current) clearTimeout(syncTimer.current);
    syncTimer.current = setTimeout(() => { runSync(); }, 1500);
  }, [runSync]);

  // ── startup ──────────────────────────────────────────────────────────────
  useEffect(() => {
    (async () => {
      setMsgs(await loadHistory());
      setIid(await installId());
      const k = await getKey();
      setKeyState(k);
      setKeyDraft(k);
      const t = await getTheme();
      if (isThemeName(t)) setThemeName(t);
      setPerson(await getPersonality());
      setPrivacyStateLocal(await getPrivacyState());
      setScans(await getScanHistory());
      setMems(await getMemories());
      setLockCap(await capability());
      const ls = await getLockSettings();
      setLockSettingsState(ls);
      lockRef.current.enabled = ls.enabled;
      lockRef.current.grace = ls.graceSec;
      const me = await cloud.currentAccount();
      setAccount(me);
      setLastSyncAt(await cloud.lastSync());
      if (!(await isOnboarded())) {
        if (k) await setOnboarded(); // existing install: skip the welcome flow
        else setOnboarding(true);
      }
      if (ls.enabled) setLocked(true);
      setReady(true);
      if (ls.enabled && AppState.currentState === "active") tryUnlock();
      if (me) setTimeout(() => runSync(), 3000);
    })();
    const showEvt = Platform.OS === "ios" ? "keyboardWillShow" : "keyboardDidShow";
    const hideEvt = Platform.OS === "ios" ? "keyboardWillHide" : "keyboardDidHide";
    const kbShow = Keyboard.addListener(showEvt, (e) => setKbHeight(e.endCoordinates.height));
    const kbHide = Keyboard.addListener(hideEvt, () => setKbHeight(0));
    const appState = AppState.addEventListener("change", async (s) => {
      const L = lockRef.current;
      if (s === "background" && L.enabled && !L.authing && !L.locked) {
        L.bgAt = Date.now();
        if (L.grace === 0) setLocked(true); // the app switcher shows the lock screen
      }
      if (s === "active") {
        checkForUpdates();
        if (L.enabled && !L.authing) {
          if (L.locked) tryUnlock();
          else if (L.bgAt && Date.now() - L.bgAt >= L.grace * 1000) {
            setLocked(true);
            tryUnlock();
          }
          if (!L.locked) L.bgAt = 0;
        }
        const last = Date.parse(await cloud.lastSync()) || 0;
        if (Date.now() - last > SYNC_EVERY_MS) runSync();
      }
    });
    if (Updates.isEnabled) {
      Updates.readLogEntriesAsync(86400000)
        .then((entries) => {
          const tail = entries.slice(-8)
            .map((e: any) => `${e.code || ""}:${String(e.message || "").slice(0, 90)}`)
            .join(" | ");
          if (tail) setUpdLog(tail);
        })
        .catch(() => {});
      checkForUpdates();
    }
    return () => { kbShow.remove(); kbHide.remove(); appState.remove(); };
  }, [checkForUpdates, tryUnlock, runSync]);

  // Android hardware back: More sub-page → More → Home → exit.
  useEffect(() => {
    if (Platform.OS !== "android") return;
    const h = BackHandler.addEventListener("hardwareBackPress", () => {
      if (sub) { setSub(""); return true; }
      if (tab !== "home") { setTab("home"); return true; }
      return false;
    });
    return () => h.remove();
  }, [tab, sub]);

  useEffect(() => {
    if (sub === "account" && account) cloud.devices().then(setDevices).catch(() => {});
  }, [sub, account, lastSyncAt]);

  // ── helpers ──────────────────────────────────────────────────────────────
  const openLink = useCallback((url: string) => { Linking.openURL(url).catch(() => {}); }, []);
  const go = useCallback((t: Tab, s: SubPage = "") => { setTab(t); setSub(s); }, []);

  const diagnostics = useCallback(() => [
    `Lotus ${VERSION}`,
    `Platform: ${Platform.OS} ${Platform.Version ?? "unknown"}`,
    `Install: ${iid || "…"}`,
    `Section: ${tab}${sub ? "/" + sub : ""}`,
    `Update: ${Updates.isEmbeddedLaunch ? "embedded" : "ota:" + (Updates.updateId || "?")}`,
    `Runtime: ${Updates.runtimeVersion || "?"}`,
    `App lock: ${lockSettings.enabled ? "on" : "off"} · Account: ${account ? "signed in" : "none"}`,
    Updates.isEmergencyLaunch ? `Emergency: ${Updates.emergencyLaunchReason || "?"}` : "",
    updLog ? `Updates log: ${updLog}` : "",
    lastError ? `Last error: ${lastError}` : "",
  ].filter(Boolean).join("\n"), [iid, lastError, tab, sub, updLog, lockSettings.enabled, account]);

  const feedbackMailto = useCallback(() => {
    const body = `${diagnostics()}\n\nWhat happened?\n\nScreenshot/video: attach before sending — tap the paperclip in Mail. Lotus cannot attach files directly.\n\n`;
    return `mailto:${SUPPORT_EMAIL}?subject=${encodeURIComponent(`Lotus Beta feedback (v${VERSION})`)}&body=${encodeURIComponent(body)}`;
  }, [diagnostics]);

  const sendReport = useCallback(() => {
    const body = `${diagnostics()}\n\n---- pasted error/crash report ----\n${reportDraft.trim() || "(none pasted)"}`;
    // Fire in the background — the UI confirms immediately; the request can
    // take seconds on the mail relay and nobody should wait on it.
    setReportStatus("Queued — sending in the background.");
    setReportDraft("");
    setReportOpen(false);
    fetch(REPORT_ENDPOINT, {
      method: "POST",
      headers: {
        "Content-Type": "application/json",
        Accept: "application/json",
        Origin: "https://github.com",
        Referer: "https://github.com/iAvize/Lotus",
      },
      body: JSON.stringify({ _subject: `Lotus Beta crash report (v${VERSION})`, _captcha: "false", message: body }),
    }).then(async (res) => {
      const data = await res.json().catch(() => ({}));
      setReportStatus(res.ok && String(data.success) === "true"
        ? "Sent — the developer will review it as soon as possible."
        : "Couldn't send — try again, or use Copy diagnostics and email it via Feedback.");
    }).catch(() => {
      setReportStatus("Couldn't send — check your connection, or use Copy diagnostics and email it via Feedback.");
    });
  }, [reportDraft, diagnostics]);

  const copyDiagnostics = useCallback(async () => {
    try {
      await Clipboard.setStringAsync(diagnostics());
      Alert.alert("Copied", "Diagnostics copied — paste into feedback or report.");
    } catch {
      Alert.alert("Copy failed", "Could not copy diagnostics.");
    }
  }, [diagnostics]);

  const send = useCallback(async () => {
    const text = draft.trim();
    if (!text || thinking) return;
    if (!key) { go("more", "settings"); return; }
    const next: Msg[] = [...msgs, { role: "user", content: text }];
    setMsgs(next);
    setDraft("");
    setThinking(true);
    try {
      const memBlock = cloud.memoryPrompt(mems);
      const voice = voicePrompt(person) + (memBlock ? `\n\n${memBlock}` : "");
      const reply = await generateReply(key, next, voice);
      const updated: Msg[] = [...next, { role: "assistant", content: reply }];
      setMsgs(updated);
      saveHistory(updated);
    } catch (e: any) {
      setLastError(`chat: ${e?.message || e}`);
      const updated: Msg[] = [...next, { role: "assistant", content: `I hit an error: ${e?.message || e}` }];
      setMsgs(updated);
      saveHistory(updated);
    } finally {
      setThinking(false);
      if (Platform.OS === "android") Keyboard.dismiss();
    }
  }, [draft, thinking, key, msgs, person, mems, go]);

  const saveKey = useCallback(async (value = keyDraft) => {
    await setKey(value);
    setKeyState(value.trim());
    setKeyDraft(value.trim());
  }, [keyDraft]);

  const clearHistory = useCallback(() => {
    Alert.alert("Clear chat?", "Wipes the on-device conversation history.", [
      { text: "Cancel", style: "cancel" },
      { text: "Clear", style: "destructive", onPress: () => { setMsgs([]); saveHistory([]); } },
    ]);
  }, []);

  const chooseTheme = useCallback((t: ThemeName) => {
    setThemeName(t);
    setTheme(t).then(() => { if (account) syncSoon(); }).catch(() => {});
  }, [account, syncSoon]);

  const savePerson = useCallback(async (p: Personality = person) => {
    const next = { archetype: p.archetype || "neutral", notes: p.notes.slice(0, 800), updated: cloud.utcNow() };
    setPerson(next);
    await setPersonality(next);
    setPersonSaved("Saved.");
    if (account) syncSoon();
  }, [person, account, syncSoon]);

  const record = useCallback(async (kind: ScanRecord["kind"], target: string, r: ScanReport) => {
    if (!r.scanned && !r.findings.length && r.errors?.length) return; // failed outright: nothing to record
    const top = [...r.findings]
      .sort((a, b) => (SEV_ORDER[a.severity] ?? 3) - (SEV_ORDER[b.severity] ?? 3))
      .slice(0, 10)
      .map((f) => ({ path: f.path, kind: f.kind, severity: f.severity }));
    setScans(await addScanRecord({
      at: cloud.utcNow(), kind, target, scanned: r.scanned, findings: r.findings.length,
      high: r.findings.filter((f) => f.severity === "high").length, top,
    }));
  }, []);

  const runFilesScan = useCallback(async (kind: "app" | "pick") => {
    setScanBusy(true);
    setScanProgress(kind === "app" ? "Scanning app storage…" : "Opening Files picker…");
    setScanReport(null);
    try {
      const report = kind === "app" ? await scanAppStorage(setScanProgress) : await pickAndScan(setScanProgress);
      setScanReport(report);
      if (report) await record(kind === "app" ? "app" : "files", kind === "app" ? "App storage" : "Picked files", report);
      else setScanProgress("No files selected.");
    } catch (e: any) {
      setLastError(`files scan: ${e?.message || e}`);
      setScanReport({ scanned: 0, skipped: 0, findings: [], quarantined: 0, errors: [e?.message || String(e)] });
    } finally {
      setScanBusy(false);
      setScanProgress("");
    }
  }, [record]);

  const runStorageAudit = useCallback(async (kind: "app" | "pick") => {
    setStorageBusy(true);
    setStorageProgress(kind === "app" ? "Measuring Lotus storage…" : "Opening Files picker…");
    setStorageReport(null);
    try {
      const report = kind === "app" ? await auditAppStorage(setStorageProgress) : await pickStorageAudit(setStorageProgress);
      setStorageReport(report);
      if (!report) setStorageProgress("No files selected.");
    } catch (e: any) {
      setLastError(`storage audit: ${e?.message || e}`);
      setStorageReport({ deviceTotal: undefined, deviceFree: undefined, roots: [], picked: [], largest: [], errors: [e?.message || String(e)], note: "Storage audit failed." });
    } finally {
      setStorageBusy(false);
      setStorageProgress("");
    }
  }, []);

  const openSystemSettings = useCallback((path: string) => {
    if (Platform.OS === "android") {
      Linking.openSettings().catch(() => Alert.alert("Open Settings", "Open Settings → Apps → Lotus Beta manually."));
      return;
    }
    Linking.openURL(`App-Prefs:${path}`).catch(() => {
      Linking.openURL("App-Prefs:").catch(() => Alert.alert("Open Settings", "Go to Settings → General → iPhone Storage manually."));
    });
  }, []);

  const runGithubScan = useCallback(async () => {
    if (!githubInput.trim() || githubBusy) return;
    setGithubBusy(true);
    setScanProgress("Scanning GitHub repo…");
    setGithubReport(null);
    try {
      const report = await scanGitHubRepo(githubInput, setScanProgress);
      setGithubReport(report);
      await record("github", report.repo || githubInput.trim(), report);
    } catch (e: any) {
      setLastError(`github scan: ${e?.message || e}`);
      setGithubReport({ scanned: 0, skipped: 0, findings: [], quarantined: 0, errors: [e?.message || String(e)] });
    } finally {
      setGithubBusy(false);
      setScanProgress("");
    }
  }, [githubInput, githubBusy, record]);

  const checkBreaches = useCallback(async () => {
    if (privacyBusy) return;
    setPrivacyBusy(true);
    setBreach(null);
    setBreach(await breachCheck(privacyEmail));
    setPrivacyBusy(false);
  }, [privacyEmail, privacyBusy]);

  const cycleBroker = useCallback(async (name: string) => {
    const next = { ...privacyState };
    next[name] = nextPrivacyStatus(next[name] || "not_started");
    setPrivacyStateLocal(next);
    await setPrivacyState(next);
  }, [privacyState]);

  const onSignedIn = useCallback((me: Account) => {
    setAccount(me);
    setSyncMsg("");
    setTimeout(() => runSync(true), 200);
  }, [runSync]);

  const signOut = useCallback(() => {
    Alert.alert("Sign out?", "Your data on this phone stays. Syncing stops until you sign in again.", [
      { text: "Cancel", style: "cancel" },
      { text: "Sign out", style: "destructive", onPress: async () => { await cloud.signOut(); setAccount(null); setDevices([]); setSyncMsg(""); } },
    ]);
  }, []);

  const deleteAccount = useCallback(() => {
    if (!deletePw) { setSyncMsg("Enter your password to delete the account."); return; }
    Alert.alert("Delete account?", "This deletes your Lotus account and everything synced to it on every device. Data stored on this phone stays. This can't be undone.", [
      { text: "Cancel", style: "cancel" },
      { text: "Delete", style: "destructive", onPress: async () => {
        setSyncBusy(true);
        try {
          await cloud.deleteAccount(deletePw);
          setAccount(null); setDevices([]); setMems([]); setDeletePw("");
          setSyncMsg("Account deleted.");
        } catch (e: any) {
          setSyncMsg(String(e?.message || e));
        } finally {
          setSyncBusy(false);
        }
      } },
    ]);
  }, [deletePw]);

  const forgetDevice = useCallback((d: cloud.Device) => {
    Alert.alert(`Forget ${d.name}?`, "It's removed from this list. If it is still signed in, it reappears on its next sync.", [
      { text: "Cancel", style: "cancel" },
      { text: "Forget", style: "destructive", onPress: async () => {
        try { await cloud.forgetDevice(d.id); setDevices(await cloud.devices()); } catch (e: any) { setSyncMsg(String(e?.message || e)); }
      } },
    ]);
  }, []);

  // ── render pieces ────────────────────────────────────────────────────────
  const sevColor = (s: string) => (s === "high" ? C.danger : s === "medium" ? C.warning : C.info);
  const renderFinding = (f: Finding | { path: string; kind: string; severity: string; detail?: string }, i: number) => (
    <View key={`${f.path}-${i}`} style={styles.finding}>
      <View style={[styles.sevDot, { backgroundColor: sevColor(f.severity) }]} />
      <View style={{ flex: 1 }}>
        <Text style={[styles.findingKind, { color: sevColor(f.severity) }]}>{f.severity.toUpperCase()} · {f.kind}</Text>
        <Text style={styles.findingPath} numberOfLines={2}>{f.path}</Text>
        {"detail" in f && f.detail ? <Text style={styles.findingDetail}>{f.detail}</Text> : null}
      </View>
    </View>
  );

  const reportSummary = (r: ScanReport | GithubReport | null) => {
    if (!r) return null;
    return (
      <View style={styles.reportBox}>
        <Row style={{ marginBottom: 6 }}>
          <Pill C={C} text={`${r.scanned} scanned`} />
          <Pill C={C} text={`${r.findings.length} findings`} tone={r.findings.length ? "warning" : "success"} />
          {r.quarantined ? <Pill C={C} text={`${r.quarantined} quarantined`} tone="danger" /> : null}
          {r.skipped ? <Pill C={C} text={`${r.skipped} skipped`} tone="muted" /> : null}
        </Row>
        {"repo" in r && r.repo ? <Text style={styles.reportText}>{r.repo}@{r.branch}{r.truncated ? " · tree truncated" : ""}</Text> : null}
        {r.note ? <Text style={styles.reportText}>{r.note}</Text> : null}
        {r.errors?.length ? <Text style={styles.reportText}>errors: {r.errors.join("; ")}</Text> : null}
      </View>
    );
  };

  const storageSummary = (r: StorageReport | null) => {
    if (!r) return null;
    return (
      <View style={styles.reportBox}>
        <Text style={styles.reportText}>device total {formatBytes(r.deviceTotal)} · free {formatBytes(r.deviceFree)}</Text>
        {r.roots.map((root) => <Text key={root.path} style={styles.reportText}>• {root.label}: {formatBytes(root.size)} · {root.files} files</Text>)}
        {!!r.picked.length && <Text style={styles.reportText}>picked items: {r.picked.length}</Text>}
        {r.picked.slice(0, 12).map((item, i) => <Text key={`${item.path}-${i}`} style={styles.reportText}>• {item.name}: {formatBytes(item.size)}</Text>)}
        {!!r.largest.length && <Text style={styles.reportText}>largest Lotus files</Text>}
        {r.largest.slice(0, 10).map((item, i) => <Text key={`${item.path}-${i}`} style={styles.reportText}>• {item.name}: {formatBytes(item.size)}</Text>)}
        {r.note ? <Text style={styles.reportText}>{r.note}</Text> : null}
        {r.errors.length ? <Text style={styles.reportText}>errors: {r.errors.join("; ")}</Text> : null}
      </View>
    );
  };

  const Header = ({ title, subtitle, back, right }: { title: string; subtitle?: string; back?: boolean; right?: React.ReactNode }) => (
    <View style={styles.header}>
      {back ? (
        <Pressable onPress={() => setSub("")} hitSlop={12} accessibilityRole="button" accessibilityLabel="Back" style={{ marginRight: 10 }}>
          <Text style={{ color: C.glow, fontSize: 26, marginTop: -4 }}>‹</Text>
        </Pressable>
      ) : null}
      <View style={{ flex: 1 }}>
        <Text style={styles.title}>{title}</Text>
        {subtitle ? <Text style={styles.subtitle}>{subtitle}</Text> : null}
      </View>
      {right}
    </View>
  );

  // ── screens ──────────────────────────────────────────────────────────────
  const updateState = updateReady ? "ready" : updateChecked ? "current" : "unknown";
  const prot = protections({ hasKey: !!key, lockOn: lockSettings.enabled, scans, updateState });
  const lit = prot.filter((p) => p.ok).length;
  const stats = weekStats(scans, privacyState);
  const alerts = recentAlerts(scans);
  const lastScan = scans[scans.length - 1];

  const homeScreen = (
    <ScrollView contentContainerStyle={styles.pad}>
      <View style={styles.hero}>
        <Reactor C={C} size={86} />
        <View style={{ flex: 1, marginLeft: 14 }}>
          <Text style={styles.heroKicker}>LOTUS · MOBILE BETA</Text>
          <Text style={styles.heroTitle}>{lit === prot.length ? "All protections on" : `${prot.length - lit} thing${prot.length - lit === 1 ? "" : "s"} to check`}</Text>
          <Text style={styles.subtitle}>{lastScan ? `Last scan ${ago(lastScan.at)}` : "No scans yet"}</Text>
        </View>
      </View>

      <Card C={C}>
        <CardTitle C={C} title="Protection" />
        <View style={{ alignItems: "center", marginBottom: 8 }}>
          <NodeRing C={C} total={prot.length} lit={lit} />
        </View>
        {prot.map((p) => (
          <View key={p.id} style={styles.protRow}>
            <View style={[styles.protDot, { backgroundColor: p.ok ? C.success : C.surfaceHi, borderColor: p.ok ? C.success : C.borderStrong }]} />
            <View style={{ flex: 1 }}>
              <Text style={styles.protLabel}>{p.label}</Text>
              <Text style={styles.protDetail}>{p.detail}</Text>
            </View>
            {!p.ok && p.id === "lock" ? <Pill C={C} text="Set up" /> : null}
          </View>
        ))}
        {!lockSettings.enabled ? <GhostButton C={C} label="Turn on app lock" onPress={() => go("more", "security")} style={{ marginTop: 8, marginBottom: 0 }} /> : null}
      </Card>

      <Row style={{ marginBottom: 12 }}>
        <Stat C={C} value={String(stats.files)} label="Files scanned · 7 days" />
        <Stat C={C} value={String(stats.findings)} label="Findings · 7 days" />
        <Stat C={C} value={String(stats.scans)} label="Scans · 7 days" />
        <Stat C={C} value={`${stats.brokersDone}/${stats.brokersTotal}`} label="Broker opt-outs confirmed" />
      </Row>

      <Card C={C}>
        <CardTitle C={C} title="Files scanned" right={<Pill C={C} text="7 days" tone="muted" />} />
        <Bars C={C} data={dailySeries(scans)} />
      </Card>

      <Card C={C}>
        <CardTitle C={C} title="Recent alerts" right={alerts.length ? <Pill C={C} text={String(alerts.length)} tone="warning" /> : undefined} />
        {alerts.length ? alerts.map((a, i) => (
          <View key={i} style={styles.finding}>
            <View style={[styles.sevDot, { backgroundColor: sevColor(a.severity) }]} />
            <View style={{ flex: 1 }}>
              <Text style={[styles.findingKind, { color: sevColor(a.severity) }]}>{a.severity.toUpperCase()} · {a.kind}</Text>
              <Text style={styles.findingPath} numberOfLines={1}>{a.path}</Text>
              <Text style={styles.findingDetail}>{a.source} · {ago(a.at)}</Text>
            </View>
          </View>
        )) : <Sub C={C} style={{ marginBottom: 0 }}>No high or medium findings from your scans.</Sub>}
      </Card>

      <Row>
        <GradButton C={C} label="Scan app storage" onPress={() => { go("scan"); runFilesScan("app"); }} style={{ flex: 1 }} disabled={scanBusy} />
        <GhostButton C={C} label="Ask Lotus" onPress={() => go("ask")} style={{ flex: 1 }} />
      </Row>
    </ScrollView>
  );

  const askInner = (
    <>
      <FlatList
        ref={listRef}
        style={{ flex: 1 }}
        contentContainerStyle={{ padding: 14, paddingBottom: 8, flexGrow: 1 }}
        data={msgs}
        keyExtractor={(_, i) => String(i)}
        renderItem={({ item }) => (
          <View style={[styles.msg, item.role === "user" ? styles.user : styles.lotus]}>
            {item.role === "assistant" ? <Text style={styles.msgWho}>Lotus</Text> : null}
            <Text style={styles.msgText} selectable>{item.content}</Text>
          </View>
        )}
        onContentSizeChange={() => listRef.current?.scrollToEnd({ animated: true })}
        ListEmptyComponent={
          <View style={{ flex: 1, alignItems: "center", justifyContent: "center", paddingVertical: 40 }}>
            <Reactor C={C} size={110} />
            <Text style={[styles.heroTitle, { marginTop: 18 }]}>Ask Lotus</Text>
            <Text style={[styles.subtitle, { textAlign: "center", marginTop: 4 }]}>Security, code, logs or your systems.{"\n"}{key ? "" : "Add a Gemini key in Settings first."}</Text>
          </View>
        }
        ListFooterComponent={thinking ? <Text style={styles.thinking}>Lotus is typing…</Text> : undefined}
      />
      <View style={styles.composer}>
        <TextInput style={styles.composerInput} placeholder="Message Lotus…" placeholderTextColor={C.dim} value={draft} onChangeText={setDraft} multiline editable={!thinking} />
        <Pressable onPress={send} disabled={thinking || !draft.trim()} accessibilityRole="button" accessibilityLabel="Send"
          style={{ marginLeft: 8, opacity: thinking || !draft.trim() ? 0.45 : 1 }}>
          <LinearGradient colors={[C.accentFrom, C.accentTo]} style={styles.sendBtn}>
            <Text style={styles.sendText}>➤</Text>
          </LinearGradient>
        </Pressable>
      </View>
    </>
  );
  // Android 16 edge-to-edge no longer resizes the window for the keyboard, so
  // pad by the reported keyboard height there. iOS uses the avoiding view
  // around the whole body (see the root render).
  const askScreen = (
    <View style={{ flex: 1, paddingBottom: Platform.OS === "android" ? kbHeight : 0 }}>
      <View style={{ paddingHorizontal: 16, paddingTop: 16 }}>
        <Header title="Ask" subtitle={mems.length ? `Using ${mems.length} synced memories` : "Cybersecurity assistant"}
          right={msgs.length ? <Pressable onPress={clearHistory} hitSlop={10}><Text style={styles.headerAction}>Clear</Text></Pressable> : undefined} />
      </View>
      {askInner}
    </View>
  );

  const scanScreen = (
    <ScrollView contentContainerStyle={styles.pad} keyboardShouldPersistTaps="handled">
      <Header title="Scan" subtitle="Files, storage and GitHub repos" />
      <Card C={C}>
        <CardTitle C={C} title="Files" />
        <Sub C={C}>Scan Lotus's app storage, or pick files from the Files app. Suspicious app files are quarantined inside Lotus storage, never deleted.</Sub>
        <GradButton C={C} label={scanBusy ? "Scanning…" : "Scan app storage"} onPress={() => runFilesScan("app")} disabled={scanBusy} />
        <GhostButton C={C} label="Pick files to scan" onPress={() => runFilesScan("pick")} disabled={scanBusy} />
        {!!scanProgress && <Text style={styles.progress}>{scanProgress}</Text>}
        {reportSummary(scanReport)}
        {(scanReport?.findings || []).slice(0, 80).map(renderFinding)}
      </Card>

      <Card C={C}>
        <CardTitle C={C} title="GitHub repo" />
        <Sub C={C}>Read-only scan of a public repo for exposed secrets and risky code patterns.</Sub>
        <TextInput style={styles.input} placeholder="owner/repo or github.com URL" placeholderTextColor={C.dim} value={githubInput} onChangeText={setGithubInput} autoCapitalize="none" autoCorrect={false} />
        <GradButton C={C} label={githubBusy ? "Scanning…" : "Scan repo"} onPress={runGithubScan} disabled={githubBusy || !githubInput.trim()} />
        {reportSummary(githubReport)}
        {(githubReport?.findings || []).slice(0, 40).map(renderFinding)}
      </Card>

      <Card C={C}>
        <CardTitle C={C} title="Storage audit" />
        <Sub C={C}>See how much space Lotus and picked files use. Phones don't let apps list or remove other apps.</Sub>
        <Row>
          <GhostButton C={C} label="Audit Lotus storage" onPress={() => runStorageAudit("app")} disabled={storageBusy} style={{ flexGrow: 1 }} />
          <GhostButton C={C} label="Audit picked files" onPress={() => runStorageAudit("pick")} disabled={storageBusy} style={{ flexGrow: 1 }} />
        </Row>
        <Row>
          <GhostButton C={C} label={Platform.OS === "android" ? "App settings" : "iPhone Storage"} onPress={() => openSystemSettings("General&path=STORAGE")} style={{ flexGrow: 1 }} />
          <GhostButton C={C} label={Platform.OS === "android" ? "Play Store" : "App Store"} onPress={() => Platform.OS === "android" ? openLink("https://play.google.com") : openSystemSettings("STORE")} style={{ flexGrow: 1 }} />
        </Row>
        {!!storageProgress && <Text style={styles.progress}>{storageProgress}</Text>}
        {storageSummary(storageReport)}
        <Text style={styles.foot}>External storage appears only if the OS exposes it through the file picker.</Text>
      </Card>
    </ScrollView>
  );

  const privacyScreen = (
    <ScrollView contentContainerStyle={styles.pad} keyboardShouldPersistTaps="handled">
      <Header title="Privacy" subtitle="Breach check and data-broker opt-outs" />
      <Card C={C}>
        <CardTitle C={C} title="Breach check" />
        <TextInput style={styles.input} placeholder="you@example.com" placeholderTextColor={C.dim} value={privacyEmail} onChangeText={setPrivacyEmail} autoCapitalize="none" autoCorrect={false} keyboardType="email-address" />
        <GradButton C={C} label={privacyBusy ? "Checking…" : "Check breaches"} onPress={checkBreaches} disabled={privacyBusy || !privacyEmail.trim()} />
        {breach ? (
          <View style={styles.reportBox}>
            {"error" in breach ? <Text style={styles.reportText}>error: {breach.error}</Text> : (
              <>
                <Row style={{ marginBottom: 6 }}>
                  <Pill C={C} text={`${breach.breaches.length} breaches`} tone={breach.breaches.length ? "danger" : "success"} />
                  <Pill C={C} text={`${breach.pastes} pastes`} tone={breach.pastes ? "warning" : "muted"} />
                </Row>
                {breach.breaches.slice(0, 12).map((b) => <Text key={b} style={styles.reportText}>• {b}</Text>)}
              </>
            )}
          </View>
        ) : null}
      </Card>
      <Card C={C}>
        <CardTitle C={C} title="Data brokers" right={<Pill C={C} text={`${stats.brokersDone}/${stats.brokersTotal} confirmed`} />} />
        <Sub C={C}>Tap a status to move it along: not started → requested → confirmed. Statuses stay on this phone.</Sub>
        {BROKERS.map((b) => {
          const status = privacyState[b.name] || "not_started";
          const tone = status === "confirmed" ? "success" : status === "requested" ? "warning" : "muted";
          return (
            <View key={b.name} style={styles.brokerRow}>
              <Text style={[styles.brokerName, { flex: 1 }]}>{b.name}</Text>
              <Pressable onPress={() => cycleBroker(b.name)} hitSlop={6} accessibilityRole="button" accessibilityLabel={`${b.name} status ${status.replace("_", " ")}`}>
                <Pill C={C} text={status.replace("_", " ")} tone={tone} />
              </Pressable>
              <Pressable style={styles.statusBtn} onPress={() => openLink(b.optout)} accessibilityRole="link">
                <Text style={styles.statusText}>Opt out ›</Text>
              </Pressable>
            </View>
          );
        })}
      </Card>
    </ScrollView>
  );

  const personalityScreen = (
    <ScrollView contentContainerStyle={styles.pad} keyboardShouldPersistTaps="handled">
      <Header title="Personality" subtitle="How Lotus talks in Ask" back />
      <Card C={C}>
        <Sub C={C}>A voice preset for conversation. Scan results and security reports always stay literal and professional.</Sub>
        <Row style={{ marginBottom: 12 }}>
          {Object.entries(ARCHETYPES).map(([id, a]) => {
            const on = person.archetype === id;
            return (
              <Pressable key={id} onPress={() => { setPerson({ ...person, archetype: id }); setPersonSaved(""); }}
                style={[styles.chip, on && styles.chipOn]} accessibilityRole="button" accessibilityState={{ selected: on }}>
                <Text style={[styles.chipText, on && styles.chipTextOn]}>{a.label}</Text>
              </Pressable>
            );
          })}
        </Row>
        <TextInput style={[styles.input, { minHeight: 90, textAlignVertical: "top" }]} placeholder="Style notes, e.g. terse, no slang, explain like I'm senior" placeholderTextColor={C.dim}
          value={person.notes} onChangeText={(notes) => { setPerson({ ...person, notes }); setPersonSaved(""); }} multiline />
        <GradButton C={C} label="Save personality" onPress={() => savePerson()} />
        <GhostButton C={C} label="Reset to neutral" onPress={() => savePerson({ archetype: "neutral", notes: "" })} />
        {!!personSaved && <Text style={styles.ok}>{personSaved}{account ? " It syncs to your other devices." : ""}</Text>}
      </Card>
    </ScrollView>
  );

  const securityScreen = (
    <ScrollView contentContainerStyle={styles.pad}>
      <Header title="App lock" subtitle={lockCap.biometric ? `Unlock with ${lockCap.label}` : "Unlock with your device passcode"} back />
      <Card C={C}>
        <View style={{ flexDirection: "row", alignItems: "center" }}>
          <View style={{ flex: 1 }}>
            <Text style={styles.protLabel}>Lock Lotus</Text>
            <Text style={styles.protDetail}>Ask for {lockCap.biometric ? lockCap.label : "your passcode"} when Lotus opens.</Text>
          </View>
          <Switch value={lockSettings.enabled} onValueChange={(v) => { changeLock({ ...lockSettings, enabled: v }); }}
            trackColor={{ true: C.accentTo, false: C.surfaceHi }} thumbColor={C.onAccent} accessibilityLabel="App lock" />
        </View>
        {!lockCap.available ? <Text style={[styles.protDetail, { color: C.warning, marginTop: 10 }]}>This device has no passcode, Face ID or fingerprint set up, so app lock can't be turned on.</Text> : null}
      </Card>
      {lockSettings.enabled ? (
        <Card C={C}>
          <CardTitle C={C} title="Lock again" />
          {GRACE_CHOICES.map((g) => (
            <ListRow key={g.sec} C={C} title={g.label} onPress={() => changeLock({ ...lockSettings, graceSec: g.sec })}
              right={lockSettings.graceSec === g.sec ? <Text style={{ color: C.glow, fontSize: 16 }}>✓</Text> : <Text> </Text>} />
          ))}
          <Text style={[styles.foot, { marginTop: 10 }]}>Time after you leave Lotus before it asks again. "Immediately" also hides Lotus in the app switcher.</Text>
        </Card>
      ) : null}
      <Text style={styles.foot}>If {lockCap.biometric ? lockCap.label : "verification"} fails, your device passcode always works, so you can't be locked out. The lock hides the app; it doesn't change where your data is stored.</Text>
    </ScrollView>
  );

  const accountScreen = (
    <ScrollView contentContainerStyle={styles.pad} keyboardShouldPersistTaps="handled">
      <Header title="Account" subtitle={account ? account.email : "Optional · free"} back />
      {account ? (
        <>
          <Card C={C}>
            <CardTitle C={C} title="Sync" right={syncBusy ? <ActivityIndicator color={C.glow} /> : <Pill C={C} text={lastSyncAt ? ago(lastSyncAt) : "never"} tone="muted" />} />
            <Sub C={C}>{SYNCS}</Sub>
            <GradButton C={C} label={syncBusy ? "Syncing…" : "Sync now"} onPress={() => runSync(true)} disabled={syncBusy} />
            {!!syncMsg && <Text style={styles.progress}>{syncMsg}</Text>}
            <Text style={styles.foot}>{mems.length} memor{mems.length === 1 ? "y" : "ies"} from your account are used in Ask.</Text>
          </Card>
          <Card C={C}>
            <CardTitle C={C} title="Devices" />
            {devices.length ? devices.map((d) => (
              <ListRow key={d.id} C={C} title={`${d.name}${d.thisDevice ? " (this phone)" : ""}`}
                detail={`${d.platform} · ${d.app_version} · ${ago(d.last_seen)}`}
                onPress={d.thisDevice ? undefined : () => forgetDevice(d)}
                right={d.thisDevice ? undefined : <Text style={{ color: C.muted, fontSize: 12 }}>Forget</Text>} />
            )) : <Sub C={C} style={{ marginBottom: 0 }}>Sync once to see your devices.</Sub>}
          </Card>
          <Card C={C}>
            <Text style={styles.foot}>{cloud.DEV_ACCESS}</Text>
            <GhostButton C={C} label="Sign out" onPress={signOut} style={{ marginTop: 12 }} />
          </Card>
          <Card C={C} style={{ borderColor: C.dangerBorder }}>
            <CardTitle C={C} title="Delete account" />
            <Sub C={C}>Deletes the account and everything synced to it. Data on this phone stays.</Sub>
            <TextInput style={styles.input} placeholder="Password" placeholderTextColor={C.dim} value={deletePw} onChangeText={setDeletePw} secureTextEntry autoCapitalize="none" />
            <GhostButton C={C} label="Delete account" danger onPress={deleteAccount} disabled={syncBusy} />
          </Card>
        </>
      ) : (
        <>
          <Card C={C}>
            <Sub C={C}>An account is optional. Lotus works fully without one; signing in keeps your phone and computers in step.</Sub>
            <AuthForm C={C} styles={styles} onDone={onSignedIn} />
          </Card>
          <Card C={C}>
            <Sub C={C}>{SYNCS}</Sub>
            <Text style={styles.foot}>{cloud.DEV_ACCESS}</Text>
          </Card>
          {!!syncMsg && <Text style={styles.progress}>{syncMsg}</Text>}
        </>
      )}
    </ScrollView>
  );

  const settingsScreen = (
    <ScrollView contentContainerStyle={styles.pad} keyboardShouldPersistTaps="handled">
      <Header title="Settings" back />
      <Card C={C}>
        <CardTitle C={C} title="Gemini API key" right={key ? <Pill C={C} text="Saved" tone="success" /> : <Pill C={C} text="Missing" tone="warning" />} />
        <Sub C={C}>Stored only in this phone's secure keychain. Never synced.</Sub>
        <TextInput style={styles.input} placeholder="AIza…" placeholderTextColor={C.dim} value={keyDraft} onChangeText={setKeyDraft} autoCapitalize="none" autoCorrect={false} secureTextEntry />
        <GradButton C={C} label="Save key" onPress={() => saveKey()} />
        <GhostButton C={C} label="Get a free key in Google AI Studio" onPress={() => openLink(AI_STUDIO_URL)} />
      </Card>
      <Card C={C}>
        <CardTitle C={C} title="Accent colour" />
        <Row>
          {THEME_NAMES.map((t) => (
            <Pressable key={t} onPress={() => chooseTheme(t)} accessibilityRole="button" accessibilityLabel={`${t} accent`} accessibilityState={{ selected: themeName === t }}
              style={[styles.swatch, themeName === t && { borderColor: C.text, borderWidth: 3 }]}>
              <LinearGradient colors={[PALETTES[t].accentFrom, PALETTES[t].accentTo]} style={{ flex: 1, borderRadius: 20 }} />
            </Pressable>
          ))}
        </Row>
      </Card>
      <Card C={C}>
        <CardTitle C={C} title="Chat history" />
        <GhostButton C={C} label="Clear chat history" danger onPress={clearHistory} />
      </Card>
      <Text style={styles.foot}>v{VERSION} · install {iid}</Text>
    </ScrollView>
  );

  const patchesScreen = (
    <ScrollView contentContainerStyle={styles.pad}>
      <Header title="Patch notes" back />
      {PATCH_NOTES.map((r, i) => (
        <Card C={C} key={r.version}>
          <CardTitle C={C} title={r.version} right={i === 0 ? <Pill C={C} text="Latest" /> : <Text style={styles.foot}>{r.date}</Text>} />
          {r.notes.map((n, j) => <Text key={j} style={styles.patchNote}>• {n}</Text>)}
        </Card>
      ))}
    </ScrollView>
  );

  const supportScreen = (
    <ScrollView contentContainerStyle={styles.pad} keyboardShouldPersistTaps="handled">
      <Header title="Support" back />
      <Card C={C}>
        <Sub C={C}>Report error sends straight to the developer: paste the error and tap Send. Feedback opens Mail so you can attach screenshots or videos.</Sub>
        {!!lastError && <Text style={styles.reportText}>Last error: {lastError}</Text>}
        {reportOpen ? (
          <>
            <TextInput style={[styles.input, { minHeight: 90, textAlignVertical: "top" }]} placeholder="Paste the error code or crash report here" placeholderTextColor={C.dim}
              value={reportDraft} onChangeText={setReportDraft} multiline autoCapitalize="none" autoCorrect={false} />
            <GradButton C={C} label="Send report" onPress={sendReport} />
            <GhostButton C={C} label="Cancel" onPress={() => setReportOpen(false)} />
          </>
        ) : <GradButton C={C} label="Report error" onPress={() => setReportOpen(true)} />}
        <GhostButton C={C} label="Feedback" onPress={() => openLink(feedbackMailto())} />
        <GhostButton C={C} label="Copy diagnostics" onPress={copyDiagnostics} />
        {!!reportStatus && <Text style={styles.progress}>{reportStatus}</Text>}
      </Card>
    </ScrollView>
  );

  const moreScreen = (
    <ScrollView contentContainerStyle={styles.pad}>
      <Header title="More" />
      <Card C={C} style={{ paddingVertical: 4 }}>
        {MORE.map((m) => {
          const detail = m.id === "account" && account ? account.email : m.id === "security" ? (lockSettings.enabled ? "On" : "Off") : m.detail;
          return <ListRow key={m.id} C={C} title={m.title} detail={detail} onPress={() => setSub(m.id)} />;
        })}
      </Card>
      <Text style={styles.foot}>Lotus Beta v{VERSION}</Text>
    </ScrollView>
  );

  const screen = (() => {
    if (tab === "home") return homeScreen;
    if (tab === "ask") return askScreen;
    if (tab === "scan") return scanScreen;
    if (tab === "privacy") return privacyScreen;
    switch (sub) {
      case "personality": return personalityScreen;
      case "account": return accountScreen;
      case "security": return securityScreen;
      case "settings": return settingsScreen;
      case "patches": return patchesScreen;
      case "support": return supportScreen;
      default: return moreScreen;
    }
  })();

  // ── root ─────────────────────────────────────────────────────────────────
  const rootStyle = [styles.root, Platform.OS === "android" && { paddingTop: StatusBar.currentHeight ?? 0 }];

  if (!ready) return <View style={styles.root}><StatusBar barStyle="light-content" /></View>;

  if (locked) {
    return (
      <SafeAreaView style={rootStyle}>
        <StatusBar barStyle="light-content" />
        <View style={styles.center}>
          <Reactor C={C} size={150} />
          <Text style={[styles.heroTitle, { marginTop: 26 }]}>Lotus is locked</Text>
          <Text style={[styles.subtitle, { marginTop: 6, marginBottom: 26 }]}>Unlock with {lockCap.biometric ? lockCap.label : "your device passcode"}</Text>
          <GradButton C={C} label="Unlock" onPress={tryUnlock} style={{ alignSelf: "stretch" }} />
          {!!lockMsg && <Text style={[styles.protDetail, { color: C.danger }]}>{lockMsg}</Text>}
        </View>
      </SafeAreaView>
    );
  }

  if (onboarding) {
    return (
      <SafeAreaView style={rootStyle}>
        <StatusBar barStyle="light-content" />
        <Onboarding C={C} styles={styles} lockCap={lockCap}
          onKey={(k) => saveKey(k)}
          onLock={() => changeLock({ enabled: true, graceSec: 0 })}
          onSignedIn={onSignedIn}
          onDone={async () => { await setOnboarded(); setOnboarding(false); setTab("home"); }}
          openLink={openLink} />
      </SafeAreaView>
    );
  }

  const body = <View style={{ flex: 1 }}>{screen}</View>;
  return (
    <SafeAreaView style={rootStyle}>
      <StatusBar barStyle="light-content" />
      {updateReady && (
        <Pressable onPress={() => Updates.reloadAsync()} accessibilityRole="button">
          <LinearGradient colors={[C.accentFrom, C.accentTo]} start={{ x: 0, y: 0 }} end={{ x: 1, y: 0 }} style={styles.updateBanner}>
            <Text style={styles.updateBannerText}>Update ready — tap to restart and apply</Text>
          </LinearGradient>
        </Pressable>
      )}
      {Platform.OS === "ios" ? <KeyboardAvoidingView behavior="padding" style={{ flex: 1 }}>{body}</KeyboardAvoidingView> : body}
      {kbHeight === 0 && (
        <View style={[styles.tabBar, Platform.OS === "android" && { paddingBottom: Math.max(10, insets.bottom + 4) }]}>
          {TABS.map((t) => {
            const on = tab === t.id;
            return (
              <Pressable key={t.id} onPress={() => { setTab(t.id); if (t.id !== "more" || tab === "more") setSub(""); }} style={styles.tab}
                accessibilityRole="tab" accessibilityLabel={t.label} accessibilityState={{ selected: on }}>
                {on ? (
                  <LinearGradient colors={[C.accentFrom, C.accentTo]} style={styles.tabIconOn}>
                    <Text style={[styles.tabIcon, { color: C.onAccent }]}>{t.icon}</Text>
                  </LinearGradient>
                ) : (
                  <View style={styles.tabIconOff}><Text style={styles.tabIcon}>{t.icon}</Text></View>
                )}
                <Text style={[styles.tabLabel, on && { color: C.glow }]}>{t.label}</Text>
                {t.id === "home" && alerts.some((a) => a.severity === "high") ? <View style={styles.badge} /> : null}
              </Pressable>
            );
          })}
        </View>
      )}
    </SafeAreaView>
  );
}

// ── sign in / create account form ──────────────────────────────────────────
function AuthForm({ C, styles, onDone }: { C: Palette; styles: Styles; onDone: (me: Account) => void }) {
  const [mode, setMode] = useState<"signin" | "create">("create");
  const [email, setEmail] = useState("");
  const [password, setPassword] = useState("");
  const [busy, setBusy] = useState(false);
  const [msg, setMsg] = useState("");

  const submit = async () => {
    setBusy(true);
    setMsg("");
    try {
      const me = mode === "create" ? await cloud.signUp(email, password) : await cloud.signIn(email, password);
      setPassword("");
      onDone(me);
    } catch (e: any) {
      setMsg(String(e?.message || e));
    } finally {
      setBusy(false);
    }
  };

  const reset = async () => {
    if (!email.trim()) { setMsg("Enter your email first."); return; }
    try {
      await cloud.sendPasswordReset(email);
      setMsg("If that email has an account, a reset link is on its way.");
    } catch (e: any) {
      setMsg(String(e?.message || e));
    }
  };

  return (
    <View>
      <Row style={{ marginBottom: 12 }}>
        {(["create", "signin"] as const).map((m) => (
          <Pressable key={m} onPress={() => { setMode(m); setMsg(""); }} style={[styles.chip, mode === m && styles.chipOn]} accessibilityRole="tab" accessibilityState={{ selected: mode === m }}>
            <Text style={[styles.chipText, mode === m && styles.chipTextOn]}>{m === "create" ? "Create account" : "Sign in"}</Text>
          </Pressable>
        ))}
      </Row>
      <TextInput style={styles.input} placeholder="Email" placeholderTextColor={C.dim} value={email} onChangeText={setEmail}
        autoCapitalize="none" autoCorrect={false} keyboardType="email-address" textContentType="username" />
      <TextInput style={styles.input} placeholder={mode === "create" ? `Password (${cloud.MIN_PASSWORD}+ characters)` : "Password"} placeholderTextColor={C.dim}
        value={password} onChangeText={setPassword} secureTextEntry autoCapitalize="none" textContentType={mode === "create" ? "newPassword" : "password"} />
      <GradButton C={C} label={busy ? "Please wait…" : mode === "create" ? "Create account" : "Sign in"} onPress={submit} disabled={busy || !email.trim() || !password} />
      {mode === "signin" ? <GhostButton C={C} label="Forgot password?" onPress={reset} disabled={busy} /> : null}
      {!!msg && <Text style={styles.progress}>{msg}</Text>}
    </View>
  );
}

// ── first-run welcome flow ─────────────────────────────────────────────────
function Onboarding({ C, styles, lockCap, onKey, onLock, onSignedIn, onDone, openLink }: {
  C: Palette; styles: Styles; lockCap: LockCapability;
  onKey: (k: string) => Promise<void>; onLock: () => Promise<boolean>; onSignedIn: (me: Account) => void;
  onDone: () => void; openLink: (url: string) => void;
}) {
  const [step, setStep] = useState(0);
  const [keyDraft, setKeyDraft] = useState("");
  const [lockOn, setLockOn] = useState(false);
  const [signedIn, setSignedIn] = useState("");
  const STEPS = 5;

  const dots = (
    <View style={{ flexDirection: "row", justifyContent: "center", gap: 6, marginBottom: 18 }}>
      {Array.from({ length: STEPS }, (_, i) => (
        <View key={i} style={{ width: i === step ? 22 : 7, height: 7, borderRadius: 4, backgroundColor: i <= step ? C.glow : C.surfaceHi }} />
      ))}
    </View>
  );

  return (
    <ScrollView contentContainerStyle={[styles.pad, { flexGrow: 1, justifyContent: "center" }]} keyboardShouldPersistTaps="handled">
      {dots}
      {step === 0 && (
        <View style={{ alignItems: "center" }}>
          <Reactor C={C} size={170} />
          <Text style={[styles.heroTitle, { fontSize: 26, marginTop: 28 }]}>Meet Lotus</Text>
          <Text style={[styles.subtitle, { textAlign: "center", marginTop: 8, marginBottom: 28, fontSize: 14, lineHeight: 20 }]}>
            Your cybersecurity assistant. Scan files and repos, check breaches, track data-broker opt-outs, and ask security questions.
          </Text>
          <GradButton C={C} label="Get started" onPress={() => setStep(1)} style={{ alignSelf: "stretch" }} />
        </View>
      )}
      {step === 1 && (
        <Card C={C}>
          <CardTitle C={C} title="Connect Gemini" />
          <Sub C={C}>Lotus uses your own free Gemini API key for Ask. It stays in this phone's keychain and is never synced.</Sub>
          <TextInput style={styles.input} placeholder="AIza…" placeholderTextColor={C.dim} value={keyDraft} onChangeText={setKeyDraft} autoCapitalize="none" autoCorrect={false} secureTextEntry />
          <GradButton C={C} label="Save and continue" disabled={!keyDraft.trim()} onPress={async () => { await onKey(keyDraft); setStep(2); }} />
          <GhostButton C={C} label="Get a free key in Google AI Studio" onPress={() => openLink(AI_STUDIO_URL)} />
          <Pressable onPress={() => setStep(2)} style={{ alignItems: "center", paddingVertical: 8 }}><Text style={styles.headerAction}>Skip for now</Text></Pressable>
        </Card>
      )}
      {step === 2 && (
        <Card C={C}>
          <CardTitle C={C} title="Lock Lotus" right={<Pill C={C} text="Optional" tone="muted" />} />
          <Sub C={C}>Ask for {lockCap.biometric ? lockCap.label : "your device passcode"} every time Lotus opens. You can change this later in More → App lock.</Sub>
          {lockOn ? <Text style={styles.ok}>App lock is on.</Text> : lockCap.available ? (
            <GradButton C={C} label={`Turn on ${lockCap.biometric ? lockCap.label : "passcode lock"}`} onPress={async () => { if (await onLock()) setLockOn(true); }} />
          ) : <Text style={[styles.protDetail, { marginBottom: 10 }]}>This device has no passcode, Face ID or fingerprint set up.</Text>}
          <GhostButton C={C} label={lockOn ? "Continue" : "Not now"} onPress={() => setStep(3)} />
        </Card>
      )}
      {step === 3 && (
        <Card C={C}>
          <CardTitle C={C} title="Lotus account" right={<Pill C={C} text="Optional" tone="muted" />} />
          {signedIn ? (
            <>
              <Text style={styles.ok}>Signed in as {signedIn}.</Text>
              <GradButton C={C} label="Continue" onPress={() => setStep(4)} />
            </>
          ) : (
            <>
              <Sub C={C}>{SYNCS}</Sub>
              <AuthForm C={C} styles={styles} onDone={(me) => { if (me) { setSignedIn(me.email); onSignedIn(me); } }} />
              <Text style={styles.foot}>{cloud.DEV_ACCESS}</Text>
              <Pressable onPress={() => setStep(4)} style={{ alignItems: "center", paddingVertical: 12 }}><Text style={styles.headerAction}>Skip, use Lotus without an account</Text></Pressable>
            </>
          )}
        </Card>
      )}
      {step === 4 && (
        <View style={{ alignItems: "center" }}>
          <Reactor C={C} size={130} label="✓" />
          <Text style={[styles.heroTitle, { fontSize: 24, marginTop: 24 }]}>You're set</Text>
          <Text style={[styles.subtitle, { textAlign: "center", marginTop: 8, marginBottom: 28 }]}>Start with a scan from Home, or ask Lotus anything.</Text>
          <GradButton C={C} label="Open Lotus" onPress={onDone} style={{ alignSelf: "stretch" }} />
        </View>
      )}
      {step > 0 && step < 4 ? (
        <Pressable onPress={() => setStep(step - 1)} style={{ alignItems: "center", paddingVertical: 10 }}><Text style={styles.subtitle}>‹ Back</Text></Pressable>
      ) : null}
    </ScrollView>
  );
}

type Styles = ReturnType<typeof createStyles>;

function createStyles(c: Palette) {
  return StyleSheet.create({
    root: { flex: 1, backgroundColor: c.bg },
    center: { flex: 1, alignItems: "center", justifyContent: "center", padding: 28 },
    pad: { padding: 16, paddingBottom: 28 },
    header: { flexDirection: "row", alignItems: "center", paddingHorizontal: 2, paddingTop: 4, paddingBottom: 14 },
    title: { color: c.text, fontSize: 26, fontWeight: "800" },
    subtitle: { color: c.muted, fontSize: 12.5, marginTop: 2 },
    headerAction: { color: c.glow, fontSize: 13, fontWeight: "600" },
    hero: { flexDirection: "row", alignItems: "center", marginBottom: 14, paddingTop: 4 },
    heroKicker: { color: c.glow, fontSize: 10.5, fontWeight: "700", letterSpacing: 1.6 },
    heroTitle: { color: c.text, fontSize: 20, fontWeight: "800", marginTop: 4 },
    protRow: { flexDirection: "row", alignItems: "center", paddingVertical: 8, borderTopWidth: 1, borderTopColor: c.border },
    protDot: { width: 10, height: 10, borderRadius: 5, borderWidth: 1, marginRight: 12 },
    protLabel: { color: c.text, fontSize: 14, fontWeight: "600" },
    protDetail: { color: c.muted, fontSize: 12, marginTop: 2 },
    ok: { color: c.success, fontSize: 13, marginBottom: 10 },
    thinking: { color: c.muted, fontStyle: "italic", marginTop: 8 },
    msg: { marginVertical: 5, padding: 12, borderRadius: 16, maxWidth: "88%" },
    user: { alignSelf: "flex-end", backgroundColor: c.accentSoft, borderWidth: 1, borderColor: c.accentTo, borderBottomRightRadius: 4 },
    lotus: { alignSelf: "flex-start", backgroundColor: c.surface, borderWidth: 1, borderColor: c.border, borderBottomLeftRadius: 4 },
    msgWho: { color: c.glow, fontSize: 10.5, fontWeight: "700", marginBottom: 4 },
    msgText: { color: c.text, fontSize: 14.5, lineHeight: 21 },
    composer: { flexDirection: "row", alignItems: "flex-end", paddingHorizontal: 12, paddingVertical: 10, borderTopWidth: 1, borderTopColor: c.border },
    composerInput: { flex: 1, color: c.text, backgroundColor: c.input, borderWidth: 1, borderColor: c.border, borderRadius: 20, paddingHorizontal: 16, paddingTop: 11, paddingBottom: 11, maxHeight: 120, fontSize: 14.5 },
    sendBtn: { width: 44, height: 44, borderRadius: 22, alignItems: "center", justifyContent: "center" },
    sendText: { color: c.onAccent, fontSize: 16, fontWeight: "700" },
    updateBanner: { paddingVertical: 10, paddingHorizontal: 14 },
    updateBannerText: { color: c.onAccent, fontWeight: "700", fontSize: 13, textAlign: "center" },
    foot: { color: c.dim, fontSize: 11.5, lineHeight: 16 },
    input: { color: c.text, backgroundColor: c.input, borderWidth: 1, borderColor: c.border, borderRadius: 12, paddingHorizontal: 14, paddingVertical: 12, fontSize: 14.5, marginBottom: 10 },
    progress: { color: c.muted, fontStyle: "italic", marginBottom: 8, fontSize: 12.5 },
    reportBox: { borderWidth: 1, borderColor: c.border, borderRadius: 12, padding: 12, marginBottom: 10, backgroundColor: c.surfaceAlt },
    reportText: { color: c.textSoft, fontSize: 12, marginBottom: 3 },
    finding: { flexDirection: "row", alignItems: "flex-start", borderWidth: 1, borderColor: c.border, borderRadius: 12, padding: 10, marginBottom: 8, backgroundColor: c.surfaceAlt },
    sevDot: { width: 8, height: 8, borderRadius: 4, marginTop: 4, marginRight: 10 },
    findingKind: { fontSize: 10.5, fontWeight: "800", marginBottom: 2 },
    findingPath: { color: c.text, fontSize: 12.5, fontWeight: "600" },
    findingDetail: { color: c.muted, fontSize: 11.5, marginTop: 2 },
    brokerRow: { flexDirection: "row", alignItems: "center", borderTopWidth: 1, borderTopColor: c.border, paddingVertical: 10, gap: 8 },
    brokerName: { color: c.text, fontSize: 13.5, fontWeight: "600" },
    statusBtn: { paddingHorizontal: 6, paddingVertical: 4 },
    statusText: { color: c.glow, fontSize: 12, fontWeight: "600" },
    chip: { borderWidth: 1, borderColor: c.border, borderRadius: 999, paddingHorizontal: 14, paddingVertical: 8, backgroundColor: c.surfaceAlt },
    chipOn: { borderColor: c.accentTo, backgroundColor: c.accentSoft },
    chipText: { color: c.muted, fontSize: 12.5, fontWeight: "600" },
    chipTextOn: { color: c.glow },
    patchNote: { color: c.textSoft, fontSize: 13, lineHeight: 19, marginBottom: 4 },
    swatch: { width: 44, height: 44, borderRadius: 22, borderWidth: 1, borderColor: c.border, padding: 3 },
    tabBar: { flexDirection: "row", borderTopWidth: 1, borderTopColor: c.border, backgroundColor: c.bg, paddingTop: 8, paddingBottom: Platform.OS === "android" ? 10 : 2 },
    tab: { flex: 1, alignItems: "center" },
    tabIconOn: { width: 44, height: 30, borderRadius: 15, alignItems: "center", justifyContent: "center" },
    tabIconOff: { width: 44, height: 30, alignItems: "center", justifyContent: "center" },
    tabIcon: { color: c.muted, fontSize: 17, fontWeight: "700" },
    tabLabel: { color: c.dim, fontSize: 10.5, fontWeight: "600", marginTop: 3 },
    badge: { position: "absolute", top: 0, right: "28%", width: 8, height: 8, borderRadius: 4, backgroundColor: c.danger },
  });
}
