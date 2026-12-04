# Lotus — Handoff (state on 2026-12-02)

`CLAUDE.md` holds the stable facts and rules. This file is the current state and the to-do list for the next session (planned for Sunday, when Avize's weekly usage resets). Start by running `git pull` in the repo clone.

## 1. Where things stand

**Desktop: `0.1.0-beta.74` is released on GitHub as Latest.**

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
- **iOS re-sign status (2026-12-04, by Devin):** re-signed and reinstalled beta.18 today — provisioning profile good to ~Dec 11. The weekly re-sign is automated on the Mac via launchd job `com.avize.lotus-ios-resign` (Wed + Sun 8pm) → `~/.local/bin/lotus-ios-resign.sh` → `rebuild_ios.sh`; logs at `~/Library/Logs/lotus-ios-resign.log`, iPhone Reminders at 7:30pm, failure notifications on the Mac. No manual resign needed on the Wed/Sun schedule unless a run fails.

## 2. To do on Sunday (in this order)

> **When this list is done, delete it (Avize's instruction).** As soon as every change and fix below is finished, tested and shipped, and every copy is synced (CLAUDE.md rule 5), remove this whole section 2 from HANDOFF.md so a later session doesn't take it for open work.
> - Update section 1 ("Where things stand") with the results: the new versions and anything still open.
> - Keep sections 3 and 4.
> - Commit and push that, and copy it to the other HANDOFF/handoff copies.
>
> If an item can't be finished, leave only that item here, with a note saying why.

1. **Check the Windows build for beta.74.** Publishing a release starts `.github/workflows/windows-beta.yml` on its own. Confirm that run succeeded and that the `v0.1.0-beta.74` release has `Lotus.Beta.exe` and `Lotus.Beta.zip` (`gh release view v0.1.0-beta.74`).
2. **Sync the Windows copies** (CLAUDE.md rule 5). Bring each folder up to `main`, leaving out `.venv`, `build`, `dist`, `memory`, `config`, `*.pyc` and secrets:
   - `C:\Users\akaAv\Lotus Source`
   - `C:\Users\akaAv\Lotus Beta`
   - `C:\Users\akaAv\Downloads\Lotus Source`
   - `C:\Users\akaAv\Downloads\Lotus Beta`

   Then run `pip install -r requirements.txt`. The PyObjC line only installs on macOS, so Windows skips it.
3. **Trusted-developers source zip.** Releases beta.72 to beta.74 are missing `Lotus.Source.Trusted.Developers.zip` (beta.71 had it). Build it with `python scripts/build_trusted_source.py` and upload it to the latest release.
4. **Android rebuild of the mobile app.** This Mac has never built Android: there is no `android/` folder yet, and the Android SDK and Java are present but untested. Steps:
   - `npx expo prebuild -p android`
   - Build a release APK or AAB with the bumped `versionCode` 3.
   - Install it on a device or emulator and check the fingerprint lock.

   Expect a few rounds of setup fixes. Node 22 is at `~/.local/node22/bin` on the Mac.
5. **iPhone Duo design test of the mobile app (on the Mac, not the PC: it needs Xcode).** Repeat the phase 5 simulator checks on the foldable iPhone Duo.
   - Ready on the Mac: the simulator "iPhone Duo" (UDID `4CAF5FF2-F72A-4125-AED2-5FC28618239F`, iOS 27.2).
   - The current build already allows it: `UIRequiresFullScreen` is false and no screen reads `Dimensions.get` (that would freeze the layout at launch).
   - `app.json` locks the app to portrait. If the open (unfolded) screen shows black bars or a letterboxed layout, that lock is the first thing to look at. Change it only if Avize agrees.
   - Claude: follow the `app-resizability` skill. Use the simulator tool's `set_posture` for each of the three postures: closed (outer screen), half_open and open (inner screen). In each posture, check every tab (Home, Ask, Scan, Privacy, More) and the lock screen, and take a screenshot.
   - Things to check:
     - nothing is cut off or stretched;
     - the bottom tab bar and the reactor stay centred;
     - cards use the extra width on the inner screen;
     - the app keeps its state when the hinge moves.
   - Put the hinge back to closed when done. Report the findings before fixing anything.
6. **Android fold and flip design test (on the Mac, after the Android build in step 4).** Do the same checks as step 5 on Android foldables.
   - Emulators already on the Mac, both on Android 37 with Play Store and a hinge sensor:
     - `FlexFit_Fold`: Pixel 9 Pro Fold profile, a book-style fold.
     - `FlexFit_Flip`: 6.7in Foldable profile, a clamshell flip.

     They were made for another project. Use them as they are and don't change their settings. If a change is needed, clone a new AVD instead.
   - Start one with `~/Library/Android/sdk/emulator/emulator -avd FlexFit_Fold`, then install with `adb install <apk>`.
   - Fold and unfold with the emulator's side toolbar (the fold buttons) or `adb emu fold` / `adb emu unfold`.
   - Java is not on PATH. For Gradle, set `export JAVA_HOME="/Applications/Android Studio.app/Contents/jbr"`.
   - **Main risk:** `app.json` locks the app to portrait. Android 16 and later ignore orientation locks on large screens (the unfolded Fold) for apps that target the new SDK. So on the inner screen, Lotus can show up in landscape whatever the lock says. Check that every tab still lays out in landscape.
   - **Fold, folded and unfolded:**
     - every tab and the lock screen;
     - rotate while unfolded;
     - the app keeps its state when folding or unfolding;
     - cards use the extra width;
     - the bottom tab bar stays reachable.
   - **Flip:**
     - Main screen, open: every tab and the lock screen.
     - Half-open: the app must stay usable and not freeze.
     - Closed: the cover screen. Android may only show the app there if the user allows it. Note what it does rather than forcing it.
   - On both:
     - the fingerprint lock works (the emulator's Extended controls → Fingerprint → Touch sensor);
     - the keyboard doesn't cover the Ask input (`softwareKeyboardLayoutMode` is `resize`).
   - Take screenshots of each posture. Report findings before fixing anything.
7. **Fix the account email links (verify email, and check password reset too).** The "verify your email" email that Lotus sends at sign-up opens `https://lotus-updates.firebaseapp.com/__/auth/action?mode=verifyEmail&oobCode=…&apiKey=&lang=en`. The page fails with "Error encountered: the selected page mode is invalid".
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
8. Optional: refresh the 3 Expo packages that are one patch behind (`npx expo install --check`).
9. **Port the mobile animated reactor logo to desktop (Avize request 2026-12-04).** The mobile app's reactor is the design piece that makes Lotus feel alive — bring the same look to the desktop app.
   - **Source of truth:** `mobile/src/ui.tsx` → `Reactor` (~line 71). Design: a glowing gradient core inside counter-rotating partial rings (three rings — two spin clockwise, one counter-clockwise) plus a slow breathing pulse on the core. It recolors per accent palette.
   - **Desktop targets:**
     - `lotus/ui/shell.py` → `BrandMark` — currently a *static* mini reactor in the sidebar. Replace with an animated version at the same ~34px size.
     - `lotus/ui/widgets.py` → `ReactorWidget` — the bigger one on splash/lock/onboarding (~120–220px). Upgrade it to the same mobile design so all platforms match.
   - **PyQt6 approach:** `QTimer`-driven `paintEvent` (the existing widgets already do this). Rings = partial arcs via `QPainter.drawArc` / rotated pens — NOT full ellipses, the mobile look is segmented arcs with gaps. Core = `QRadialGradient` or `QLinearGradient` (glow → accentTo → accentFrom), pulsing scale ~0.92→1.06.
   - **Colors:** map mobile `C.glow` / `C.accentFrom` / `C.accentTo` / `C.onAccent` to `theme.py` `ACCENTS` entries — all six accent palettes must recolor it on theme switch, no hard-coded colours (CLAUDE.md rule 7).
   - **Click pulse (the fun part, Avize's words: "a cheeky little pulse on click whenever users click the reactor logo for any reason"):** make `BrandMark` (and `ReactorWidget` where it sits in an interactive spot) clickable. Any click fires a one-shot pulse — a quick overshooting scale/brightness bump that settles back — on top of the ambient animation. Keep it subtle and playful, ~300–400ms ease-out. It should fire on *every* click, not be rate-limited into uselessness.
   - Verify on both Windows and macOS builds; check `python scripts/check.py` and the UI smoke test.

## 3. Things to know

- **Mobile versions:** an OTA update needs a `VERSION` bump in `App.tsx` plus a `patchNotes.ts` entry. A native change also needs the `app.json` version bumped (that version is the runtimeVersion) and a native rebuild.
- **iOS rebuild:**
  - `mobile/ios/` is git-ignored. Regenerate it with `npx expo prebuild -p ios --clean`.
  - Run `pod install` with `LANG=en_US.UTF-8`, or CocoaPods crashes.
  - `rebuild_ios.sh` picks the connected iPhone, waits for pairing (unlock the phone at plug-in), retries install, and re-points `EXUpdatesURL` to `ios-manifest.json`.
  - The weekly re-sign is automated (launchd, see section 1). After any `expo prebuild`/native change, run `rebuild_ios.sh` manually or wait for the next run.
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
