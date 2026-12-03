/** Home dashboard facts, built only from data on this phone (scan history,
 *  lock settings, privacy tracker, update state). Nothing is invented: when
 *  there is no data, the dashboard says so. Mirrors lotus/insights.py. */
import { PrivacyState, ScanRecord } from "./store";
import { BROKERS } from "./security";

const DAY = 86400000;

export type Protection = { id: string; label: string; ok: boolean; detail: string };

export function protections(o: {
  hasKey: boolean;
  lockOn: boolean;
  scans: ScanRecord[];
  updateState: "current" | "ready" | "unknown";
}): Protection[] {
  const now = Date.now();
  const recent = o.scans.filter((s) => now - Date.parse(s.at) < 7 * DAY && s.kind !== "github");
  const last = [...o.scans].reverse().find((s) => s.kind !== "github");
  return [
    { id: "key", label: "AI key", ok: o.hasKey, detail: o.hasKey ? "Gemini key saved in the keychain" : "Add a Gemini key in Settings" },
    { id: "lock", label: "App lock", ok: o.lockOn, detail: o.lockOn ? "Face ID / fingerprint required" : "Turn on in More → App lock" },
    { id: "scan", label: "Recent scan", ok: recent.length > 0, detail: recent.length ? "Scanned in the last 7 days" : "No scan in the last 7 days" },
    { id: "clean", label: "Last scan clean", ok: !!last && last.high === 0,
      detail: !last ? "No scans yet" : last.high ? `${last.high} high finding${last.high === 1 ? "" : "s"} in the last scan` : "No high findings in the last scan" },
    { id: "update", label: "Up to date", ok: o.updateState === "current",
      detail: o.updateState === "ready" ? "An update is ready to apply" : o.updateState === "current" ? "Running the latest update" : "Update check unavailable" },
  ];
}

export type WeekStats = { files: number; findings: number; scans: number; brokersDone: number; brokersTotal: number };

export function weekStats(scans: ScanRecord[], privacy: PrivacyState): WeekStats {
  const now = Date.now();
  const recent = scans.filter((s) => now - Date.parse(s.at) < 7 * DAY);
  return {
    files: recent.reduce((n, s) => n + s.scanned, 0),
    findings: recent.reduce((n, s) => n + s.findings, 0),
    scans: recent.length,
    brokersDone: BROKERS.filter((b) => privacy[b.name] === "confirmed").length,
    brokersTotal: BROKERS.length,
  };
}

/** Files scanned per day for the last 7 days (oldest first), local time. */
export function dailySeries(scans: ScanRecord[]): { label: string; files: number; findings: number }[] {
  const days: { label: string; files: number; findings: number; start: number }[] = [];
  const today = new Date();
  today.setHours(0, 0, 0, 0);
  for (let i = 6; i >= 0; i--) {
    const d = new Date(today.getTime() - i * DAY);
    days.push({ label: d.toLocaleDateString(undefined, { weekday: "narrow" }), files: 0, findings: 0, start: d.getTime() });
  }
  for (const s of scans) {
    const t = Date.parse(s.at);
    for (let i = days.length - 1; i >= 0; i--) {
      if (t >= days[i].start) {
        if (i < days.length - 1 || t < days[i].start + DAY) {
          days[i].files += s.scanned;
          days[i].findings += s.findings;
        }
        break;
      }
    }
  }
  return days.map(({ label, files, findings }) => ({ label, files, findings }));
}

export type AlertItem = { at: string; severity: string; kind: string; path: string; source: string };

/** High and medium findings from the most recent scans, newest first. */
export function recentAlerts(scans: ScanRecord[], limit = 6): AlertItem[] {
  const out: AlertItem[] = [];
  for (const s of [...scans].reverse()) {
    for (const f of s.top) {
      if (f.severity === "low") continue;
      out.push({ at: s.at, severity: f.severity, kind: f.kind, path: f.path, source: s.target });
      if (out.length >= limit) return out;
    }
  }
  return out;
}

export function ago(iso: string): string {
  const t = Date.parse(iso);
  if (!t) return "never";
  const s = Math.max(0, (Date.now() - t) / 1000);
  if (s < 60) return "just now";
  if (s < 3600) return `${Math.floor(s / 60)} min ago`;
  if (s < 86400) return `${Math.floor(s / 3600)} h ago`;
  return `${Math.floor(s / 86400)} d ago`;
}
