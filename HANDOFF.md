# Lotus — Handoff (state on 2026-12-06)

`CLAUDE.md` holds the stable facts and rules. This file is the current state and the to-do list for the next session (planned for Sunday, when Avize's weekly usage resets). Start by running `git pull` in the repo clone.

## 1. Where things stand

**Desktop: `0.1.0-beta.75` is released on GitHub as Latest (2026-12-06).** It brings the animated reactor (same as the phone) with a click pulse. Assets: `Lotus.Beta.exe`, `Lotus.Beta.zip` (Windows workflow, passed), `Lotus.Beta.Mac.zip`, `Lotus.Beta.Mac.dmg` (Mac app rebuilt from beta.75; checked its version before upload). Account email links work again (see E).

The redesign is finished: five phases, all shipped.

| Phase | What | Commit |
|---|---|---|
| 1 | Sidebar shell, navy glass theme, one page per section (`lotus/ui/pages/`) | 327f60a |
| 2 | Dashboard, Alerts, Protected files, command bar (Cmd/Ctrl+K), alert bell | 55b25cc |
| 3 | First-run onboarding, optional PIN lock with a recovery code, restyled splash and settings | 131eaf9 |
| 4 | Optional Lotus account (Firebase Auth + Firestore, free Spark plan) with sync | eb1737b, c99ac65 |
| 5 | Mobile overhaul (see section 2) | e175850 |

Releases since the redesign:

- **beta.72:** the redesign release.
- **beta.73:** fixes the macOS in-app updater. It used to unpack with `zipfile`, which drops the executable bit and the symlinks, so the updated `.app` would not open. It now uses `ditto -x -k`. Any Mac still on beta.72 must install beta.73 or later by hand once.
- **beta.74:** Touch ID unlock on macOS (`lotus/touchid.py`, PyObjC LocalAuthentication). It is optional, works on top of the PIN, and is turned on in Settings → Security.

Account sync was tested live between the phone code and the desktop code on 2026-12-02: 16 of 16 checks passed, and the throwaway account was deleted afterwards.

**Mobile: `0.1.0-beta.18`** (the `app.json` version / runtime is `0.1.0-beta.8`, buildNumber 6, versionCode 3).

- New look with bottom tabs: Home, Ask, Scan, Privacy, More.
- Home dashboard built from data on the phone only.
- Face ID / fingerprint app lock (`expo-local-authentication`).
- Optional account using the same Firestore layout as desktop:
  - accent colour and personality sync both ways;
  - memories come down from desktop read-only.
- Installed on Avize's iPhone through `mobile/scripts/rebuild_ios.sh`.
- No over-the-air (OTA) update was published. The new runtime needs a native build anyway.
- **iOS re-sign status (2026-12-16):** re-signed and reinstalled `0.1.0-beta.10` (build 8, app beta.21) from `~/Lotus Source`; new provisioning profile good to **2026-12-23 7:18 PM EST**. Xcode reuses a cached profile until it expires, so a re-sign can leave the expiry unchanged. Since 2026-12-09 `rebuild_ios.sh` handles this itself: after building it logs `Provisioning profile: Nh left`, and if under 100h (the gap to the next run plus margin) it moves the cached Lotus profiles to `~/Library/Caches/lotus-ios-resign/old-profiles/<timestamp>/` (kept, not deleted), builds once more for a fresh 7-day profile, then installs. If the refresh fails (usually "No Accounts": Xcode's Apple ID session expired), it restores the old profile, installs with that and exits 1 so the Mac notification fires; fix by signing in at Xcode → Settings → Accounts. The script also retries temporary problems itself (added 12-16): it looks for the iPhone for about 5 minutes, and tries a build up to 3 times, 30s apart, on "No Accounts", "Unable to find a destination" or a destination timeout. Other build errors fail right away. On 12-13 and 12-16 "No Accounts" was temporary; only sign in again in Xcode if all 3 tries fail. Both last scheduled runs failed on the phone's side: 12-09 8pm (connection dropped during install) and 12-13 8pm (Xcode couldn't find the iPhone as a build destination). The weekly re-sign is automated on the Mac via launchd job `com.avize.lotus-ios-resign` (Wed + Sun 8pm) → `~/.local/bin/lotus-ios-resign.sh` → `~/Lotus Source/mobile/scripts/rebuild_ios.sh`; logs at `~/Library/Logs/lotus-ios-resign.log`, iPhone Reminders at 7:30pm, failure notifications on the Mac.

**Sunday 2026-12-06 results:**
- **Desktop beta.75** (animated reactor matching the phone, click pulse) is committed and built for Mac but not published yet (see 2A).
- **Android:** first build on the Mac worked (`expo prebuild -p android`, then `gradlew assembleRelease`). The APK is at `mobile/android/app/build/outputs/apk/release/app-release.apk`. `android/` is git-ignored, like `ios/`. Not yet installed on a real Android phone.
- **iPhone Duo (simulator, iOS 27.2):** works closed, half-open and open. No black bars, and the app keeps its tab when the hinge moves. The prerequisites are fine: launch screen, iPad allows all four orientations, scene lifecycle, `UIRequiresFullScreen` false. Found the Ask-title issue (2B).
- **Android Fold and Flip (emulators):** work unfolded, folded, half-open and on the flip. The app keeps its tab when folding. The portrait lock is ignored on the big screen, as expected, and the layout still holds. Found the gesture-bar overlap and the Ask title (2B). The fingerprint lock wasn't tested: the borrowed AVDs have no fingerprint, and the plan says not to change them.

## 2. Still open from the Sunday list (2026-12-06)

> **When this list is done, delete it (Avize's instruction).** As soon as every change and fix below is finished, tested and shipped, and every copy is synced (CLAUDE.md rule 5), remove this whole section 2 from HANDOFF.md so a later session doesn't take it for open work.
> - Update section 1 ("Where things stand") with the results: the new versions and anything still open.
> - Keep sections 3 and 4.
> - Commit and push that, and copy it to the other HANDOFF/handoff copies.
>
> If an item can't be finished, leave only that item here, with a note saying why.

Done on 2026-12-06 and removed from this list: the beta.74 Windows build check, the Android build, the iPhone Duo test, the Android fold/flip test, and the desktop reactor port (code only, see A). Results are in section 1.

A. **Done 2026-12-06:** beta.75 published (see section 1). Still to check: on the Mac, let the in-app updater install beta.75 over the beta.74 copy on the Desktop. That also checks the `ditto` fix in a real update.

**Mobile beta.19 + beta.20 shipped 2026-12-06.** beta.19 = tap pulse on the reactor; beta.20 = B's two layout fixes (Ask header padding; Android tab bar padded by the bottom safe-area inset via `react-native-safe-area-context`, commit 4863f50). That added a native module, so the app/runtime version moved to `0.1.0-beta.9` (iOS buildNumber 7, Android versionCode 4) and both phones need the new binaries.
   - **Why the iPhone never got OTAs:** the weekly re-sign (`~/.local/bin/lotus-ios-resign.sh`) builds from `~/Lotus Source/mobile`, whose native `ios/` project was a stale prebuild still at runtime/version `0.1.0-beta.7`. Every Wed/Sun it reinstalled a beta.7 binary, so OTAs for beta.8 never applied. Fixed: the whole `mobile/` (incl. `ios/`, Pods, node_modules) is now copied to `~/Lotus Source/mobile` and `pod install` re-run there (codegen lives in `ios/build/generated`, so it must be regenerated in place). **After any native change, re-sync `~/Lotus Source/mobile` and run `pod install` there**, or the re-sign job will reinstall an old binary.
   - iPhone: reinstalled from `~/Lotus Source` with `rebuild_ios.sh` → `0.1.0-beta.9` build 7 (checked with `devicectl`). Ask fix checked on the iPhone Duo simulator.
   - OTA: both platforms published together at runtime `0.1.0-beta.9`. Use `OTA_DEPLOY=0 bash <abs path>/mobile/scripts/ota_publish.sh ios && bash <abs path>/mobile/scripts/ota_publish.sh android`; the script refuses to deploy unless both manifests are staged, and deploys only `hosting:lotus-updates`.
   - Galaxy (SM-S731U): beta.9 APK (versionCode 4) installed with `adb install -r`, data kept. Checked on the phone: Ask title has its margin, the tab labels sit above the gesture bar, and the tap pulse works.
   - Not a bug, possible polish: on the unfolded Duo/Fold, cards and buttons stretch across the full width. A max content width or two columns would look better.

C. **Sync the Windows copies (on the PC).** It can't be done from the Mac. Do it after A, so the copies get beta.75.
   - `C:\Users\akaAv\Lotus Source`
   - `C:\Users\akaAv\Lotus Beta`
   - `C:\Users\akaAv\Downloads\Lotus Source`
   - `C:\Users\akaAv\Downloads\Lotus Beta`

   Then run `pip install -r requirements.txt`. The PyObjC line only installs on macOS, so Windows skips it.

D. **Trusted-developers source zip (blocked).** `scripts/build_trusted_source.py` needs two things:
   - `LOTUS_SOURCE_ZIP_PASSWORD` set in the environment (Avize's password, never in chat or files);
   - `dist/Lotus Beta.exe`.

   Do it on the PC after A: the Windows build makes the beta.75 exe there. Then `pip install pyzipper`, run the script, and upload the zip to the latest release.

E. **Fix the account email links (verify email, and check password reset too).** The "verify your email" email that Lotus sends at sign-up opens `https://lotus-updates.firebaseapp.com/__/auth/action?mode=verifyEmail&oobCode=…&apiKey=&lang=en`. The page fails with "Error encountered: the selected page mode is invalid".
   - **Cause:** the link's `apiKey=` is empty, and Firebase's built-in action page needs it. Both `lotus/account.py` and `mobile/src/cloud.ts` send the email with `sendOobCode` (`VERIFY_EMAIL`, and `PASSWORD_RESET` for "forgot password"). Firebase builds the link, not Lotus, so the code is fine. The project's own settings leave the key out.
   - **Step 1, check:** open the Firebase console for `lotus-updates`.
     - Look at Project settings → General → "Web API Key". The web app "Lotus Desktop" exists.
     - If the key is blank, or is not the key in `account.py` (line 27), find out why in Google Cloud → APIs & Services → Credentials. The auto-created browser key may have been deleted or restricted.
     - Restoring the key may fix the links on its own.
   - **Step 2, the lasting fix if step 1 doesn't do it:** a small Lotus-owned action page on Firebase Hosting, for example `auth-action.html` on `lotus-updates.web.app`, plus Authentication → Templates → "Customize action URL" pointed at it.
     - The page reads `mode` and `oobCode` from the URL.
     - For `verifyEmail` it calls `accounts:update {oobCode}`.
     - For `resetPassword` it asks for a new password (at least `MIN_PASSWORD` characters), then calls `accounts:resetPassword {oobCode, newPassword}`.
     - It calls these with the Lotus public web key, in the Lotus navy style, with fixed professional text.
     - This no longer depends on the key in the link.
     - Deploy only the hosting change. Do not touch the OTA files already hosted there.
   - **Step 3, test with a throwaway account:**
     - sign up, click the verify link, and confirm `emailVerified` is true;
     - request a password reset, click the link, set a new password and sign in with it;
     - delete the throwaway account afterwards.
   - **Rename for the emails (Avize decided 2026-12-02: do it).** The emails currently sign off as "Your lotus-updates team". In the Firebase console, go to Project settings → General → "Public-facing name" and set it to `Lotus`, so every email users get says Lotus.
     - Only the public-facing name changes. The project ID `lotus-updates`, its URLs (`lotus-updates.firebaseapp.com`, `lotus-updates.web.app`) and the OTA hosting stay exactly as they are. The ID can't change anyway, and the apps depend on it.
     - Afterwards, check Authentication → Templates. The verify-email and password-reset templates should both show "Lotus" as the sender name and in the body. Edit the templates if they still say lotus-updates.
     - Confirm it with the throwaway-account test above.
   - **Status 2026-12-06 (done so far):**
     - Public-facing name and the email sender name are now `Lotus`.
     - Step 2's page is built and live on its **own** Hosting site, so the OTA site is never touched: `cloud/auth-site/` (commit 7f7c8e1) deploys to `https://lotus-account.web.app` (site `lotus-account` in project `lotus-updates`). Deploy: `cd cloud/auth-site && npx firebase-tools deploy --only hosting:lotus-account --project lotus-updates`. It handles `verifyEmail`, `resetPassword` and `recoverEmail`.
     - `lotus-account.web.app` is added to Authentication → Settings → Authorized domains.
   - **Result 2026-12-06 (with Avize's OK, using his Firebase CLI login):**
     - **The built-in links work now.** Links come out with `apiKey=` filled in (the project's web app key is set correctly now). Tested with a throwaway `@example.com` account, links generated by the admin API with no email sent: the verify link verified the account (`emailVerified: true`), and the reset link opened the "Reset your password" form with a valid code. The test account was deleted afterwards.
     - The reset email's sender name is now `Lotus` too (before, only the verify email had it).
     - **The custom action URL can't be set on the free Spark plan.** The admin API returns `EMAIL_TEMPLATE_UPDATE_NOT_ALLOWED`, the same block behind the console's "An error occurred updating action URL". So the emails keep using Firebase's built-in page. `lotus-account.web.app` stays deployed but unused; it would only be needed if Avize moves the project to Blaze and wants the Lotus-styled page.
     - Not tested: actually receiving the email in an inbox. The next real sign-up or "Forgot password?" (Account page on desktop, sign-in screen on phone, shown only while signed out) will confirm it.
   - **Never** deploy the OTA site (`ota_publish.sh`, site `lotus-updates`) without rebuilding both platforms' bundles first: `/tmp/lotus-fb` is gone, so a deploy would wipe the other platform's OTA files.

F. **Done 2026-12-06: Expo packages updated** (commit a957882): expo 58.1.1, expo-dev-client 58.0.22, expo-file-system 58.0.16, expo-updates 58.0.23 (expo itself had also fallen behind by then). Native change, so mobile is now **beta.21, runtime `0.1.0-beta.10`** (iOS build 8, Android versionCode 5); OTA published for both at runtime beta.10.
   - iPhone: reinstalled from `~/Lotus Source` (synced + `pod install` there first) → `0.1.0-beta.10` build 8, launches and stays running.
   - Galaxy: beta.10 APK (versionCode 5) installed with `adb install -r`, data kept; launches and More shows `v0.1.0-beta.21`. (If adb shows it as `unauthorized` even with USB debugging on, `adb kill-server` and reconnect.)

## 3. Things to know

- **Mobile versions:** an OTA update needs a `VERSION` bump in `App.tsx` plus a `patchNotes.ts` entry. A native change also needs the `app.json` version bumped (that version is the runtimeVersion) and a native rebuild.
- **iOS rebuild:**
  - `mobile/ios/` is git-ignored. Regenerate it with `npx expo prebuild -p ios --clean`.
  - Run `pod install` with `LANG=en_US.UTF-8`, or CocoaPods crashes.
  - `rebuild_ios.sh` picks the connected iPhone, waits for pairing (unlock the phone at plug-in), retries install, and re-points `EXUpdatesURL` to `ios-manifest.json`.
  - The weekly re-sign is automated (launchd, see section 1). After any `expo prebuild`/native change, run `rebuild_ios.sh` manually or wait for the next run.
- **Android build (Mac):**
  - Run `export JAVA_HOME="/Applications/Android Studio.app/Contents/jbr/Contents/Home" ANDROID_HOME=~/Library/Android/sdk`. Without `/Contents/Home`, Gradle refuses the path.
  - Then run `cd mobile && npx expo prebuild -p android`, followed by `cd android && ./gradlew assembleRelease`.
  - Emulators `FlexFit_Fold` / `FlexFit_Flip` (borrowed, don't modify):
    - fold with `adb emu fold` / `unfold`, or `adb emu posture 1|2|3`;
    - `uiautomator dump` hangs because the reactor never lets the UI go idle, so tap by coordinates;
    - when folded, take screenshots with `adb emu screenrecord screenshot <dir>`, because `adb screencap` returns black.
- **Firebase:**
  - Project `lotus-updates`, Firestore in nam5.
  - Rules are in `cloud/firestore.rules`.
  - Deploy with `cd cloud && firebase deploy --only firestore,auth`.
- **Mac app data** lives in `~/Library/Application Support/Lotus` when frozen. The Mac source copy is `~/Lotus Source`. The Mac repo clone is `~/Downloads/Lotus-Mac-Build`.

## 4. Design reference (how the redesign was designed)

The concept images are in `docs/design/concept-01.webp` … `concept-06.webp`. They are six Dribbble "Cyber Security AI" shots that Avize sent on 2026-12-02, covering an app, a dashboard, onboarding and a website.

How they were used:

- **Style reference only.**
  - What was taken: the dark navy/indigo base, glass cards, blue-to-cyan gradient buttons, the left-sidebar dashboard layout, the score ring and the onboarding screen flow.
  - What was not copied: the shots' "Cyber Ai" name, logo and robot artwork. The AI is always called **Lotus**, and the animated reactor is the artwork.
- **The six themes stayed.** They are now accent palettes on the navy/glass base (`lotus/ui/theme.py`, `BASE` + `ACCENTS`).
- **Real data only.** The dashboard, alerts and protected files show facts from local data (`lotus/insights.py`, `mobile/src/insights.ts`). Placeholder numbers are never used. When there is no data, the page says so.
- **Mockup first.** A clickable mockup was approved before any app code was written: https://claude.ai/artifact/AuMdZwh5QiZ28haUz8Eend (private to Avize's account).
- **Removed:** the old orb carousel (OrbNav) and the Matrix-rain background.

Behaviours that had to survive the redesign, and must keep working in any later design change:

- Gemini chat with streaming, `remember:` / `forget`, web-search intent and the personality.
- Scanner: quarantines, never deletes. The Downloads/drive target picker and the GitHub repo scan both still work.
- Updater: the update button, the staged self-update on Windows and macOS (macOS uses `ditto`), and the patch-notes popup after an update.
- Lotus-Lab (devbox) page and tools, Project Audit, Privacy Sweep, logs, report/feedback.
- Settings: keys, theme picker, run-at-login, timezone clock.
- Fixed professional text, with no personality, in scan results, alerts, quarantine reports and update dialogs.
- The `_register_section` navigation rule (CLAUDE.md rule 7) and no hard-coded colours in pages.
