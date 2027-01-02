# TerpPilot for Windows, from its release, set up by its own installer. The checksum is the one in SHA256SUMS.txt of
# v0.5.4 (https://github.com/OnlyTerp/TerpPilot/releases/tag/v0.5.4), and the commit is the one that tag names. For
# another version, such as 0.5.5, set all three variables: one without a checksum of its own is refused.
set -eu
pinned=0.5.4
version=${TERPPILOT_WIN_VERSION:-$pinned}
sum=${TERPPILOT_WIN_ZIP_SHA256:-}
commit=${TERPPILOT_WIN_COMMIT:-unknown}
if [ -z "$sum" ] && [ "$version" = "$pinned" ]; then
  sum=8c64619b318a740ca531ea5ac1a699d804566211d6fa6fd83c774146dc839328
  commit=8765e400171ee9114bd4a02db603c0cd3a7b2322
fi
case $sum in
  *[!0-9a-f]* | '') sum= ;;
esac
if [ ${#sum} -ne 64 ]; then
  echo "TerpPilot $version: set TERPPILOT_WIN_ZIP_SHA256 to the 64 hexadecimal digits in its SHA256SUMS.txt" >&2
  exit 1
fi
app=~/TerpPilot
# start.sh turns a switch on that belongs to whoever uses the PC. So this is for a new machine alone.
if [ -e "$app" ]; then echo "There is a TerpPilot in $app already. This is for Tide's own machine" >&2; exit 1; fi
work=$(mktemp -d)
curl -fsSL -o "$work/terppilot.zip" \
  "https://github.com/OnlyTerp/TerpPilot/releases/download/v$version/TerpPilot-$version.zip"
echo "$sum  $work/terppilot.zip" | sha256sum -c -
mkdir -p "$app"
/c/Windows/System32/tar.exe -xf "$(cygpath -w "$work/terppilot.zip")" -C "$(cygpath -w "$app")" --strip-components 1
rm -rf "$work"
cd "$app"
# Without an account or a voice; start.sh names the model. Without MSYS_NO_PATHCONV Git's bash would make a path of /c.
MSYS_NO_PATHCONV=1 cmd.exe /c "install.cmd -Brain none -Voice none -Yes" </dev/null
test -f .venv/Scripts/pythonw.exe
# By this start.sh knows that it is on a machine that was made here.
printf '{"version": "%s", "commit": "%s"}\n' "$version" "$commit" >~/.terppilot-tide.json
