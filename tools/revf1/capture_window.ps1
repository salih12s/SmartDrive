param(
  [Parameter(Mandatory=$true)][string]$TitlePattern,
  [Parameter(Mandatory=$true)][string]$OutputFile
)
Add-Type -AssemblyName System.Drawing
Add-Type -TypeDefinition @'
using System;
using System.Runtime.InteropServices;
using System.Text;
public static class WindowRect {
    [StructLayout(LayoutKind.Sequential)] public struct Rect { public int Left, Top, Right, Bottom; }
    [DllImport("user32.dll")] public static extern bool GetWindowRect(IntPtr hWnd, out Rect rect);
    [DllImport("user32.dll")] public static extern bool PrintWindow(IntPtr hWnd, IntPtr hdcBlt, uint nFlags);
    public delegate bool EnumWindowsProc(IntPtr hWnd, IntPtr lParam);
    [DllImport("user32.dll")] public static extern bool EnumWindows(EnumWindowsProc callback, IntPtr lParam);
    [DllImport("user32.dll")] public static extern bool IsWindowVisible(IntPtr hWnd);
    [DllImport("user32.dll", CharSet=CharSet.Unicode)] public static extern int GetWindowText(IntPtr hWnd, StringBuilder text, int maxCount);
    public static IntPtr FindWindowByTitle(string query) {
        IntPtr found = IntPtr.Zero;
        EnumWindows((hWnd, unused) => {
            {
                var text = new StringBuilder(512);
                GetWindowText(hWnd, text, text.Capacity);
                if (text.ToString().IndexOf(query, StringComparison.OrdinalIgnoreCase) >= 0) {
                    Rect bounds;
                    if (GetWindowRect(hWnd, out bounds) &&
                        bounds.Right-bounds.Left >= 300 && bounds.Bottom-bounds.Top >= 200) {
                        found = hWnd;
                        return false;
                    }
                }
            }
            return true;
        }, IntPtr.Zero);
        return found;
    }
}
'@
$process = Get-Process | Where-Object { $_.MainWindowTitle -match $TitlePattern } | Select-Object -First 1
$handle = if ($process) { $process.MainWindowHandle } else { [WindowRect]::FindWindowByTitle($TitlePattern) }
if ($handle -eq [IntPtr]::Zero) { throw "No visible window matching $TitlePattern" }
$rect = New-Object WindowRect+Rect
if (-not [WindowRect]::GetWindowRect($handle, [ref]$rect)) { throw 'GetWindowRect failed' }
$width = $rect.Right - $rect.Left
$height = $rect.Bottom - $rect.Top
if ($width -lt 100 -or $height -lt 100) { throw "Invalid window size $width x $height" }
$bitmap = New-Object System.Drawing.Bitmap($width, $height)
$graphics = [System.Drawing.Graphics]::FromImage($bitmap)
try {
    $dc = $graphics.GetHdc()
    try {
        if (-not [WindowRect]::PrintWindow($handle, $dc, 2)) { throw 'PrintWindow failed' }
    } finally { $graphics.ReleaseHdc($dc) }
    $bitmap.Save($OutputFile, [System.Drawing.Imaging.ImageFormat]::Png)
    Write-Output "$TitlePattern window: $width x $height -> $OutputFile"
} finally {
    $graphics.Dispose()
    $bitmap.Dispose()
}
