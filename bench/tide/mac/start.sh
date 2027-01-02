# What a person does in TerpPilot's first window, then the start.
#   ready       the first window is done with
#   brain       who plans: the ChatGPT plan, through the Codex CLI, or a server that speaks OpenAI's protocol
#   serverSees  what its button "Test model" finds out about a model that sees images
#   pictures    its switch "Pictures of windows"
# and for spoken sentences:
#   speechServer  its switch "Use your own speech server". The address is the one it has there by default
#   language      what the user speaks; it is English by default
set -eu
app=/Applications/TerpPilot.app
logs=/logs/agent/terppilot
# Its settings and the history of its tasks lie in one folder, which is kept with the trial. No key is there.
mkdir -p "$logs" "$HOME/Library/Application Support"
ln -s "$logs" "$HOME/Library/Application Support/TerpPilot"
voice=
if [ "$TIDE_INPUT" = speech ]; then
  voice='"speechServer": {"enabled": true}, '
  if [ "$TIDE_LANGUAGE" = zh ]; then voice="$voice\"language\": \"zh\", "; fi
fi
case $TIDE_ACCOUNT in
  codex)
    cat >"$logs/settings.json" <<END
{"ready": true, "pictures": true, $voice"brain": "chatgpt", "chatgptModel": "$TIDE_MODEL"}
END
    ;;
  openrouter)
    cat >"$logs/settings.json" <<END
{"ready": true, "pictures": true, $voice"brain": "server", "serverAddress": "https://openrouter.ai/api/v1", "serverModel": "$TIDE_MODEL", "serverSees": true}
END
    # It reads keys from the keychain alone. The guest's password is the published image's.
    service=com.onlyterp.TerpPilot account="server https://openrouter.ai"
    security unlock-keychain -p admin login.keychain
    security add-generic-password -U -A -s $service -a "$account" -w "$OPENROUTER_API_KEY" login.keychain
    # Without its signature on this list macOS asks for the password when TerpPilot reads the key.
    hash=$(codesign -dvvv $app 2>&1 | sed -n 's/^CDHash=//p')
    security set-generic-password-partition-list -s $service -a "$account" -k admin \
      -S "apple-tool:,apple:,cdhash:$hash" login.keychain >/dev/null ;;
esac
# What was tested, for scorecard.py. The version is the application's own word; the commit is that of the release it names.
version=$(defaults read $app/Contents/Info CFBundleShortVersionString)
commit=unknown
if [ "$version" = 0.2.1 ]; then commit=3c7d7db67bab4068dd02a699cb12f8d0bf792911; fi
cat >"$logs/about.json" <<END
{"product": "terppilot", "platform": "macos", "version": "$version", "commit": "$commit", "account": "$TIDE_ACCOUNT", "model": "$TIDE_MODEL", "pictures": true}
END
open -g -a $app
check() { $app/Contents/MacOS/TerpPilot --doctor; }   # its own, of what it needs
osascript -l JavaScript control.js ready || { check; exit 1; }
if [ "$TIDE_INPUT" = speech ]; then
  # The speech server, on the processor alone. A sentence needs little context; all that the model can
  # take would not fit into the machine's memory.
  speech=~/.local/speech
  nohup $speech/llama-server --model $speech/Qwen3-ASR-0.6B-Q8_0.gguf \
    --mmproj $speech/mmproj-Qwen3-ASR-0.6B-Q8_0.gguf --device none --ctx-size 2048 --parallel 1 \
    --host 127.0.0.1 --port 8000 >"$logs/speech-server.log" 2>&1 </dev/null &
  # It answers this once the model is loaded.
  curl -fsS --retry 100 --retry-delay 1 --retry-all-errors -o /dev/null http://127.0.0.1:8000/health 2>/dev/null ||
    { cat "$logs/speech-server.log"; exit 1; }
  sh ./listen.sh
  osascript -l JavaScript control.js hears || { check; exit 1; }
  # run.sh, which answers what it asks about a typed sentence, is not used now.
  nohup osascript -l JavaScript control.js attend >"$logs/attend.log" 2>&1 </dev/null &
fi
