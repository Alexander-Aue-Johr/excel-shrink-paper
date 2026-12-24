"""Reproduce alias preparations on the exact two new opening contexts."""
import importlib.util
import json
from pathlib import Path

from worksheet_view_package_evidence_v1 import digest

BASE = Path(__file__).parent
ROOT = Path('I:/deltasieve-work/post-icde2027/grouped-alias-source-witnesses-20261213-2507')


def main():
    failure_path = Path('I:/deltasieve-work/post-icde2027/grouped-next32-full-source-20261213-2499/proof.json')
    failures = json.loads(failure_path.read_bytes())['unqualified']
    assert len(failures) == 2
    stage_path = BASE / 'grouped-release-runtime-candidate-20261213-2470.json'
    stage = json.loads(stage_path.read_bytes())
    helper = Path(stage['runtime']) / 'office-capture/UnusedPrintAliases.cs'
    assert digest(helper) == stage['files']['office-capture/UnusedPrintAliases.cs']
    native = json.loads((BASE / 'grouped-next32-corpus-native-20261213-2490.json').read_bytes())
    results = {row['id']: row for row in native['results']}
    rows = []
    for failure in failures:
        result = results[failure['id']]
        report_path = Path(result['report'])
        assert digest(report_path) == result['report_sha256']
        report = json.loads(report_path.read_bytes())
        for lane, filename in [('O', 'original.before-save.xlsx'), ('SD', 'default.before-save.xlsx')]:
            source = report_path.parent.parent / 'comparison' / filename
            evidence = report['capture_preparation'][lane]['unused_print_alias_preparation']
            identity = digest(source)
            assert evidence['source_sha256'] in (None, identity)
            rows.append(dict(id=result['id'], lane=lane, source=str(source), source_sha256=identity,
                             native_alias_evidence=evidence))
    ROOT.mkdir()
    (ROOT / 'copies').mkdir()
    (ROOT / 'temp').mkdir()
    (ROOT / 'inputs.json').write_text(json.dumps(rows, indent=2), encoding='utf-8')
    script = r"""$ErrorActionPreference = 'Stop'
Import-Module (Join-Path $PSHOME 'Modules/Microsoft.PowerShell.Utility/Microsoft.PowerShell.Utility.psd1') -Force
Add-Type -AssemblyName System.IO.Compression
Add-Type -AssemblyName System.IO.Compression.FileSystem
function Identity([string]$Path) {
    $stream = [IO.File]::OpenRead($Path)
    $hash = [Security.Cryptography.SHA256]::Create()
    try { return [BitConverter]::ToString($hash.ComputeHash($stream)).Replace('-','').ToLowerInvariant() }
    finally { $hash.Dispose(); $stream.Dispose() }
}
$binding = Get-Content -LiteralPath (Join-Path $PSScriptRoot 'helper.json') -Raw | ConvertFrom-Json
if ((Identity $binding.path) -cne $binding.sha256) { throw 'Helper identity differs' }
Add-Type -Path $binding.path -ReferencedAssemblies @('System.IO.Compression','System.IO.Compression.FileSystem','System.Xml','System.Core')
$rows = Get-Content -LiteralPath (Join-Path $PSScriptRoot 'inputs.json') -Raw | ConvertFrom-Json
$output = @()
foreach ($row in $rows) {
    if ((Identity $row.source) -cne $row.source_sha256) { throw 'Source identity differs' }
    $target = Join-Path (Join-Path $PSScriptRoot 'copies') ($row.id.Substring(0,20) + '-' + $row.lane + '.xlsx')
    Copy-Item -LiteralPath $row.source -Destination $target -ErrorAction Stop
    $preparation = [UnusedPrintAliases]::Prepare($target)
    if ((Identity $row.source) -cne $row.source_sha256) { throw 'Source changed' }
    if ($preparation.Status -cne $row.native_alias_evidence.status -or $preparation.Reason -cne $row.native_alias_evidence.reason) { throw 'Alias status differs' }
    $preparedIdentity = Identity $target
    if ($row.native_alias_evidence.prepared_sha256 -and $preparedIdentity -cne $row.native_alias_evidence.prepared_sha256) { throw 'Prepared alias identity differs' }
    $output += [ordered]@{ id=$row.id; lane=$row.lane; source=$row.source; source_sha256=$row.source_sha256; prepared=$target; prepared_sha256=$preparedIdentity; native_alias_evidence=$row.native_alias_evidence; preparation=$preparation }
}
$output | ConvertTo-Json -Depth 20 | Set-Content -LiteralPath (Join-Path $PSScriptRoot 'preparations.json') -Encoding UTF8
"""
    (ROOT / 'prepare.ps1').write_text(script, encoding='utf-8-sig')
    (ROOT / 'helper.json').write_text(json.dumps(dict(path=str(helper), sha256=digest(helper))), encoding='utf-8')
    spec = importlib.util.spec_from_file_location('bounded_file', BASE / 'bounded-file-experiment-1315-20261203.py')
    bounded = importlib.util.module_from_spec(spec)
    spec.loader.exec_module(bounded)
    bounded.ROOT = ROOT
    bounded.native.RESERVES = [(drive, 8 if drive in ('C', 'G') else 4)
                               for drive in ('C', 'G', 'I', 'E', 'F', 'D', 'J', 'V', 'R')]
    bounded.run(['powershell.exe', '-NoProfile', '-ExecutionPolicy', 'Bypass', '-File', str(ROOT / 'prepare.ps1')],
                'alias-preparation', timeout_seconds=1800)
    print('Four exact opening alias preparations closed; independent source inspection pending.')


if __name__ == '__main__':
    main()
