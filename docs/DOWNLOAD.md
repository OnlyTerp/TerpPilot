# Official downloads

**Only [github.com/OnlyTerp/TerpPilot](https://github.com/OnlyTerp/TerpPilot) and its [releases page](https://github.com/OnlyTerp/TerpPilot/releases) are official.**

Windows downloads are named `TerpPilot-<version>.zip`, and Mac downloads are named `TerpPilot-Mac-<version>.dmg`. TerpPilot never publishes `.7z` archives or standalone `.exe` installers. If you downloaded something else under this name, read [what to do now](../SECURITY.md#downloaded-it-somewhere-else).

## Choose your system

| System | Direct download (no admin required) | Terminal or source setup |
|---|---|---|
| **Windows 11** (and 64-bit Windows 10 2004+) | Download `TerpPilot-<version>.zip` from the [latest release](https://github.com/OnlyTerp/TerpPilot/releases/latest), extract it into a folder in your user profile, and double-click `install.cmd`. No administrator privileges are needed for TerpPilot itself. | Paste `irm https://raw.githubusercontent.com/OnlyTerp/TerpPilot/main/get.ps1 \| iex` into PowerShell. |
| **macOS 26+ (Apple silicon)** | Download `TerpPilot-Mac-<version>.dmg` from the [latest Mac release](https://github.com/OnlyTerp/TerpPilot/releases/tag/mac-v0.2.1). | Follow [Mac setup and permissions](../mac/README.md#install). |
| **Linux (preview)** | Clone or download the repository and run the setup in [`linux/`](../linux/). | Follow [Linux setup](../linux/README.md#install). |

## Verify the checksum before running

Every official Windows release ships a `SHA256SUMS.txt` file on the [releases page](https://github.com/OnlyTerp/TerpPilot/releases/latest). On Windows, check your ZIP file in PowerShell before extracting:

```powershell
Get-FileHash .\TerpPilot-0.5.4.zip -Algorithm SHA256
```

Compare the printed hash with the matching line in `SHA256SUMS.txt` from the same release. If the two hashes do not match, delete the file and do not run it.

## Spoken replies, local or cloud

- **Spoken replies are on by default**, short and direct. Say `"Quiet mode."` at any time to mute spoken replies, or `"You can talk again"` to turn them back on.
- **No account required to start:** short commands (opening apps and tabs, timers, volume, media) run locally on your PC immediately.
- **Bring your own model when you want more:** connect a Claude or ChatGPT plan, an API key, or a [local model server](LOCAL.md) with no extra subscription from TerpPilot.
- **Background work on Windows:** TerpPilot works in your windows in the background so your mouse stays yours. See the [comparison with other assistants](COMPARE.md).
