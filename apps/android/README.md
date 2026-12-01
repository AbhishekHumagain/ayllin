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

Start Ayllin from the repository root with `make start`. In the app, turn off sample mode and use `http://127.0.0.1:8000` for a physical phone with USB forwarding. For an emulator use `http://10.0.2.2:8000`. These HTTP loopback exceptions exist only in debug builds. Use HTTPS for remote servers and release builds.

Username is `ayllin`; enter your existing dashboard password locally. Passwords remain in memory and clear when you leave the app. Android speech recognition may use the selected device provider; voice availability depends on installed services. Server speech uses the optional local Piper engine/model; see the repository’s `docs/LOCAL_VOICE.md`.

The new package installs alongside the old Lumi package rather than replacing it. Reconfigure connection settings in Ayllin; the old app’s username will no longer authenticate. The debug APK and lint are checked in CI. Release signing, device enrollment and physical-device regression testing remain release work.
