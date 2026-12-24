$ErrorActionPreference = 'Stop'
Import-Module (Join-Path $PSHOME 'Modules/Microsoft.PowerShell.Utility/Microsoft.PowerShell.Utility.psd1') -Force
Add-Type -AssemblyName System.IO.Compression
Add-Type -AssemblyName System.IO.Compression.FileSystem
Add-Type -Path (Join-Path $PSScriptRoot 'UnusedPrintAliases.cs') -ReferencedAssemblies @('System.IO.Compression', 'System.IO.Compression.FileSystem', 'System.Xml')
$groups = [UnusedPrintAliases].GetMethod('IndependentSharedFormulaNodes', [Reflection.BindingFlags]'Static,NonPublic')
$reader = [UnusedPrintAliases].GetNestedType('LocalExpressionReader', [Reflection.BindingFlags]'NonPublic')
$expressions = $reader.GetMethod('Accepts', [Reflection.BindingFlags]'Public,Static')
$cases = Get-Content -LiteralPath (Join-Path $PSScriptRoot 'rectangular-controls-input.json') -Raw | ConvertFrom-Json
$results = @()
foreach ($case in $cases.groups) {
    $doc = New-Object Xml.XmlDocument
    $doc.LoadXml($case.xml)
    $nodes = $groups.Invoke($null, @($doc.PSObject.BaseObject, 'xl/worksheets/sheet1.xml'))
    if ($nodes.Count -ne $case.expected) { throw ('Unexpected group result: ' + $case.name) }
    $results += [ordered]@{name=$case.name; observed=$nodes.Count; expected=$case.expected}
}
foreach ($case in $cases.expressions) {
    $actual = $expressions.Invoke($null, @($case.expression))
    if ($actual -ne $case.expected) { throw ('Unexpected Boolean result: ' + $case.expression) }
    $results += [ordered]@{expression=$case.expression; observed=$actual; expected=$case.expected}
}
$results | ConvertTo-Json -Depth 4 | Set-Content -LiteralPath (Join-Path $PSScriptRoot 'rectangular-controls-results.json') -Encoding UTF8
Write-Output '17 shared-group and 13 Boolean controls passed; private diagnostic prototype only.'
