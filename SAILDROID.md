# SailDroid

A fork of [zixing131/sailfish-arm64-apk](https://github.com/zixing131/sailfish-arm64-apk), which runs the real Sailfish OS 5.2.0.22 (ARM64) inside an ordinary Android app, without root. All of the hard work is theirs. Not affiliated with Jolla.

## What this fork changes

- Sailfish starts in the phone's language, or English if Sailfish doesn't have it. Upstream always starts in Chinese.
- Changing the language in Sailfish's settings restarts the session, so the change is visible at once.
- All Sailfish translations are included. Upstream keeps only Chinese and English.
- The Android screens (display settings, local RPM installer, permission messages) are in English, or in Chinese on a Chinese phone.
- The app is called SailDroid, except on a Chinese phone.
- The SSH server (`sfos-sshd`) and the Sailfish Club store are left out: the upstream repository has neither their source nor a build recipe. The SSH switch in Developer tools therefore does nothing. `--keep-unverified` puts them back.

Some text added by upstream's native code is still Chinese, mainly on the Developer tools and Storage pages.

## How it is built

Upstream's repository can't build the whole app, because some inputs are missing from it. `android/repack.py` therefore takes the native files from upstream's 0.9.6 release APK, checked by SHA-256, and adds the Java app and resources built from this repository. Translations come from the same Sailfish image upstream uses, also checked by SHA-256.

You need Python 3 with `pyelftools` and `zstandard`, JDK 21, Android SDK Platform 36 and Build Tools 36.0.0. `lbzip2` makes it faster.

```sh
python3 android/build-probe.py --release \
  --repack 0.9.6_release.apk 7fadc6c2e6ed6587fdbb423daf7d16bcaf9bc39de709b120bbbdec57e99c713e \
  --translations-from sailfishos-vince-release-5.2.0.22-devel-20261030.zip
```

The APK has a different signature from upstream's, so Android won't install it over upstream's app. Uninstalling that app deletes its data.

## CI

`.github/workflows/saildroid.yml` runs the same build. It uploads the APK only in a private repository, because the APK contains Jolla's proprietary software and Jolla's [terms](https://jolla.com/sailfish-eula) don't allow passing that on. Don't publish the APKs.

To keep one signing key between builds, make a key and add the repository secrets `KEYSTORE_BASE64` and `KEYSTORE_PASSWORD`:

```sh
keytool -genkeypair -keystore saildroid.jks -alias saildroid -keyalg RSA -keysize 4096 -validity 10000 -dname CN=SailDroid
base64 -w0 saildroid.jks
```

## Licence

Upstream has no licence file, so its code is not open source, and neither is this fork.
