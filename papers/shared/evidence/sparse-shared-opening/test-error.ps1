$ErrorActionPreference = 'Stop'
Import-Module (Join-Path $PSHOME 'Modules/Microsoft.PowerShell.Utility/Microsoft.PowerShell.Utility.psd1') -Force
Add-Type -AssemblyName System.IO.Compression
Add-Type -AssemblyName System.IO.Compression.FileSystem
Add-Type -Path (Join-Path $PSScriptRoot 'UnusedPrintAliases.cs') -ReferencedAssemblies @('System.IO.Compression', 'System.IO.Compression.FileSystem', 'System.Xml')
$reader = [UnusedPrintAliases].GetNestedType('LocalExpressionReader', [Reflection.BindingFlags]'NonPublic')
$method = $reader.GetMethod('Accepts', [Reflection.BindingFlags]'Public,Static')
$positive = @('#REF!', 'SUM(#REF!)', '#REF!+A1', 'A1+#REF!', 'SUM(100/B19*B20-100)', 'SUM(A1:A2)', 'B1', '1', '1-1')
$negative = @('#', '#R', '#REF', '#REF!Name', '#REF!A1', 'SUM(#REF!Name)', 'SUM([1]Sheet1!A1)', 'INDIRECT("A1")', 'Print_Area', '_FilterDatabase', 'SUM(#REF!)Name', '#REF!!', '#REF!#REF!', 'SUM(#REF!)+', 'SUM(#REF!)A1')
$results = @()
foreach ($expected in @($true, $false)) {
    $expressions = if ($expected) { $positive } else { $negative }
    foreach ($expression in $expressions) {
        $actual = $method.Invoke($null, @($expression))
        if ($actual -ne $expected) { throw ('Unexpected expression result: ' + $expression) }
        $results += [ordered]@{ expression=$expression; expected=$expected; accepted=$actual }
    }
}
$results | ConvertTo-Json -Depth 4 | Set-Content -LiteralPath (Join-Path $PSScriptRoot 'expression-controls.json') -Encoding UTF8
Write-Output 'Nine positive and fifteen negative error-token controls passed; private prototype only.'
