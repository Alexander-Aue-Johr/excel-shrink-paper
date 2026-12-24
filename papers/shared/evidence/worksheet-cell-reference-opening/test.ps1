$ErrorActionPreference = 'Stop'
Import-Module (Join-Path $PSHOME 'Modules/Microsoft.PowerShell.Utility/Microsoft.PowerShell.Utility.psd1') -Force
Add-Type -AssemblyName System.IO.Compression
Add-Type -AssemblyName System.IO.Compression.FileSystem
Add-Type -Path (Join-Path $PSScriptRoot 'UnusedPrintAliases.cs') -ReferencedAssemblies @('System.IO.Compression', 'System.IO.Compression.FileSystem', 'System.Xml')
$reference = [UnusedPrintAliases].GetMethod('IsIndependentWorksheetCellReference', [Reflection.BindingFlags]'Static,NonPublic')
$reader = [UnusedPrintAliases].GetNestedType('LocalExpressionReader', [Reflection.BindingFlags]'NonPublic')
$local = $reader.GetMethod('Accepts', [Reflection.BindingFlags]'Static,Public')
$cases = Get-Content -LiteralPath (Join-Path $PSScriptRoot 'controls-input.json') -Raw | ConvertFrom-Json
$sheets = New-Object 'System.Collections.Generic.List[string]'
foreach ($name in $cases.sheets) { $sheets.Add($name) }
$results = @()
foreach ($case in $cases.references) {
    $actual = $reference.Invoke($null, @($case.expression, $sheets.PSObject.BaseObject))
    if ($actual -ne $case.expected) { throw ('Unexpected worksheet operand: ' + $case.expression) }
    $results += [ordered]@{kind='reference'; expression=$case.expression; expected=$case.expected; observed=$actual}
}
foreach ($case in $cases.absolute) {
    $actual = $local.Invoke($null, @($case.expression))
    if ($actual -ne $case.expected) { throw ('Unexpected absolute operand: ' + $case.expression) }
    $results += [ordered]@{kind='absolute'; expression=$case.expression; expected=$case.expected; observed=$actual}
}
$results | ConvertTo-Json -Depth 4 | Set-Content -LiteralPath (Join-Path $PSScriptRoot 'controls-results.json') -Encoding UTF8
Write-Output '24 worksheet-reference and20 absolute-reference controls agree with independent results.'
