#!/bin/zsh
# Builds build/TerpPilot.app.   ./build.sh [--dmg] [--notarize] [--install] [--ready]
# SIGN_ID="Developer ID Application: ..." signs with your own certificate. Without it the app is signed for this Mac only.
# --notarize also sends the app and its disk image to Apple and puts the answer into them. It needs SIGN_ID, and either NOTARY_PROFILE
# (made with: xcrun notarytool store-credentials) or NOTARY_KEY (a .p8 file), NOTARY_KEY_ID and NOTARY_ISSUER.
# --ready compiles nothing: it signs the build/TerpPilot.app that is there.
set -euo pipefail
cd "${0:A:h}"
dmg=0; install=0; notarize=0; ready=0; app=build/TerpPilot.app
for a in "$@"; do case $a in --dmg) dmg=1;; --install) install=1;; --notarize) notarize=1; dmg=1;; --ready) ready=1;; *) echo "Unknown option: $a"; exit 2;; esac; done
notary=()
if (( notarize )); then
  if [[ -z "${SIGN_ID:-}" ]]; then echo "--notarize needs SIGN_ID: Apple only looks at what is signed with a Developer ID."; exit 2; fi
  if [[ -n "${NOTARY_PROFILE:-}" ]]; then notary=(--keychain-profile "$NOTARY_PROFILE")
  elif [[ -n "${NOTARY_KEY:-}" && -n "${NOTARY_KEY_ID:-}" && -n "${NOTARY_ISSUER:-}" ]]; then notary=(--key "$NOTARY_KEY" --key-id "$NOTARY_KEY_ID" --issuer "$NOTARY_ISSUER")
  else echo "--notarize needs NOTARY_PROFILE, or NOTARY_KEY, NOTARY_KEY_ID and NOTARY_ISSUER."; exit 2; fi
fi

# Sends one file to Apple and waits. notarytool can end well for something that Apple turned down, so only the word Accepted counts.
to_apple() {
  local said verdict id
  echo "Apple looks at $1. That mostly takes a few minutes."
  said="$(xcrun notarytool submit "$1" "${notary[@]}" --wait --timeout 45m --output-format json)" || true
  verdict="$(print -r -- "$said" | plutil -extract status raw -o - - 2>/dev/null)" || verdict=""
  if [[ "$verdict" == Accepted ]]; then return 0; fi
  echo "Apple did not accept $1: ${verdict:-no answer}"; print -r -- "$said"
  if id="$(print -r -- "$said" | plutil -extract id raw -o - - 2>/dev/null)"; then xcrun notarytool log "$id" "${notary[@]}" || true; fi
  return 1
}

# Two previews may share the same release number. Never identify a
# source archive by a different repository it happens to be inside.
revision=""
if [[ "$(git rev-parse --show-prefix 2>/dev/null || true)" == mac/ ]] &&
   git ls-files --error-unmatch -- Support/Info.plist Package.swift build.sh >/dev/null 2>&1 &&
   commit="$(git rev-parse --verify HEAD 2>/dev/null)" &&
   changes="$(git status --porcelain --untracked-files=normal -- Sources Support Package.swift Package.resolved build.sh 2>/dev/null)"; then
  revision="${commit[1,12]}"
  if [[ -n "$changes" ]]; then revision+="-modified"; fi
fi

if (( ready )); then
  [[ -x "$app/Contents/MacOS/TerpPilot" ]] || { echo "There is no $app to sign. Run this without --ready first."; exit 1; }
else
  swift build -c release --product TerpPilot
  bin="$(swift build -c release --show-bin-path)/TerpPilot"
  mkdir -p build
  if [[ ! -f build/TerpPilot.icns || Support/icon.swift -nt build/TerpPilot.icns ]]; then
    swift Support/icon.swift build/TerpPilot.iconset
    iconutil -c icns build/TerpPilot.iconset -o build/TerpPilot.icns
  fi
  rm -rf "$app"
  mkdir -p "$app/Contents/MacOS" "$app/Contents/Resources"
  cp "$bin" "$app/Contents/MacOS/TerpPilot"
  cp Support/Info.plist "$app/Contents/Info.plist"
  if [[ -n "$revision" ]]; then
    plutil -insert TerpPilotRevision -string "$revision" "$app/Contents/Info.plist"
    [[ "$(plutil -extract TerpPilotRevision raw "$app/Contents/Info.plist")" == "$revision" ]] || exit 1
  fi
  cp build/TerpPilot.icns "$app/Contents/Resources/TerpPilot.icns"
  cp ../LICENSE ../NOTICE "$app/Contents/Resources/"
  cp -R Support/fr.lproj "$app/Contents/Resources/"
  strip -x "$app/Contents/MacOS/TerpPilot"
fi

if [[ -n "${SIGN_ID:-}" ]]; then
  codesign --force --options runtime --timestamp --entitlements Support/TerpPilot.entitlements --sign "$SIGN_ID" "$app"
else
  codesign --force --options runtime --entitlements Support/TerpPilot.entitlements --sign - "$app"
fi
codesign --verify --strict "$app"
if (( notarize )); then           # the app first, so that it carries Apple's answer out of the disk image and opens without the internet
  rm -f build/notarize.zip; ditto -c -k --keepParent "$app" build/notarize.zip
  to_apple build/notarize.zip; rm build/notarize.zip
  xcrun stapler staple "$app"
fi

if (( dmg )); then
  stage="$(mktemp -d)"; trap 'rm -rf "$stage"' EXIT
  ditto "$app" "$stage/TerpPilot.app"; ln -s /Applications "$stage/Applications"
  hdiutil create -quiet -ov -volname TerpPilot -srcfolder "$stage" -format UDZO build/TerpPilot.dmg
  if (( notarize )); then
    codesign --force --timestamp --sign "$SIGN_ID" build/TerpPilot.dmg
    to_apple build/TerpPilot.dmg
    xcrun stapler staple build/TerpPilot.dmg
    spctl --assess --type open --context context:primary-signature build/TerpPilot.dmg
  fi
  echo "Made build/TerpPilot.dmg"
fi
if (( install )); then
  to=/Applications/TerpPilot.app
  if [[ -e "$to" ]] && [[ "$(defaults read "$to/Contents/Info" CFBundleIdentifier 2>/dev/null)" != com.onlyterp.TerpPilot ]]; then echo "$to is another app. Nothing was installed."; exit 1; fi
  # The old one goes only when the new one is there and whole.
  new="/Applications/.TerpPilot.new.app"; old="/Applications/.TerpPilot.old.app"
  if [[ -e "$old" && ! -e "$to" ]]; then mv "$old" "$to"; fi          # the last time was cut off in the middle
  rm -rf "$new" "$old"; ditto "$app" "$new"; codesign --verify --strict "$new"
  if [[ -e "$to" ]]; then mv "$to" "$old"; fi
  mv "$new" "$to" || { [[ -e "$old" ]] && mv "$old" "$to"; exit 1; }
  rm -rf "$old"; echo "Installed $to"
fi
echo "Made $app"
