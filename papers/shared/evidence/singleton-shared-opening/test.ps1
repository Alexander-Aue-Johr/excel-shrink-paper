$ErrorActionPreference = 'Stop'
Import-Module (Join-Path $PSHOME 'Modules/Microsoft.PowerShell.Utility/Microsoft.PowerShell.Utility.psd1') -Force
Add-Type -AssemblyName System.IO.Compression
Add-Type -AssemblyName System.IO.Compression.FileSystem
Add-Type -Path (Join-Path $PSScriptRoot 'UnusedPrintAliases.cs') -ReferencedAssemblies @('System.IO.Compression', 'System.IO.Compression.FileSystem', 'System.Xml')
$method = [UnusedPrintAliases].GetMethod('IndependentSharedFormulaNodes', [Reflection.BindingFlags]'Static,NonPublic')
$cases = @(
    @{ name='singleton'; range='B182'; cell='B182'; expression='+B166-SUM(B150:B165)'; extra=''; expected=1 },
    @{ name='explicit-singleton'; range='B182:B182'; cell='B182'; expression='+B166-SUM(B150:B165)'; extra=''; expected=1 },
    @{ name='complete-pair'; range='B182:B183'; cell='B182'; expression='B166+1'; extra='<row r="183"><c r="B183"><f t="shared" si="0"/></c></row>'; expected=2 },
    @{ name='missing-follower'; range='B182:B183'; cell='B182'; expression='B166+1'; extra=''; expected=0 },
    @{ name='owner-outside'; range='B181'; cell='B182'; expression='B166+1'; extra=''; expected=0 },
    @{ name='reversed'; range='B183:B182'; cell='B182'; expression='B166+1'; extra=''; expected=0 },
    @{ name='invalid-address'; range='XFE182'; cell='B182'; expression='B166+1'; extra=''; expected=0 },
    @{ name='external'; range='B182'; cell='B182'; expression='[1]Sheet1!B166'; extra=''; expected=0 },
    @{ name='indirect'; range='B182'; cell='B182'; expression='INDIRECT("B166")'; extra=''; expected=0 },
    @{ name='extra-follower'; range='B182'; cell='B182'; expression='B166+1'; extra='<row r="183"><c r="B183"><f t="shared" si="0"/></c></row>'; expected=0 },
    @{ name='two-masters'; range='B182:B183'; cell='B182'; expression='B166+1'; extra='<row r="183"><c r="B183"><f t="shared" si="0" ref="B183">B167+1</f></c></row>'; expected=0 },
    @{ name='malformed-range'; range='B182:B182:B182'; cell='B182'; expression='B166+1'; extra=''; expected=0 }
)
$results = @()
foreach ($case in $cases) {
    $expression = [Security.SecurityElement]::Escape($case.expression)
    $xml = '<worksheet xmlns="http://schemas.openxmlformats.org/spreadsheetml/2006/main"><sheetData><row r="182"><c r="' + $case.cell + '"><f t="shared" si="0" ref="' + $case.range + '">' + $expression + '</f></c></row>' + $case.extra + '</sheetData></worksheet>'
    $document = New-Object Xml.XmlDocument
    $document.LoadXml($xml)
    $nodes = $method.Invoke($null, @($document.PSObject.BaseObject, 'xl/worksheets/sheet1.xml'))
    if ($nodes.Count -ne $case.expected) { throw ('Unexpected recognition: ' + $case.name + ' count=' + $nodes.Count) }
    $results += [ordered]@{ name=$case.name; expected=$case.expected; observed=$nodes.Count }
}
$results | ConvertTo-Json -Depth 5 | Set-Content -LiteralPath (Join-Path $PSScriptRoot 'controls.json') -Encoding UTF8
Write-Output 'Twelve private shared-group controls passed; no production admission.'
