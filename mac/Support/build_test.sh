#!/bin/bash
# What build.sh does with a certificate, tried without one: Apple's tools are stand-ins that write down how they were called.
#   ./Support/build_test.sh
set -uo pipefail
here="$(cd "$(dirname "$0")/.." && pwd)"; tmp="$(mktemp -d)"; trap 'rm -rf "$tmp"' EXIT
mkdir -p "$tmp/project/mac" "$tmp/bin"
cp "$here/../LICENSE" "$here/../NOTICE" "$tmp/project/"; cp -R "$here/Support" "$here/build.sh" "$tmp/project/mac/"
cat > "$tmp/bin/stand-in" <<'S'
#!/bin/bash
me="$(basename "$0")"; echo "$me $*" >> "$LOG"
case "$me $*" in
  "swift build"*--show-bin-path) echo "$BIN";;
  "swift Support/icon.swift"*) mkdir -p "$2";;
  iconutil*) touch "${@: -1}";;
  "ditto -c"*) touch "${@: -1}";;
  ditto*) cp -R "$1" "$2";;
  "hdiutil create"*) touch "${@: -1}";;
  "xcrun notarytool submit"*) case "$3" in *"$REFUSE") echo '{"id":"some-id","status":"Invalid","message":"Processing complete"}';; *) echo '{"id":"some-id","status":"Accepted"}';; esac;;
  "xcrun notarytool log"*) echo "Apple says why";;
esac
S
cat > "$tmp/bin/little-plutil" <<'S'
#!/usr/bin/env python3
import json, plistlib, sys
a = sys.argv[1:]
if a[0] == "-insert":
    with open(a[4], "rb") as f: d = plistlib.load(f)
    d[a[1]] = a[3]
    with open(a[4], "wb") as f: plistlib.dump(d, f)
else:
    try: print(json.load(sys.stdin)[a[1]] if a[-1] == "-" else plistlib.load(open(a[-1], "rb"))[a[1]])
    except (KeyError, ValueError): sys.exit(1)
S
chmod +x "$tmp/bin/"*; for n in swift iconutil ditto strip codesign xcrun hdiutil spctl; do ln -s stand-in "$tmp/bin/$n"; done
command -v plutil > /dev/null || ln -s little-plutil "$tmp/bin/plutil"          # a Mac has the real one, and then that is tried as well
echo program > "$tmp/bin/TerpPilot"; chmod +x "$tmp/bin/TerpPilot"
export LOG="$tmp/log" BIN="$tmp/bin" PATH="$tmp/bin:$PATH"; bad=0
unset SIGN_ID NOTARY_PROFILE NOTARY_KEY NOTARY_KEY_ID NOTARY_ISSUER
build() { : > "$LOG"; said="$("$tmp/project/mac/build.sh" "$@" 2>&1)"; code=$?; calls="$(sed "s#$tmp#TMP#g" "$LOG")"; }
check() { if eval "$2"; then echo "PASS $1"; else bad=1; echo "FAIL $1 | exit $code"; printf '%s\n--\n%s\n' "$said" "$calls"; fi; }
has() { grep -qF -- "$1" <<< "$calls"; }
line() { grep -nF -- "$1" <<< "$calls" | sed -n "${2:-1}p" | cut -d: -f1; }

export REFUSE=none
build --dmg
check "without a certificate: signed for this Mac only, and nothing goes to Apple" '[[ $code == 0 ]] && has "--entitlements Support/TerpPilot.entitlements --sign - build/TerpPilot.app" && ! has xcrun && ! has spctl && [[ -f "$tmp/project/mac/build/TerpPilot.dmg" ]]'
build --notarize
check "asked to notarize without a certificate: it says so before it builds" '[[ $code == 2 && "$said" == *"needs SIGN_ID"* && -z "$calls" ]]'
export SIGN_ID="Developer ID Application: Nobody (TEAM)"
build --notarize
check "a certificate, and no way to sign in to Apple: the same" '[[ $code == 2 && "$said" == *"needs NOTARY_PROFILE"* && -z "$calls" ]]'
export NOTARY_KEY=/k.p8 NOTARY_KEY_ID=KEYID
build --notarize
check "a third of it is missing: the same" '[[ $code == 2 && -z "$calls" ]]'
export NOTARY_ISSUER=ISSUER
build --dmg
check "a certificate alone signs with a timestamp, and nothing goes to Apple" '[[ $code == 0 ]] && has "--options runtime --timestamp --entitlements Support/TerpPilot.entitlements --sign $SIGN_ID build/TerpPilot.app" && ! has xcrun'
build --ready --notarize
check "all of it: nothing is compiled again" '[[ $code == 0 ]] && ! has swift'
check "  the app is signed, accepted and stapled before it goes into the disk image, and then the image is" '(( $(line "sign $SIGN_ID build/TerpPilot.app") < $(line "submit build/notarize.zip") && $(line "submit build/notarize.zip") < $(line "stapler staple build/TerpPilot.app") && $(line "stapler staple build/TerpPilot.app") < $(line "hdiutil create") && $(line "hdiutil create") < $(line "sign $SIGN_ID build/TerpPilot.dmg") && $(line "sign $SIGN_ID build/TerpPilot.dmg") < $(line "submit build/TerpPilot.dmg") && $(line "submit build/TerpPilot.dmg") < $(line "stapler staple build/TerpPilot.dmg") && $(line "stapler staple build/TerpPilot.dmg") < $(line "spctl --assess") ))'
check "  with the key it was given" 'has "submit build/TerpPilot.dmg --key /k.p8 --key-id KEYID --issuer ISSUER --wait"'
rm "$tmp/project/mac/build/TerpPilot.dmg"; REFUSE=notarize.zip build --ready --notarize
check "Apple turns the app down, and notarytool still ends well: it stops there, says why, and makes no disk image" '[[ $code == 1 && "$said" == *"did not accept build/notarize.zip: Invalid"*"Apple says why"* && "$said" != *Made* && ! -e "$tmp/project/mac/build/TerpPilot.dmg" ]] && ! has stapler'
REFUSE=TerpPilot.dmg build --ready --notarize
check "Apple turns the disk image down: it does not say that it made one" '[[ $code == 1 && "$said" != *Made* ]] && ! has "staple build/TerpPilot.dmg"'
rm -r "$tmp/project/mac/build"; build --ready
check "--ready without an app there: it says so" '[[ $code == 1 && "$said" == *"Run this without --ready first"* ]]'
exit $bad
