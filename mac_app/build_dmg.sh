#!/bin/bash
# Builds BackOS.app (arm64 and x86_64 in one bundle) and BackOS.dmg.
#
#   ./build_dmg.sh            local build in mac_app/dist, signed with the same Developer ID identity
#   ./build_dmg.sh --release  Developer ID, notarised and stapled, written to
#                             docs/beamer-releases/<version>/ beside the repository as Beamer-<version>.dmg, with nothing left in dist
#
# The version is the repo-root VERSION file and the build number is the commit count, so a release
# rebuilt from the same commit carries the same numbers. Nothing here uploads anywhere but Apple's
# notary service.

set -euo pipefail

SCRIPT_DIR="$(cd "$(dirname "${BASH_SOURCE[0]}")" && pwd)"
PROJECT_DIR="$(cd "$SCRIPT_DIR/.." && pwd)"
APP="$SCRIPT_DIR/dist/BackOS.app"
DMG="$SCRIPT_DIR/dist/BackOS.dmg"
RELEASE=0
case "${1:-}" in
    "") ;;
    --release) RELEASE=1 ;;
    *) echo "usage: $0 [--release]" >&2; exit 2 ;;
esac

STAGING_DIR="$(mktemp -d "${TMPDIR:-/private/tmp}/BackOS.build.XXXXXX")"
cleanup() {
    rm -rf "${STAGING_DIR:?}"
    # A release is copied out, so the staged app goes: Spotlight would offer it beside the installed one.
    if [ "$RELEASE" -eq 1 ]; then rm -rf "${SCRIPT_DIR:?}/build" "${SCRIPT_DIR:?}/dist"; fi
}
trap cleanup EXIT

cd "$SCRIPT_DIR"
if [ -d "/Applications/Xcode.app/Contents/Developer" ]; then
    export DEVELOPER_DIR="/Applications/Xcode.app/Contents/Developer"
else
    export DEVELOPER_DIR="/Library/Developer/CommandLineTools"
fi
VERSION="$(tr -d '[:space:]' < "$PROJECT_DIR/VERSION")"
export BEAMER_BUILD="$(git -C "$PROJECT_DIR" rev-list --count HEAD)"

xcrun clang --version

if [ "$RELEASE" -eq 1 ]; then
    # docs/ holds working notes, not build output, and is excluded from this check; anything else
    # uncommitted would ship code that no commit records.
    if [ -n "$(git -C "$PROJECT_DIR" status --porcelain -- . ':(exclude)docs')" ]; then
        echo "uncommitted changes outside docs/ - commit them so the release matches a commit" >&2
        exit 1
    fi
    IDENTITY="Developer ID Application: Toby Kalkman (YNL35YT683)"
    KEY_DIR="$HOME/.appstoreconnect"
    KEY_ID="$(cat "$KEY_DIR/key_id")"
    [ -f "$KEY_DIR/private_keys/AuthKey_$KEY_ID.p8" ] && [ -s "$KEY_DIR/issuer_id" ] \
        || { echo "the pinned App Store Connect key is missing from $KEY_DIR" >&2; exit 1; }
    RELEASE_DIR="${BEAMER_RELEASE_DIR:-$(cd "$PROJECT_DIR/.." && pwd)/docs/beamer-releases/$VERSION}"
    echo "Release build of BackOS $VERSION ($BEAMER_BUILD) from $(git -C "$PROJECT_DIR" rev-parse --short HEAD)"
else
    # The release identity too: macOS keys the privacy grants to it, so a local install over a
    # release keeps Accessibility and Input Monitoring instead of silently losing them.
    IDENTITY="${BEAMER_SIGN_IDENTITY:-Developer ID Application: Toby Kalkman (YNL35YT683)}"
    echo "Local build of BackOS $VERSION ($BEAMER_BUILD); not for release distribution"
fi

# WindowsOS: a self-signed identity in a keychain of its own (BEAMER_SIGN_KEYCHAIN, its password in
# the file BEAMER_SIGN_KEYCHAIN_PASS_FILE). Its certificate is fixed, so the designated requirement
# (identifier + certificate leaf) survives a rebuild and the privacy grants stay, which an ad-hoc
# cdhash does not. The keychain is unlocked here, so it works over SSH. Never for a release.
SIGN_KEYCHAIN=""
if [ -n "${BEAMER_SIGN_KEYCHAIN:-}" ] && [ "$RELEASE" -eq 0 ]; then
    SIGN_KEYCHAIN="$BEAMER_SIGN_KEYCHAIN"
    # The password never goes on a command line (ps shows argv): bash's own `read` takes it from the
    # file and `security -i` takes the unlock command from stdin. A bare `security unlock-keychain`
    # reading stdin is no good, it prompts on the terminal whenever there is one.
    IFS= read -r SIGN_KEYCHAIN_PASS < "${BEAMER_SIGN_KEYCHAIN_PASS_FILE:?BEAMER_SIGN_KEYCHAIN_PASS_FILE is not set}" || true
    case "$SIGN_KEYCHAIN_PASS$SIGN_KEYCHAIN" in
        *[[:space:]\"\'\\]*) echo "the keychain password or path has a space, quote or backslash; security -i cannot take it" >&2; exit 1 ;;
    esac
    printf 'unlock-keychain -p "%s" "%s"\n' "$SIGN_KEYCHAIN_PASS" "$SIGN_KEYCHAIN" | security -i
    unset SIGN_KEYCHAIN_PASS
fi

PIN_CHECK="$PROJECT_DIR/tools/mac_runtime.py"
# WindowsOS: the local build runs on the python.org 3.14 framework (5047161), not upstream's pinned
# 3.12.10. A local build defaults BEAMER_PYTHON to 3.14; the pin check runs only when the python is
# the pinned 3.12.10, and always on a release (where a mismatch still stops the build).
if [ "$RELEASE" -eq 0 ]; then
    BEAMER_PYTHON="${BEAMER_PYTHON:-/Library/Frameworks/Python.framework/Versions/3.14/bin/python3}"
fi
BEAMER_PYTHON="${BEAMER_PYTHON:-/Library/Frameworks/Python.framework/Versions/3.12/bin/python3}"
[ -x "$BEAMER_PYTHON" ] || { echo 'Install the pinned Python.org 3.12.10 universal2 framework, or set BEAMER_PYTHON to it' >&2; exit 1; }
pin_check() {  # pin_check PYTHON ARGS...: upstream's runtime pin, skipped on a local non-3.12.10 build
    local py="$1"; shift
    if [ "$RELEASE" -eq 1 ] || [ "$("$py" -c 'import sys; print(sys.version_info[:3] == (3, 12, 10))')" = True ]; then
        "$py" -B "$PIN_CHECK" "$@"
    else
        echo "WindowsOS: pin check of Python.org 3.12.10 skipped ($("$py" -c 'import sys; print(sys.version.split()[0])'), local build)"
    fi
}
pin_check "$BEAMER_PYTHON" --builder
if [ ! -x ".venv/bin/python3" ]; then
    "$BEAMER_PYTHON" -B -m venv .venv
fi
# A reused venv must have the same provenance as a fresh one.
pin_check .venv/bin/python3 --builder
.venv/bin/python3 -m pip install -q -r requirements-mac.txt

rm -rf "$SCRIPT_DIR/build" "$SCRIPT_DIR/dist"
# BackOS: o .icns completo (16/32 em 1x inclusive) sai do iconset pelo iconutil; o do Pillow
# (tools/backos_icone.py) fica como reserva quando o iconutil falta.
if command -v iconutil >/dev/null 2>&1; then
    iconutil -c icns "$SCRIPT_DIR/assets/backos/BackOS.iconset" -o "$SCRIPT_DIR/assets/backos/BackOS.icns"
fi
PYTHONDONTWRITEBYTECODE=1 .venv/bin/python3 -B setup.py py2app

PY2APP_DIR="$(.venv/bin/python3 -c 'from pathlib import Path; import py2app; print(Path(py2app.__file__).parent)')"
clang -O2 -arch arm64 -arch x86_64 -mmacosx-version-min=13.0 "$PY2APP_DIR/apptemplate/src/main.c" -framework Cocoa -o "$APP/Contents/MacOS/BackOS"

# The OCR window's translator (Apple's Translation framework, macOS 26 and later; Swift only).
# capture_mac.py runs it from beside the python binary and offers no translation without it.
for arch in arm64 x86_64; do
    swiftc -O -target "$arch-apple-macos26.0" "$SCRIPT_DIR/translate_helper.swift" -o "$STAGING_DIR/windowsos-traduz-$arch"
done
lipo -create "$STAGING_DIR/windowsos-traduz-arm64" "$STAGING_DIR/windowsos-traduz-x86_64" \
    -output "$APP/Contents/MacOS/windowsos-traduz"

# cffi ships no universal2 wheel, so the extension pip installed for this Mac is single-architecture.
# The other half comes from cffi's own wheel for the other architecture, and lipo fuses the two.
# Everything else in the bundle (Python itself, PyObjC, PyNaCl) ships universal2 and is checked below.
HOST_ARCH="$(uname -m)"
[ "$HOST_ARCH" = arm64 ] && OTHER_ARCH=x86_64 || OTHER_ARCH=arm64
CFFI_VERSION="$(.venv/bin/python3 -c 'import importlib.metadata as m; print(m.version("cffi"))')"
PY_TAG="$(.venv/bin/python3 -c 'import sys; print(f"{sys.version_info[0]}{sys.version_info[1]}")')"
mkdir -p "$STAGING_DIR/cffi-other"
if [ "$OTHER_ARCH" = x86_64 ]; then
    OTHER_PLATFORMS="--platform macosx_10_13_x86_64 --platform macosx_10_15_x86_64 --platform macosx_11_0_x86_64 --platform macosx_13_0_x86_64"
else
    OTHER_PLATFORMS="--platform macosx_11_0_arm64 --platform macosx_13_0_arm64"
fi
.venv/bin/python3 -m pip download -q --no-deps --only-binary=:all: --python-version "$PY_TAG" \
    $OTHER_PLATFORMS "cffi==$CFFI_VERSION" -d "$STAGING_DIR/cffi-other"
unzip -q -o "$STAGING_DIR"/cffi-other/cffi-*.whl '_cffi_backend*.so' -d "$STAGING_DIR/cffi-other/x"
for ours in $(find "$APP/Contents" -name '_cffi_backend*.so'); do
    theirs="$(ls "$STAGING_DIR"/cffi-other/x/_cffi_backend*.so)"
    if [ "$(lipo -archs "$ours" | wc -w)" -lt 2 ]; then
        lipo -create "$ours" "$theirs" -output "$STAGING_DIR/cffi-fused.so"
        cp "$STAGING_DIR/cffi-fused.so" "$ours"
    fi
done

# py2app can retain a relocated builder's loader-relative paths after moving its launcher.
# Canonicalise only the pinned runtime links; the content/closure check below rejects drift.
# WindowsOS: the framework version comes from the venv (3.14 here, 3.12 upstream), and the OpenSSL
# links move only when the bundle carries those dylibs, so a 3.14 build is never pointed at a
# 3.12 framework or at a libssl that is not there. Paths that do not exist are skipped.
PY_MM="$(.venv/bin/python3 -c 'import sys; print(f"{sys.version_info[0]}.{sys.version_info[1]}")')"
for binary in "$APP/Contents/MacOS/python" \
    "$APP/Contents/Frameworks/Python.framework/Versions/$PY_MM/Python" \
    "$APP"/Contents/Resources/lib/python$PY_MM/lib-dynload/_ssl*.so \
    "$APP"/Contents/Resources/lib/python$PY_MM/lib-dynload/_hashlib*.so \
    "$APP/Contents/Frameworks/libssl.3.dylib" "$APP/Contents/Frameworks/libcrypto.3.dylib"; do
    [ -e "$binary" ] || continue
    while IFS= read -r dependency; do
        case "${dependency##*/}" in
            Python) target="@executable_path/../Frameworks/Python.framework/Versions/$PY_MM/Python" ;;
            libssl.3.dylib|libcrypto.3.dylib)
                [ -e "$APP/Contents/Frameworks/${dependency##*/}" ] || continue
                target="@executable_path/../Frameworks/${dependency##*/}" ;;
            *) continue ;;
        esac
        install_name_tool -change "$dependency" "$target" "$binary"
    done < <(otool -L "$binary" | awk '/^\t/ {print $1}' | LC_ALL=C sort -u)
done

pin_check .venv/bin/python3 --bundle "$APP"

xattr -cr "$APP"

# PyObjC's wheels carry dSYM debug symbols, which py2app copies into the zipped stdlib. They are
# Mach-O files nothing loads, and codesign cannot reach inside a zip to sign them.
find "$APP" -name '*.dSYM' -prune -exec rm -rf {} +
for archive in "$APP"/Contents/Resources/lib/python3*.zip; do
    zip -q -d "$archive" '*.dSYM/*' || [ $? -eq 12 ]
done

# The packages py2app copies whole (rumps, cffi, nacl, setuptools) arrive with the
# __pycache__ pip compiled at install time, whose code objects name the venv's path on this Mac, and
# py2app writes the building python's path into Info.plist. A shipped build once carried both. The
# caches go, inside the zip too, where zipimport never reads a __pycache__ anyway; the loose packages
# are compiled again under a relative name, since the app never writes bytecode into its own bundle.
find "$APP" -name __pycache__ -type d -prune -exec rm -rf {} +
for archive in "$APP"/Contents/Resources/lib/python3*.zip; do
    zip -q -d "$archive" '*/__pycache__/*' || [ $? -eq 12 ]
done
for packages in "$APP"/Contents/Resources/lib/python3.*/; do
    # No trailing slash: Python 3.14's compileall rejects "dir/" as a strip prefix, ignores -d and
    # bakes the absolute path into every code object.
    .venv/bin/python3 -m compileall -q -d "lib/$(basename "$packages")" "${packages%/}" >/dev/null
done
/usr/libexec/PlistBuddy -c 'Delete :PythonInfoDict:PythonExecutable' "$APP/Contents/Info.plist"
# Every Mach-O in the bundle must carry both architectures, or an Intel Mac (or an Apple silicon one
# under Rosetta) fails on the one file that does not, at first use rather than at launch.
find "$APP/Contents" -type f -print0 | xargs -0 file | grep 'Mach-O' | grep -v '(for architecture' \
    | cut -d: -f1 > "$STAGING_DIR/machos.txt"
single=0
while IFS= read -r binary; do
    archs="$(lipo -archs "$binary")"
    if [ "$(printf '%s\n' $archs | grep -cx -e x86_64 -e arm64)" -ne 2 ]; then
        echo "single-architecture Mach-O ($archs): ${binary#$APP/}" >&2
        single=$((single + 1))
    fi
done < "$STAGING_DIR/machos.txt"
[ "$single" -eq 0 ] || { echo "$single Mach-O files in the app lack arm64 or x86_64" >&2; exit 1; }
echo "$(wc -l < "$STAGING_DIR/machos.txt" | tr -d ' ') Mach-O files in the app, every one arm64 and x86_64"

# Anything still naming this Mac's home folder, in a file or inside the zipped stdlib, stops the build.
.venv/bin/python3 - "$APP" "$HOME" <<'EOF'
import pathlib, sys, zipfile
app, home = pathlib.Path(sys.argv[1]), sys.argv[2].encode()
found = []
for path in app.rglob("*"):
    if path.is_file() and not path.is_symlink():
        if home in path.read_bytes():
            found.append(str(path.relative_to(app)))
        if path.suffix == ".zip":
            with zipfile.ZipFile(path) as archive:
                found += [f"{path.name}:{name}" for name in archive.namelist() if home in archive.read(name)]
if found:
    sys.exit(f"{len(found)} files in the app name {home.decode()}, first {found[:5]}")
EOF

# Every build runs under the hardened runtime, so a local build breaks the way a notarised one would.
# Only a release takes a secure timestamp: notarisation requires it, and it needs Apple's server.
if [ "$RELEASE" -eq 1 ]; then TIMESTAMP="--timestamp"; else TIMESTAMP="--timestamp=none"; fi

# Inside-out rather than --deep: every nested Mach-O (the Python framework, the extension modules,
# PyNaCl's _sodium, the helper python) is signed on its own, then the framework, then the bundle,
# whose signature seals the lot. --identifier pins the bundle id, which must never change - the
# privacy grants are keyed to it. It is read from the bundle's own Info.plist (setup.py's
# CFBundleIdentifier), so the signing id and the bundle id cannot drift apart: a signature under
# another id fails the grant's requirement and macOS drops every posted event without a word.
sign_app() {
    local identity="$1" app="${2:-$APP}" bundle_id="${3:-}" binary
    if [ -z "$bundle_id" ]; then
        bundle_id="$(/usr/libexec/PlistBuddy -c 'Print :CFBundleIdentifier' "$app/Contents/Info.plist")" || return 1
    fi
    local entitlements="$SCRIPT_DIR/entitlements.plist" kc=()
    # Library validation admits only code with the process's own Team ID, and ad-hoc code has none,
    # so an ad-hoc python under the hardened runtime cannot load its own Python.framework. A local
    # ad-hoc build turns it off; a Developer ID build, and so every release, keeps it on.
    # A self-signed identity has no Team ID either, so it is treated the same way.
    if [ "$identity" = - ] || [ -n "$SIGN_KEYCHAIN" ]; then
        entitlements="$STAGING_DIR/entitlements-adhoc.plist"
        cp "$SCRIPT_DIR/entitlements.plist" "$entitlements"
        /usr/libexec/PlistBuddy -c "Add :com.apple.security.cs.disable-library-validation bool true" "$entitlements"
        echo "signature without a Team ID: library validation is off in this build"
    fi
    if [ "$identity" != - ] && [ -n "$SIGN_KEYCHAIN" ]; then kc=(--keychain "$SIGN_KEYCHAIN"); fi
    find "$app/Contents" -type f ! -path "$app/Contents/MacOS/BackOS" -print0 \
        | xargs -0 file | grep 'Mach-O' | grep -v '(for architecture' | cut -d: -f1 > "$STAGING_DIR/nested.txt"
    while IFS= read -r binary; do
        local entitle=()
        [ "$binary" = "$app/Contents/MacOS/python" ] && entitle=(--entitlements "$entitlements")
        codesign --force --sign "$identity" ${kc[@]+"${kc[@]}"} --options runtime $TIMESTAMP ${entitle[@]+"${entitle[@]}"} "$binary" || return 1
    done < "$STAGING_DIR/nested.txt"
    codesign --force --sign "$identity" ${kc[@]+"${kc[@]}"} --options runtime $TIMESTAMP \
        "$app/Contents/Frameworks/Python.framework/Versions/"[0-9]* || return 1
    codesign --force --sign "$identity" ${kc[@]+"${kc[@]}"} --options runtime $TIMESTAMP \
        --entitlements "$entitlements" --identifier "$bundle_id" "$app" || return 1
}

# A real identity is stable across rebuilds, so macOS keeps the Accessibility and Input Monitoring
# grants; an ad-hoc signature is a new code identity every build and silently drops them.
# A local build falls back to ad-hoc because the login keychain cannot be unlocked from a session
# driven over SSH (errSecInternalComponent), and losing the whole build to that would be worse.
# A release never falls back.
# Not grep -q anywhere here: it exits at the first match, and pipefail then reads the writer's SIGPIPE
# as failure.
# The self-signed identity is untrusted by design, so find-identity -v (valid only) never lists it;
# it is looked up in its own keychain instead. With that keychain, a failure stops the build: an
# ad-hoc fallback would silently drop the grants this signature exists to keep.
if [ -n "$SIGN_KEYCHAIN" ]; then FIND_ARGS=(-p codesigning "$SIGN_KEYCHAIN"); else FIND_ARGS=(-v -p codesigning); fi
if ! security find-identity "${FIND_ARGS[@]}" 2>/dev/null | grep -F "$IDENTITY" >/dev/null; then
    [ -n "$SIGN_KEYCHAIN" ] && { echo "$IDENTITY is not in $SIGN_KEYCHAIN" >&2; exit 1; }
    [ "$RELEASE" -eq 1 ] && { echo "$IDENTITY is not in the keychain" >&2; exit 1; }
    echo "$IDENTITY is not in the keychain - signing ad-hoc instead"
    TIMESTAMP="--timestamp=none"
    SIGNED_WITH=-
    sign_app -
elif sign_app "$IDENTITY" 2>"$STAGING_DIR/sign.log"; then
    SIGNED_WITH="$IDENTITY"
else
    [ "$RELEASE" -eq 1 ] || [ -n "$SIGN_KEYCHAIN" ] && { cat "$STAGING_DIR/sign.log" >&2; exit 1; }
    echo "the login keychain would not release $IDENTITY - signing ad-hoc instead"
    TIMESTAMP="--timestamp=none"
    SIGNED_WITH=-
    sign_app -
fi
codesign --verify --deep --strict --verbose=2 "$APP"
codesign -dvv "$APP" 2>&1 | grep -E '^(Identifier|Signature|Authority|Timestamp|CodeDirectory)' || true

# Imports and a real encrypted controller link, including native window/menu refresh, must pass
# on both slices before notarisation. An absent probe or absent Rosetta is a build failure.
PROBE="$PROJECT_DIR/tools/runtime_probe.py"
LINK_PROBE="$PROJECT_DIR/tools/mac_link_probe.py"
[ -f "$PROBE" ] && [ -f "$LINK_PROBE" ] || { echo 'Required Mac release probes missing' >&2; exit 1; }
# WindowsOS: the local build Mac is arm64 without Rosetta. A local build without it skips only the
# x86_64 probes (and says so); a release still stops here.
HAS_ROSETTA=1
/usr/bin/arch -x86_64 /usr/bin/true 2>/dev/null || HAS_ROSETTA=0
if [ "$HAS_ROSETTA" -eq 0 ]; then
    [ "$RELEASE" -eq 1 ] && { echo 'Rosetta is required to qualify Intel Mac builds' >&2; exit 1; }
    echo 'WindowsOS: Rosetta absent, x86_64 probes skipped (local build)'
fi
pin_check .venv/bin/python3 --bundle "$APP"

# dyld aborts a python whose Python.framework library validation refuses before Python starts,
# which leaves a crash report and its dialog on the desktop of whoever is at this Mac (two on
# 14-10-2026). Validation passes when python carries disable-library-validation or both carry the
# same Team ID, so the probe is only run when one of those holds.
probe_loads() {
    local python="$1/Contents/MacOS/python" framework team_python team_framework
    framework=("$1/Contents/Frameworks/Python.framework/Versions/"[0-9]*)
    if codesign -d --entitlements - --xml "$python" 2>/dev/null | grep -F disable-library-validation >/dev/null; then
        return 0
    fi
    team_python="$(codesign -dv "$python" 2>&1 | sed -n 's/^TeamIdentifier=//p')"
    team_framework="$(codesign -dv "${framework[0]}" 2>&1 | sed -n 's/^TeamIdentifier=//p')"
    [ -n "$team_python" ] && [ "$team_python" != "not set" ] && [ "$team_python" = "$team_framework" ]
}

# The link probe creates offscreen views. Activation and all input capture are disabled.
run_probe() {
    local app="$1" probe="$2" architecture="$3" probe_home probe_status=0
    if ! probe_loads "$app"; then
        echo "The runtime probe was not run: library validation would refuse the Python.framework in $app" >&2
        return 1
    fi
    probe_home="$(mktemp -d "$STAGING_DIR/home.XXXXXX")"
    snapshot_reports > "$STAGING_DIR/reports-before.txt"
    env -i HOME="$probe_home" PATH=/usr/bin:/bin TMPDIR="$STAGING_DIR" PYTHONDONTWRITEBYTECODE=1 \
        PYTHONHOME="$app/Contents/Resources" RESOURCEPATH="$app/Contents/Resources" \
        /usr/bin/arch "-$architecture" "$app/Contents/MacOS/python" "$probe" --expected-arch "$architecture" || probe_status=$?
    # ReportCrash can create its file shortly after a failed child exits.
    if [ "$probe_status" -ne 0 ]; then /bin/sleep 3; fi
    snapshot_reports > "$STAGING_DIR/reports-after.txt"
    if ! cmp -s "$STAGING_DIR/reports-before.txt" "$STAGING_DIR/reports-after.txt"; then
        echo 'DiagnosticReports changed during the native probe; stop and investigate' >&2
        diff "$STAGING_DIR/reports-before.txt" "$STAGING_DIR/reports-after.txt" >&2 || true
        return 1
    fi
    return "$probe_status"
}

snapshot_reports() {
    if [ -d "$HOME/Library/Logs/DiagnosticReports" ]; then
        /bin/ls -1 "$HOME/Library/Logs/DiagnosticReports" | LC_ALL=C sort
    fi
}

run_probe "$APP" "$PROBE" arm64
run_probe "$APP" "$LINK_PROBE" arm64
if [ "$HAS_ROSETTA" -eq 0 ]; then
echo 'Mac local link gate: PASS (arm64 only, Rosetta absent)'
else
# Use a different bundle identifier so Rosetta never marks the user's Beamer as Intel-only.
PROBE_APP="$STAGING_DIR/Beamer Rosetta Probe.app"
PROBE_ID=uk.co.kalkman.beamer.rosetta-probe
ditto "$APP" "$PROBE_APP"
/usr/libexec/PlistBuddy -c "Set :CFBundleIdentifier $PROBE_ID" "$PROBE_APP/Contents/Info.plist"
TIMESTAMP="--timestamp=none" sign_app "$SIGNED_WITH" "$PROBE_APP" "$PROBE_ID"
PROBE_FAILED=0
run_probe "$PROBE_APP" "$PROBE" x86_64 || PROBE_FAILED=1
if [ "$PROBE_FAILED" -eq 0 ]; then
    run_probe "$PROBE_APP" "$LINK_PROBE" x86_64 || PROBE_FAILED=1
fi
/System/Library/Frameworks/CoreServices.framework/Frameworks/LaunchServices.framework/Support/lsregister \
    -u "$PROBE_APP" 2>/dev/null || true
rm -rf "${PROBE_APP:?}"
[ "$PROBE_FAILED" -eq 0 ] || exit 1
echo 'Mac release link gate: PASS (arm64 and x86_64, 600 seconds each)'
fi

notarise() {
    local result="$STAGING_DIR/notary.json" id status
    xcrun notarytool submit "$1" --key "$KEY_DIR/private_keys/AuthKey_$KEY_ID.p8" --key-id "$KEY_ID" \
        --issuer "$(cat "$KEY_DIR/issuer_id")" --wait --output-format json > "$result" || true
    id="$(python3 -c 'import json,sys; print(json.load(open(sys.argv[1])).get("id", ""))' "$result")"
    status="$(python3 -c 'import json,sys; print(json.load(open(sys.argv[1])).get("status", ""))' "$result")"
    echo "Notary service: $status for $(basename "$1") ($id)"
    if [ "$status" != "Accepted" ]; then
        [ -n "$id" ] && xcrun notarytool log "$id" --key "$KEY_DIR/private_keys/AuthKey_$KEY_ID.p8" \
            --key-id "$KEY_ID" --issuer "$(cat "$KEY_DIR/issuer_id")" >&2
        exit 1
    fi
}

# The app is notarised and stapled before it goes into the image, so the copy a user drags out
# carries its own ticket; the image then gets a submission of its own.
if [ "$RELEASE" -eq 1 ]; then
    ditto -c -k --keepParent "$APP" "$STAGING_DIR/BackOS.zip"
    notarise "$STAGING_DIR/BackOS.zip"
    xcrun stapler staple "$APP"
    mkdir -p "$RELEASE_DIR"
    ditto -c -k --keepParent "$APP" "$RELEASE_DIR/BackOS-$VERSION-mac.zip"
fi

# The window a downloader sees: Beamer, an arrow and Applications on a background that says what to
# do, laid out by dmgbuild so no Finder scripting (and no Automation prompt) is involved.
rm -f "$DMG"
# BackOS: fundo da marca (tools/backos_icone.py); dmgbuild acha o @2x pelo nome, ao lado.
BG_DIR="$STAGING_DIR/dmg-bg"
mkdir -p "$BG_DIR"
cp "$SCRIPT_DIR/assets/backos/dmg-background-660x400.png" "$BG_DIR/background.png"
cp "$SCRIPT_DIR/assets/backos/dmg-background-1320x800.png" "$BG_DIR/background@2x.png"
.venv/bin/python3 -m dmgbuild -s "$SCRIPT_DIR/dmg/settings.py" -D app="$APP" \
    -D background="$BG_DIR/background.png" "BackOS" "$DMG"

if [ "$RELEASE" -eq 1 ]; then
    codesign --force --sign "$IDENTITY" --timestamp "$DMG"
    notarise "$DMG"
    xcrun stapler staple "$DMG"
    xcrun stapler validate "$APP"
    xcrun stapler validate "$DMG"
    spctl -a -vv "$APP"
    spctl -a -vv -t install "$DMG"
    mkdir -p "$RELEASE_DIR"
    cp "$DMG" "$RELEASE_DIR/BackOS-$VERSION.dmg"
    echo "Released BackOS $VERSION ($BEAMER_BUILD) at $RELEASE_DIR/BackOS-$VERSION.dmg"
else
    echo "Built BackOS $VERSION ($BEAMER_BUILD) at $DMG"
fi
