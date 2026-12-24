$ErrorActionPreference = 'Stop'
Import-Module (Join-Path $PSHOME 'Modules/Microsoft.PowerShell.Utility/Microsoft.PowerShell.Utility.psd1') -Force
Add-Type -AssemblyName System.IO.Compression
Add-Type -AssemblyName System.IO.Compression.FileSystem
Add-Type -Path (Join-Path $PSScriptRoot 'UnusedPrintAliases.cs') -ReferencedAssemblies @('System.IO.Compression', 'System.IO.Compression.FileSystem', 'System.Xml')
$method = [UnusedPrintAliases].GetMethod('IndependentSharedFormulaNodes', [Reflection.BindingFlags]'Static,NonPublic')
$cases = @(
    @{ name='absent'; gap=''; expected=2 },
    @{ name='empty-style'; gap='<c r="B1" s="0"/>'; expected=2 },
    @{ name='value'; gap='<c r="B1"><v>1</v></c>'; expected=0 },
    @{ name='formula'; gap='<c r="B1"><f>Print_Area</f></c>'; expected=0 },
    @{ name='inline'; gap='<c r="B1"><is/></c>'; expected=0 },
    @{ name='attribute'; gap='<c r="B1" t="n"/>'; expected=0 },
    @{ name='duplicate-gap'; gap='<c r="B1"/><c r="B1"/>'; expected=0 },
    @{ name='duplicate-member'; gap='<c r="C1"/>'; expected=0 },
    @{ name='text'; gap='<c r="B1">text</c>'; expected=0 },
    @{ name='negative-style'; gap='<c r="B1" s="-1"/>'; expected=0 },
    @{ name='huge-style'; gap='<c r="B1" s="4294967296"/>'; expected=0 },
    @{ name='wrong-owner-row'; gap=''; extra='<row r="2"><c r="B1"/></row>'; expected=0 }
)
$results = @()
foreach ($case in $cases) {
    $xml = '<worksheet xmlns="http://schemas.openxmlformats.org/spreadsheetml/2006/main"><sheetData><row r="1"><c r="A1"><f t="shared" si="0" ref="A1:C1">A2+1</f></c>' + $case.gap + '<c r="C1"><f t="shared" si="0"/></c></row>' + $case.extra + '</sheetData></worksheet>'
    $document = New-Object Xml.XmlDocument
    $document.LoadXml($xml)
    $nodes = $method.Invoke($null, @($document.PSObject.BaseObject, 'xl/worksheets/sheet1.xml'))
    if ($nodes.Count -ne $case.expected) { throw ('Unexpected recognition: ' + $case.name + ' count=' + $nodes.Count) }
    $results += [ordered]@{ name=$case.name; expected=$case.expected; observed=$nodes.Count; xml=$xml }
}
$results | ConvertTo-Json -Depth 4 | Set-Content -LiteralPath (Join-Path $PSScriptRoot 'gap-controls.json') -Encoding UTF8
Write-Output 'Two positive and ten negative gap controls passed; private prototype only.'
