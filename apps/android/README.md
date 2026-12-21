# Ayllin Android companion

Native Kotlin companion for the Ayllin API, package `com.ayllin.companion`. Includes overview, typed questions, push-to-talk and server-generated local male speech. No continuous listening or custom “Hey Ayllin” wake word is implemented.

## Build with VS Code or a terminal

Requires JDK 17, Android command-line tools, SDK platform 37.0 and build tools 36.0.0. Configure `sdk.dir=/absolute/path/to/Android/sdk` in this directory’s ignored `local.properties`, or set `ANDROID_HOME`.

```sh
cd apps/android
./gradlew assembleDebug lintDebug --console=plain
```

APK: `app/build/outputs/apk/debug/app-debug.apk`. The Gradle wrapper includes a distribution checksum. Android Studio is optional.

## Install and connect

Enable USB debugging on your own phone, connect it by USB and approve the phone’s debugging prompt. Add the Android SDK `platform-tools` directory to PATH, then:

```sh
adb devices
./gradlew installDebug
adb reverse tcp:8000 tcp:8000
```

Version 0.6 opens Settings when sign-in is needed. The deployed HTTPS API is already selected: `https://api.ayllin.abhishekhumagain.com.np`. Leave demo mode off, enter the **cloud workspace password used on the website**, and tap **Connect & refresh workspace**. Successful connections show Gmail/LinkedIn states and server voice readiness. Failures stay visible with a specific password, DNS, timeout, certificate or HTTP error instead of a generic toast.

Username is `ayllin`. Passwords remain in memory and clear when you leave the app; reopening prompts for sign-in. Website browser sessions do not automatically sign in the native app. No password is embedded or saved.

For local development only, start Ayllin with `make start` and use `http://127.0.0.1:8000` with USB forwarding, or `http://10.0.2.2:8000` in an emulator. HTTP loopback exceptions exist only in debug builds. The deployed HTTPS API needs no USB forwarding.

Android speech recognition depends on installed services. Server speech uses Piper and the model on the hosted API; see `docs/LOCAL_VOICE.md`. A missing server model does not block typed questions or the dashboard.

The new package installs alongside the old Lumi package rather than replacing it. Reconfigure connection settings in Ayllin; the old app’s username will no longer authenticate. The debug APK and lint are checked in CI. Release signing, device enrollment and physical-device regression testing remain release work.


## Conversations

The Voice page uses Ollama conversations on the selected backend. Connect first to check model readiness and resume your previous conversation. **New conversation** starts a fresh thread, and **Saved conversations** reopens history shared with the web. Follow-up questions keep their server context. Only the conversation ID is persisted on the phone. The transcript displays the latest 20 messages and source titles; manage explicit long-term preferences and delete conversations from the web dashboard. The backend must be upgraded and Ollama configured before using Android 0.6 chat. Missing speech weights do not prevent text conversation.
