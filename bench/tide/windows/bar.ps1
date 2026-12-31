# bar.ps1 card | yes | no: read the question on TerpPilot's bar, or press one of its two buttons, as the person at the
# PC does. It goes through UI Automation: no mouse, no keyboard, no clipboard. TerpPilot has no other way to answer:
# what a program sends it is never a yes. So a button is only pressed while the bar still shows the question that
# was answered, word for word: $env:TERPPILOT_CARD is what "card" printed.
# It ends with 0; with 3 when that question is not there, and nothing was pressed.
param([Parameter(Mandatory)][ValidateSet('card', 'yes', 'no')][string]$what)
$ErrorActionPreference = 'Stop'
[Console]::OutputEncoding = New-Object Text.UTF8Encoding $false
Add-Type -AssemblyName UIAutomationClient, UIAutomationTypes
$ui = [Windows.Automation.AutomationElement]
$electron = if ($env:TERPPILOT_ELECTRON) { $env:TERPPILOT_ELECTRON } else { "$env:TERPPILOT_HOME/src/shell/node_modules/electron/dist/electron.exe" }
$electron = [IO.Path]::GetFullPath($electron)
# The bar floats above the others and takes no keyboard, and such a window is not always among the children of UI
# Automation's root. Windows itself lists all of them.
Add-Type -Namespace Tide -Name Windows -MemberDefinition @'
delegate bool Visit(IntPtr window, IntPtr more);
[DllImport("user32.dll")] static extern bool EnumWindows(Visit visit, IntPtr more);
[DllImport("user32.dll")] static extern bool IsWindowVisible(IntPtr window);
[DllImport("user32.dll")] static extern uint GetWindowThreadProcessId(IntPtr window, out uint process);
public static IntPtr[] Of(int[] processes) {
  var found = new System.Collections.Generic.List<IntPtr>();
  EnumWindows((window, more) => {
    uint process; GetWindowThreadProcessId(window, out process);
    if (IsWindowVisible(window) && Array.IndexOf(processes, (int)process) >= 0) found.Add(window);
    return true;
  }, IntPtr.Zero);
  return found.ToArray();
}
'@

function Named($place, $id) {
  $place.FindFirst('Descendants', (New-Object Windows.Automation.PropertyCondition $ui::AutomationIdProperty, $id))
}
function Texts($place) {
  $texts = New-Object Windows.Automation.PropertyCondition $ui::ControlTypeProperty, ([Windows.Automation.ControlType]::Text)
  foreach ($one in $place.FindAll('Descendants', $texts)) { $one.Current.Name }
}
# The windows of TerpPilot's own program alone: another one could call a button the same.
$its = @(Get-Process electron -ErrorAction SilentlyContinue | Where-Object { $_.Path -eq $electron } | ForEach-Object { $_.Id })
foreach ($handle in [Tide.Windows]::Of($its)) {
  $window = $ui::FromHandle($handle)
  # The question is a dialog. Its name is the whole headline, and in it stands what would go out.
  if (-not ($dialog = Named $window 'ask')) { continue }
  $line, $inside = $dialog.Current.Name, @(Texts $dialog)
  $item = $inside -join ''
  if ($what -eq 'card') {
    # Above it stand the headline once more and who gets it, what it costs or who asks.
    $above, $said = @(Texts (Named $window 'cap')), ''
    $above = @($above | Select-Object -First ($above.Count - $inside.Count))
    $sub = @(foreach ($one in $above) { if ($line.StartsWith("$said$one", 'Ordinal')) { $said += $one } elseif ($one.Trim()) { $one } })
    @{ line = $line; item = $item; sub = $sub -join "`n" } | ConvertTo-Json -Compress
    exit 0
  }
  $asked = $env:TERPPILOT_CARD | ConvertFrom-Json
  if ($line -cne $asked.line -or $item -cne $asked.item) { exit 3 }
  (Named $dialog $what).GetCurrentPattern([Windows.Automation.InvokePattern]::Pattern).Invoke()
  exit 0
}
exit 3
