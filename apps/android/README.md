# Ayllin Voice — Android companion

Native Kotlin Android Studio project for the user-reported **Nothing Phone (3a), Nothing OS 5.0, Android 17**. The app is named Ayllin Voice; the proposed future wake phrase is **Hey Aylliln**. It does not change the Ayllin backend/product name.

## Implemented source

- Native Android UI with a microphone button, typed questions, stop control, read-aloud toggle, and status shortcuts.
- On-device Android speech recognition when available. If unavailable, typed input remains usable; the system speech provider requires an explicit user checkbox because it may send speech to its provider.
- Android text-to-speech with the configured voice. Choose an installed on-device voice for private/offline speech.
- Synthetic demo mode enabled by default; demo replies never contact Ayllin.
- Authenticated read-only live requests to `POST /api/voice/query` for priorities, job-email summaries, project notes, and Discord delivery status. Responses are deterministic, not LLM/tool execution.
- HTTPS required for server access. Debug builds permit emulator/USB loopback HTTP only. Redirects are not followed. No certificate-validation bypass.
- Password is entered locally, not saved in app preferences, backups, instance state, or source. Credentials clear when leaving the activity; no logs/analytics/raw-audio persistence are implemented. No email/OAuth/Discord provider credentials are copied to the phone.
- Private replies are shown/spoken only while the activity is active and the device is unlocked. Recording/TTS stop when leaving the activity. Screenshots/recents previews are protected with FLAG_SECURE.

**Not implemented:** wake-word detection, always-listening services, lock-screen/background interaction, default-assistant role, Android push-notification infrastructure, persistent token pairing, or external action approvals. Discord remains the existing notification delivery channel. The app never sends emails, submits applications/coursework, changes calendars, or approves actions.

## Build prerequisites

This project source has not been compiled or installed on a device in this environment. This Mac has no working Java runtime, Android Studio, Gradle installation, or Android SDK at the usual path.

1. Install [Android Studio](https://developer.android.com/studio) from Google.
2. Open this `android` directory as the project.
3. Use **JDK 17 or compatible supported JDK** for Gradle (Android Studio's supported bundled JDK is suitable when compatible).
4. Install **Android SDK Platform 37** and the required SDK build tools using SDK Manager. Let Android Studio create the ignored `local.properties` SDK path.
5. Sync Gradle. The project pins **AGP 9.2.1** (built-in Kotlin) and **Gradle 9.4.1**, with the distribution SHA-256 pinned. The downloaded wrapper JAR was verified against Gradle's published checksum.
6. Select the `app` run configuration and an emulator or your USB-connected phone. Build and Run.

Terminal, once JDK and SDK exist:

```sh
cd android
./gradlew assembleDebug
./gradlew lintDebug
```

Output APK: `app/build/outputs/apk/debug/app-debug.apk`. No APK exists until a successful build. Release signing/distribution is deferred; never commit signing keys or passwords.

Compatibility references: [AGP 9.2](https://developer.android.com/build/releases/agp-9-2-0-release-notes), [Android 17 SDK](https://developer.android.com/about/versions/17/setup-sdk).

## First run: synthetic demo

Leave **Demo mode** checked. Use the text shortcuts or typed input. Tap-to-talk asks for microphone permission when you first use it. If on-device speech is unavailable, type instead or explicitly choose the network-capable phone recognition service. Demo speech still depends on installed Android speech services; no real Ayllin data is fetched in demo mode.

## Connect to the running Mac over USB (debug only)

1. Start the existing backend from the parent Ayllin directory with `./scripts/demo`.
2. On the phone, enable Developer options and USB debugging, connect by USB, and approve only your own Mac's debugging authorization prompt.
3. In Android Studio's terminal, run:

```sh
adb devices
adb reverse tcp:8000 tcp:8000
```

4. In the app, uncheck Demo mode. Set server address to **http://127.0.0.1:8000**. This is the explicit USB reverse tunnel; it does not open the Mac service to your LAN or the internet.
5. Enter the existing dashboard password locally (from the parent project's `.data/dashboard-password`). Username is fixed to `ayllin`.
6. Ask “What are my priorities?”, “Any job emails?”, “Project status?”, or “Discord notifications?”. The phone must be unlocked and the app open. The stop button cancels listening/speaking and discards any in-flight response; it cannot undo a read already sent.
7. Remove the tunnel when done: `adb reverse --remove tcp:8000`. Revoke debugging authorization in phone settings when appropriate.

Android emulator alternative: **http://10.0.2.2:8000** in a debug build. Release builds reject both cleartext options. For untethered use, first configure an authenticated private HTTPS endpoint/VPN on an always-available backend host. `127.0.0.1` on the phone does not reach the Mac without the explicit reverse tunnel.

## Device acceptance checklist

- Build/sync/lint and launch on the actual Android 17 device.
- Verify padding, large fonts, rotation, keyboard, and talk/stop controls.
- Denying microphone permission leaves text fully usable.
- Confirm on-device recognition availability; test explicit system-provider consent and provider failures.
- Verify login failure, offline server, invalid certificate, and oversized response handling.
- Confirm typed/voice queries return current backend data with timestamps where relevant.
- Leave/lock the app during capture, request, and TTS: no continuing recording/private reply; reenter password on return.
- Confirm demo replies remain clearly synthetic.
- Compare spoken project notes with the current saved `PROJECT_STATUS.md`; this does not continuously inspect other chats or run commands.

## Roadmap

1. Build and validate this push-to-talk source on your phone.
2. Replace password-in-memory Basic auth with scoped, revocable device pairing backed by Android Keystore, and configure secure untethered access.
3. Add provider-specific on-device speech/TTS settings and actual device tests.
4. Evaluate a licensed custom wake-word engine for “Hey Aylliln”. Verify permissions, false wakes, battery use, and foreground/background lifecycle before enabling it. No wake-word account, paid service, or microphone permission has been activated by creating this project.
5. Consider Android's default-assistant integration only if needed and explicitly chosen. Screen-off listening is not promised by this scaffold.

## VS Code / Homebrew SDK location (this Mac)

The project's ignored `local.properties` now points to the installed command-line tool root:

```properties
sdk.dir=/opt/homebrew/share/android-commandlinetools
```

The tools were installed, but SDK platform/build packages were not. Google's current package listing names the Android 17 base platform **`platforms;android-37.0`**, not `platforms;android-37`. Finish installation in your terminal, review the SDK license, and accept only if you agree:

```sh
export JAVA_HOME="$(/usr/libexec/java_home -v 17)"
sdkmanager --sdk_root=/opt/homebrew/share/android-commandlinetools \
  "platform-tools" "platforms;android-37.0" "build-tools;36.0.0"
cd "/path/to/ayllin/android"
./gradlew assembleDebug lintDebug --console=plain
```

Java 17 and Java 27 are installed; the project should use the verified compatible Java 17 build environment. The SDK installer currently stops at Google's license acceptance prompt. It was cancelled without accepting on your behalf. SDK packages and the native build remain pending until you complete that step. Homebrew's installed `sdkmanager` currently emits a deprecation notice, but it still lists and installs packages; Google's replacement is `android sdk`.

## Interface v0.2.0

Home, Voice, and Settings now have separate tabs. Home contains priorities and real workspace metrics after connection; Voice contains tap-to-talk, typed input, a stop control, and the response card; Settings contains server/password, demo, read-aloud, and speech-fallback choices. Demo starts with blank live metrics so it cannot be confused with real imports. Turn off Preview with demo replies and choose Connect & refresh workspace to load authenticated values. The latest source was successfully built/linted and installed on the connected A059 device; visual and voice acceptance testing remains manual.

## Nepali voice preference (v0.3.0)

Settings → Voice & privacy now defaults to Nepali spoken replies. The backend returns deterministic Nepali summaries for priorities, vacancy emails, project progress, and notifications. Original job/priority titles may remain in their source language. Speech recognition input remains English in this increment; typed Nepali topic queries are supported by the backend. This is not a general translation or multilingual conversation model.

Use **Choose & preview voice** to audition Nepali voices exposed by the phone's current TTS engine and select a female-sounding option. Android's standard Voice API has no reliable gender field, so automatic gender selection is not claimed. The saved preference is the voice name; changing pitch is not used to pretend to select a female voice. Availability depends on the installed engine/voice pack.

Only installed on-device voices are eligible by default. **Allow network TTS voices** is off; enabling it explicitly permits the engine to send reply text to its provider. If no eligible Nepali voice is installed, replies remain readable text with a clear status message. **Phone voice data** opens the current engine's voice-data activity; select/install Nepali if offered, return, and tap **Refresh installed voices**. Voice/engine download, provider terms, and actual voice gender/quality need user review on the phone. No new cloud speech account, paid service, or silently networked TTS fallback is introduced.

## English replies with a Nepali voice (v0.3.1)

User clarified the preference: English content with a Nepali-sounding female voice, rather than Nepali-language replies. The Android app now always requests `en-US` answers and uses English demo/sample text. The Settings switch **Read English replies with a Nepali voice** controls TTS voice locale independently of reply language. This supersedes the app's earlier Nepali-replies default; backend Nepali templates remain available for other explicit requests.

Choose & preview an installed Nepali voice and judge its English pronunciation yourself. A Nepali-language TTS voice is not guaranteed to produce natural Nepali-accented English, and gender metadata is not standardized. If the current engine lacks an appropriate voice, the app reports that and keeps text replies usable; it does not silently select a cloud provider. Network TTS remains explicit opt-in. No voice or accent has been claimed audibly verified on the phone.

## Dedicated male voice (v0.4.0)

The default speech option is now **Natural English male voice · Ayllin server**. It uses the fixed **Ryan high-quality Piper voice**, not a phone Nepali voice or a pitch-shifted substitute. It is not Gemini's proprietary app voice and no exact-match quality claim is made. Preview it with your server connected before deciding whether you like the sound.

Connect the server in Settings, leave Natural English male voice enabled, and choose Preview selected voice. English reply text goes only to your configured Ayllin backend, where the neural engine synthesizes WAV audio locally. Audio returns through the existing authenticated/private connection. Stop, leaving the app, or locking it stops playback and removes its temporary private cache file. No cloud TTS account or API billing is involved. Demo replies still need a server connection to use this server-generated voice.

If the backend/model is unavailable, the app keeps the text reply and reports the speech error instead of silently switching to a different voice. Disable the server voice switch to use explicitly selected English phone voices. Existing network phone-voice opt-in remains separate. Voice preferences from the older Nepali versions no longer choose the default voice.

Backend setup for another host: install the `voice` extra (`uv sync --frozen --extra voice`), place the model/config under the selected AYLLIN_DATA_DIR/voices, and start the backend. The local demo launcher enables the voice extra when that fixed model exists. See parent `docs/LOCAL_VOICE.md` for source/license and resource details. A bare container image without the extra/model returns a clear 503; Docker voice deployment has not been verified.
