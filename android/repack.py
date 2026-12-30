"""Reuse the native files of a pinned release APK around a rebuilt Java app."""
import hashlib
import io
import shutil
import subprocess
import tarfile
import tempfile
import threading
import zipfile

from native_payload import ROOTFS, VINCE_SHA256

LIB = 'lib/arm64-v8a/'
# Rebuilt here, so never taken from the release.
REBUILT = ('AndroidManifest.xml', 'classes.dex', 'resources.arsc', 'res/', 'META-INF/')
# In the release APK, but nothing in this repository builds or downloads them.
UNVERIFIED = (LIB + 'libsf_sfos-sshd.so', LIB + 'libsf_harbour-sailfishclub-repo.so', 'assets/sailfishclub.zip')
TRANSLATIONS = 'usr/share/translations/'


def check(source, expected, what):
    digest = hashlib.sha256()
    for chunk in iter(lambda: source.read(1 << 20), b''):
        digest.update(chunk)
    if digest.hexdigest() != expected.lower():
        raise ValueError(f'{what}: SHA-256 is {digest.hexdigest()}, expected {expected}')
    source.seek(0)


def open_rootfs(stream):
    """Open the bzip2 tar as a stream, on every core when lbzip2 is installed."""
    if not shutil.which('lbzip2'):
        return tarfile.open(fileobj=stream, mode='r|bz2', bufsize=1 << 20)
    process = subprocess.Popen(['lbzip2', '-dc'], stdin=subprocess.PIPE, stdout=subprocess.PIPE)

    def feed():
        with process.stdin as target:
            shutil.copyfileobj(stream, target, 1 << 20)

    threading.Thread(target=feed, daemon=True).start()
    return tarfile.open(fileobj=process.stdout, mode='r|', bufsize=1 << 20)


def translations(vince, known):
    """Yield the image's translation catalogs that the release left out."""
    with vince.open('rb') as source:
        check(source, VINCE_SHA256, 'Vince image')
        with zipfile.ZipFile(source) as image, image.open(ROOTFS) as stream, \
                open_rootfs(stream) as archive:
            for member in archive:
                name = member.name.removeprefix('./')
                if (member.isfile() and name.startswith(TRANSLATIONS) and name.endswith('.qm')
                        and '/' not in name[len(TRANSLATIONS):] and '\\' not in name and name not in known):
                    yield name, archive.extractfile(member).read()


def add_release(apk, path, digest, vince=None, keep_unverified=False):
    with path.open('rb') as source:
        check(source, digest, 'release APK')
        with zipfile.ZipFile(source) as release:
            names = release.namelist()
            missing = set(UNVERIFIED) - set(names)
            if missing:
                raise ValueError(f'the release changed, review it again: missing {sorted(missing)}')
            skip = REBUILT if keep_unverified else REBUILT + UNVERIFIED
            for info in release.infolist():
                if info.filename.startswith(skip) or info.filename == 'assets/desktop.zip':
                    continue
                apk.writestr(info.filename, release.read(info), info.compress_type)
            if not vince:
                apk.writestr('assets/desktop.zip', release.read('assets/desktop.zip'), zipfile.ZIP_STORED)
                return
            with zipfile.ZipFile(io.BytesIO(release.read('assets/accounts.zip'))) as accounts:
                known = set(accounts.namelist())
            with tempfile.TemporaryFile() as desktop:
                with release.open('assets/desktop.zip') as original:
                    shutil.copyfileobj(original, desktop)
                with zipfile.ZipFile(desktop, 'a', zipfile.ZIP_DEFLATED) as archive:
                    known.update(archive.namelist())
                    count = size = 0
                    for name, data in translations(vince, known):
                        archive.writestr(name, data)
                        count, size = count + 1, size + len(data)
                if not count:
                    raise ValueError('no translations found in the Vince image')
                print(f'Added {count} translation catalogs, {size >> 20} MiB')
                desktop.seek(0)
                entry = zipfile.ZipInfo('assets/desktop.zip')
                with apk.open(entry, 'w') as target:
                    shutil.copyfileobj(desktop, target, 1 << 20)
