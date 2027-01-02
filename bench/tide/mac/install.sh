# TerpPilot for macOS, from its release. The checksum is the one that the release page of mac-v0.2.1 publishes
# (https://github.com/OnlyTerp/TerpPilot/releases/tag/mac-v0.2.1). For another version set both variables: a version
# without a checksum of its own is refused, as nobody could say then what was tested.
set -eu
pinned=0.2.1
version=${TERPPILOT_MAC_VERSION:-$pinned}
sum=${TERPPILOT_MAC_DMG_SHA256:-}
if [ -z "$sum" ] && [ "$version" = "$pinned" ]; then
  sum=786f8327a210d11b4586de486d621cbac0654e896b778d5af639594b034e0fde
fi
case $sum in
  *[!0-9a-f]* | '') sum= ;;
esac
if [ ${#sum} -ne 64 ]; then
  echo "TerpPilot for Mac $version: set TERPPILOT_MAC_DMG_SHA256 to the 64 hexadecimal digits its release page gives" >&2
  exit 1
fi
url=https://github.com/OnlyTerp/TerpPilot/releases/download/mac-v$version/TerpPilot-Mac-$version.dmg
work=$(mktemp -d)
curl -fsSL -o "$work/terppilot.dmg" "$url"
echo "$sum  $work/terppilot.dmg" | shasum -a 256 -c -
hdiutil attach -quiet -nobrowse -readonly -mountpoint "$work/disk" "$work/terppilot.dmg"
ditto "$work/disk/TerpPilot.app" /Applications/TerpPilot.app
hdiutil detach -quiet "$work/disk"
rm -rf "$work"
codesign --verify --deep --strict /Applications/TerpPilot.app

# A speech server, for start.sh: llama.cpp's, and the model Qwen3-ASR for it (1 GB).
speech=~/.local/speech
mkdir -p "$speech"
fetch() {
  curl -fsSL -o "$speech/${1##*/}" "$1"
  echo "$2  $speech/${1##*/}" | shasum -a 256 -c -
}
fetch https://github.com/ggml-org/llama.cpp/releases/download/b13792/llama-b13792-bin-macos-arm64.tar.gz \
  9a8e82addf5aefb2f08de4264abaa7f9cf4647c045371f86dd74c5feba30abd2
tar -C "$speech" --strip-components 1 -xzf "$speech"/llama-*.tar.gz
rm "$speech"/llama-*.tar.gz
model=https://huggingface.co/ggml-org/Qwen3-ASR-0.6B-GGUF/resolve/b98bf4381df3b400b929dcaff0dc83b6dafe221b
fetch $model/Qwen3-ASR-0.6B-Q8_0.gguf 05c9e10cecb37f6fc0cac0e786195dba82f12c15021f0b8a09473dbf3b6f090d
fetch $model/mmproj-Qwen3-ASR-0.6B-Q8_0.gguf 3b5e371a03e7d14bc1b5a66f38ff3c5eec3a99b3f96deb72b3814da9adafb16d
