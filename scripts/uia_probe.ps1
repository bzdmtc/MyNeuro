param(
    [string]$ProcessName = "QQ",
    [int]$MaxDepth = 8,
    [int]$MaxNodes = 220
)
$ErrorActionPreference = "Stop"
Add-Type -AssemblyName UIAutomationClient
Add-Type -AssemblyName UIAutomationTypes

$root = [System.Windows.Automation.AutomationElement]::RootElement
$procs = @(Get-Process -Name $ProcessName -ErrorAction SilentlyContinue | Where-Object { $_.MainWindowHandle -ne 0 })
if (-not $procs) { throw "no visible $ProcessName window" }
$walker = [System.Windows.Automation.TreeWalker]::ControlViewWalker
$script:nodes = 0

function Walk($el, [int]$depth) {
    if ($script:nodes -ge $MaxNodes -or $depth -gt $MaxDepth) { return }
    $script:nodes++
    $r = $el.Current.BoundingRectangle
    $line = ("{0}{1} | name='{2}' | id='{3}' | class='{4}' | {5},{6} {7}x{8}" -f (
        "  " * $depth), $el.Current.ControlType.ProgrammaticName,
        $el.Current.Name, $el.Current.AutomationId, $el.Current.ClassName,
        [int]$r.X, [int]$r.Y, [int]$r.Width, [int]$r.Height)
    Write-Output $line
    $child = $walker.GetFirstChild($el)
    while ($child -ne $null) {
        Walk $child ($depth + 1)
        $child = $walker.GetNextSibling($child)
    }
}

foreach ($p in $procs) {
    Write-Output "=== $($p.ProcessName) pid=$($p.Id) title='$($p.MainWindowTitle)' hwnd=$($p.MainWindowHandle) ==="
    $window = [System.Windows.Automation.AutomationElement]::FromHandle([IntPtr]$p.MainWindowHandle)
    Walk $window 0
}
