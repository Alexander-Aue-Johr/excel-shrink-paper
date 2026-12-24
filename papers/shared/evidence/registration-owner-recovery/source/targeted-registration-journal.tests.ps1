$ErrorActionPreference = 'Stop'
$module = Import-Module (Join-Path $PSScriptRoot '../CaptureSetup.psm1') -Force -PassThru -DisableNameChecking
# Journal tests exercise only their own GUID, without scanning unrelated registrations.
& $module { function script:Remove-MissingCaptureRegistrations { param($key, $roots, $backupDirectory) } }
$temporaryRoot = [IO.Path]::GetFullPath([IO.Path]::GetTempPath())
$root = Join-Path $temporaryRoot ('registration-journal-test-' + [Guid]::NewGuid().ToString('N'))
$null = New-Item -ItemType Directory -Path $root
$identity = [Guid]::NewGuid().ToString()
$key = [Microsoft.Win32.Registry]::CurrentUser.CreateSubKey('Software\Microsoft\Office\16.0\WEF\Developer', $true)
try {
    foreach ($case in @('new', 'existing', 'later-change')) {
        $key.DeleteValue($identity, $false)
        if ($case -eq 'existing') { $key.SetValue($identity, 'previous-manifest', [Microsoft.Win32.RegistryValueKind]::String) }
        $directory = Join-Path $root $case
        $manifest = Join-Path $directory 'one-manifest.xml'
        $null = Register-AddIn $identity $manifest $directory
        $journal = Get-ChildItem -LiteralPath $directory -File -Filter 'addin-registration-*.json'
        if ($null -eq $journal -or $key.GetValue($identity) -cne $manifest) {
            throw 'Registration was not preceded by its recovery journal.'
        }
        if ($case -eq 'later-change') { $key.SetValue($identity, 'newer-registration') }
        Restore-CaptureRegistrationJournal $journal.FullName
        $expected = switch ($case) { 'existing' { 'previous-manifest' }; 'later-change' { 'newer-registration' }; default { $null } }
        if ($key.GetValue($identity) -cne $expected) { throw "Incorrect journal restore for $case." }
    }
    $blocked = Join-Path $root 'not-a-directory'
    [IO.File]::WriteAllText($blocked, 'block recovery directory')
    $key.SetValue($identity, 'preserve-on-backup-failure')
    $failed = $false
    try { $null = Register-AddIn $identity 'must-not-be-registered' $blocked }
    catch { $failed = $true }
    if (-not $failed -or $key.GetValue($identity) -cne 'preserve-on-backup-failure') {
        throw 'A failed durable journal must prevent registry mutation.'
    }
    Write-Output 'PASS: new/existing registration restore, later registration protected, backup failure prevents mutation.'
} finally {
    $key.DeleteValue($identity, $false)
    $key.Dispose()
    $resolved = [IO.Path]::GetFullPath($root)
    if (-not $resolved.StartsWith($temporaryRoot, [StringComparison]::OrdinalIgnoreCase) -or
        [IO.Path]::GetFileName($resolved) -notlike 'registration-journal-test-*') {
        throw 'Unexpected fixture cleanup path.'
    }
    Remove-Item -LiteralPath $resolved -Recurse -Force
}
