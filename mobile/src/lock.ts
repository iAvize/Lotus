/** App lock with Face ID / Touch ID / fingerprint (expo-local-authentication).
 *  The device passcode is the fallback, so a failed face or finger scan never
 *  locks someone out of their own app. The lock hides the app; it doesn't
 *  encrypt anything (chat history and settings stay where they were). */
import * as LocalAuthentication from "expo-local-authentication";
import { Platform } from "react-native";

export type LockCapability = {
  available: boolean;       // biometrics or a device passcode can be used
  biometric: boolean;       // a face or fingerprint is enrolled
  label: string;            // "Face ID", "Touch ID", "fingerprint", "device passcode"
};

export async function capability(): Promise<LockCapability> {
  try {
    const [hardware, enrolled, level, types] = await Promise.all([
      LocalAuthentication.hasHardwareAsync(),
      LocalAuthentication.isEnrolledAsync(),
      LocalAuthentication.getEnrolledLevelAsync(),
      LocalAuthentication.supportedAuthenticationTypesAsync(),
    ]);
    const biometric = hardware && enrolled;
    let label = "device passcode";
    if (biometric) {
      const face = types.includes(LocalAuthentication.AuthenticationType.FACIAL_RECOGNITION);
      if (Platform.OS === "ios") label = face ? "Face ID" : "Touch ID";
      else label = face ? "face unlock" : "fingerprint";
    }
    return { available: level !== LocalAuthentication.SecurityLevel.NONE, biometric, label };
  } catch {
    return { available: false, biometric: false, label: "device passcode" };
  }
}

export async function authenticate(reason = "Unlock Lotus"): Promise<{ ok: boolean; error?: string }> {
  try {
    const res = await LocalAuthentication.authenticateAsync({
      promptMessage: reason,
      cancelLabel: "Cancel",
      disableDeviceFallback: false,
    });
    if (res.success) return { ok: true };
    return { ok: false, error: res.error };
  } catch (e: any) {
    return { ok: false, error: String(e?.message || e) };
  }
}

/** Seconds after leaving the app before it asks again. */
export const GRACE_CHOICES: { sec: number; label: string }[] = [
  { sec: 0, label: "Immediately" },
  { sec: 60, label: "After 1 minute" },
  { sec: 300, label: "After 5 minutes" },
  { sec: 900, label: "After 15 minutes" },
];
