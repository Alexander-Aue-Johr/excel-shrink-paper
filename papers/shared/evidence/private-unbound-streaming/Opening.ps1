# Opening steps share the resident session's owned processes, metrics and controls.
# They preserve per-workbook staging, private desktops and add-in readiness semantics.

function Initialize-ResidentClientRequest {
    <# .SYNOPSIS
    Reserve capacity, validate a new client and publish its initial staging state.
    #>
    param($spec, $visibilityOverride)
    if ($null -eq $script:captureGroupSlot) {
        $script:captureGroupSlot = Enter-CaptureGroupSlot
        $specs = @(Get-ChildItem -LiteralPath (Join-Path $session 'clients') -File -Filter '*.json' | Sort-Object Name)
        $capacity = [IO.File]::ReadAllText((Join-Path $session 'capacity.json'), $utf8) | ConvertFrom-Json
        $script:reservedClientCount = [int]$capacity.reserved_clients
        if ($reservedClientCount -lt $specs.Count -or $reservedClientCount -gt 16) {
            throw 'Invalid resident client reservation.'
        }
    }
    $id = [string]$spec.client_id
    if ($id -notmatch '^[a-zA-Z0-9][a-zA-Z0-9_-]{0,79}$') { throw 'Invalid resident client id.' }
    if ($clients.ContainsKey($id)) { return }
    if ($clients.Count -ge 16) { throw 'Resident session exceeded 16 clients.' }
    $specCount = @(Get-ChildItem -LiteralPath (Join-Path $session 'clients') -File -Filter '*.json').Count
    if ($specCount -gt $reservedClientCount) { throw 'Resident session exceeded reserved Excel slots.' }
    $source = [IO.Path]::GetFullPath([string]$spec.source_path)
    if (-not (Test-Path -LiteralPath $source -PathType Leaf)) { throw "Resident workbook missing: $id" }
    $initialSheetIndex = if (@($spec.sheets).Count) {
        [int]$spec.sheets[0].index
    } else {
        [CaptureWorkbook]::FindVisibleChartSheetIndex($source)
    }
    Update-Resources
    $hideClient = Get-ResidentHideExcel
    if ($null -ne $visibilityOverride) { $hideClient = [bool]$visibilityOverride }
    $metrics.clients[$id] = [ordered]@{
        status='requested'
        stage='staging'
        requested_at=[DateTime]::UtcNow.ToString('o')
        pid=$null
        process_started_unix_ms=$null
        process_alive=$null
        heartbeat_count=0
        last_heartbeat_at=$null
        last_activity_at=$null
        hide_excel=[bool]$hideClient
        startup_seconds=$null
        opened_at=$null
        peak_private_bytes=0
        closed=$false
    }
    Write-ResourceMetrics
    return @{ id=$id; source=$source; initial_sheet_index=$initialSheetIndex }
}

function Prepare-ResidentClientWorkbook {
    <# .SYNOPSIS
    Stage a separate workbook, inject its add-in and register its manifest.
    #>
    param($spec, $request)
    $id = $request.id
    $source = $request.source
    $guid = [Guid]::NewGuid().ToString()
    if ($poolLease) { $guid = [string]$poolLease.manifest_id }
    [xml]$manifest = [IO.File]::ReadAllText((Join-Path $webStage 'manifest.xml'), $utf8).Replace('http://localhost:3000', $baseUrl)
    $manifest.SelectSingleNode("/*[local-name()='OfficeApp']/*[local-name()='Id']").InnerText = $guid
    $version = $manifest.SelectSingleNode("/*[local-name()='OfficeApp']/*[local-name()='Version']").InnerText.Trim()
    foreach ($node in $manifest.SelectNodes('//*[@DefaultValue]')) {
        $url = $node.GetAttribute('DefaultValue')
        if ($url.StartsWith($baseUrl + '/')) { $node.SetAttribute('DefaultValue', ($url + '?client=' + $id)) }
    }
    $manifestPath = Join-Path $stage ($id + '-manifest.xml')
    [IO.File]::WriteAllText($manifestPath, $manifest.OuterXml, $utf8)
    $book = Join-Path $stage ($id + [IO.Path]::GetExtension($source))
    Copy-Item -LiteralPath $source -Destination $book
    if ($env:EXCEL_SHRINK_CAPTURE_MANUAL_CALCULATION -eq '1') {
        # Normalize only the owned staging copy; a full native rebuild still follows.
        $ids = [DuplicateSheetIdCopies]::Prepare($book)
        $sheetMappings = @($ids.Sheets | ForEach-Object {
            [ordered]@{
                name = $_.Name
                relationship_id = $_.RelationshipId
                original_id = $_.OriginalId
                replacement_id = $_.ReplacementId
            }
        })
        $hasUnboundDeclarations = $ids.UnboundVeryHiddenIndices.Count -gt 0
        $sheetIdVersion = if ($hasUnboundDeclarations) { 2 } else { 1 }
        $sheetIdPolicy = if ($hasUnboundDeclarations) {
            'closed-local-sheet-id-normalization-with-unbound-veryhidden-v2'
        } else {
            'closed-local-sheet-id-normalization-v1'
        }
        $metrics.clients[$id].duplicate_sheet_id_preparation = [ordered]@{
            version = $sheetIdVersion
            policy = $sheetIdPolicy
            status = $ids.Status
            reason = $ids.Reason
            inspected_xml_parts = $ids.InspectedXmlParts
            inspected_xml_bytes = $ids.InspectedXmlBytes
            local_scope_indices = $ids.LocalScopeIndices
            external_cache_indices = $ids.ExternalCacheIndices
            sheet_count = $ids.SheetCount
            duplicate_ids = $ids.DuplicateIds
            package_parts = $ids.PackageParts
            package_uncompressed_bytes = $ids.PackageUncompressedBytes
            elapsed_milliseconds = $ids.ElapsedMilliseconds
            calc_chain_removed = $ids.CalcChainRemoved
            source_sha256 = $ids.SourceSha256
            prepared_sha256 = $ids.PreparedSha256
            workbook_xml_sha256 = $ids.WorkbookXmlSha256
            sheets = $sheetMappings
            changed_parts = @($ids.ChangedParts)
        }
        if ($hasUnboundDeclarations) {
            $metrics.clients[$id].duplicate_sheet_id_preparation.unbound_veryhidden_indices = @($ids.UnboundVeryHiddenIndices)
        }
        # Invalid saved selection state may block Excel before the add-in loads.
        # Preserve its source binding; do not request Excel's destructive repair mode.
        $selection = [InvalidPivotSelectionCopies]::Prepare($book)
        $selectionDecisions = @($selection.Decisions | ForEach-Object {
            [ordered]@{
                worksheet_part = $_.WorksheetPart
                pivot_part = $_.PivotPart
                field_index = $_.FieldIndex
                item_count = $_.ItemCount
                invalid_indices = @($_.InvalidIndices)
                removed_xml_sha256 = $_.RemovedXmlSha256
            }
        })
        $metrics.clients[$id].invalid_pivot_selection_preparation = [ordered]@{
            version = 1
            policy = 'closed-invalid-pivot-selection-v1'
            status = $selection.Status
            reason = $selection.Reason
            inspected_xml_bytes = $selection.InspectedXmlBytes
            package_parts = $selection.PackageParts
            source_sha256 = $selection.SourceSha256
            prepared_sha256 = $selection.PreparedSha256
            decisions = $selectionDecisions
            changed_parts = @($selection.ChangedParts)
        }
        # Inspect the private copy before adding taskpane metadata.
        $final = [MarkedFinalCopies]::Prepare($book)
        $changedParts = @()
        if ($final.Status -eq 'cleared_private_final') { $changedParts = @('docProps/custom.xml') }
        $metrics.clients[$id].marked_final_preparation = [ordered]@{
            version = 1
            policy = 'closed-local-final-flag-v1'
            status = $final.Status
            reason = $final.Reason
            package_parts = $final.PackageParts
            inspected_metadata_parts = $final.InspectedMetadataParts
            inspected_metadata_bytes = $final.InspectedMetadataBytes
            inspected_worksheet_parts = $final.InspectedWorksheetParts
            inspected_worksheet_bytes = $final.InspectedWorksheetBytes
            cell_formulas = $final.CellFormulas
            auxiliary_formulas = $final.AuxiliaryFormulas
            shared_masters = $final.SharedMasters
            shared_followers = $final.SharedFollowers
            array_masters = $final.ArrayMasters
            source_sha256 = $final.SourceSha256
            prepared_sha256 = $final.PreparedSha256
            changed_parts = $changedParts
        }
        $aliases = [UnusedPrintAliases]::Prepare($book)
        $renames = @($aliases.Renames | ForEach-Object {
            [ordered]@{
                original_name = $_.OriginalName
                local_sheet_index = $_.LocalSheetIndex
                replacement = $_.Replacement
                expression_sha256 = $_.ExpressionSha256
            }
        })
        $metrics.clients[$id].unused_print_alias_preparation = [ordered]@{
            version = 1
            policy = 'unused-reserved-print-names-v1'
            status = $aliases.Status
            reason = $aliases.Reason
            inspected_xml_parts = $aliases.InspectedXmlParts
            inspected_xml_bytes = $aliases.InspectedXmlBytes
            constant_formulas = $aliases.ConstantFormulas
            renamed_names = $renames.Count
            renames = $renames
            source_sha256 = $aliases.SourceSha256
            prepared_sha256 = $aliases.PreparedSha256
        }
    }
    Add-AutoOpenTaskpane $book $guid $version
    $legacySharedHeader = [CaptureWorkbook]::HasLegacySharedHeaderLink($book)
    for ($attempt = 0; $attempt -lt 12; $attempt++) {
        try {
            $manualCalculation = $env:EXCEL_SHRINK_CAPTURE_MANUAL_CALCULATION -eq '1'
            Set-InitialWorksheet $book ([int]$request.initial_sheet_index) $true $manualCalculation
            if ($manualCalculation) {
                $hints = [CaptureWorkbook]::PrepareKnownXllErrorHints($book)
                $metrics.clients[$id].xll_error_hint_preparation = [ordered]@{
                    version = 1
                    policy = 'known-xll-error-ca-v1'
                    cleared_hints = $hints.ClearedHints - $hints.ArithmeticHints - $hints.LegacyDateHints
                    inspected_worksheets = $hints.InspectedWorksheets
                    budget_skipped_worksheets = $hints.BudgetSkippedWorksheets
                    # Preserve the existing host envelope while identifying the
                    # arithmetic preparation separately from known XLL calls.
                    arithmetic_error_hint_preparation = [ordered]@{
                        version = 1
                        policy = 'local-scalar-arithmetic-error-ca-v1'
                        cleared_hints = $hints.ArithmeticHints
                    }
                    legacy_date_error_hint_preparation = [ordered]@{
                        version = 1
                        policy = 'exact-legacy-eomonth-error-ca-v1'
                        cleared_hints = $hints.LegacyDateHints
                    }
                }
            }
            break
        }
        catch { if ($attempt -eq 11) { throw }; Start-Sleep -Milliseconds 250 }
    }
    $metrics.clients[$id].legacy_shared_revision_headers_unlinked = $legacySharedHeader
    $registrations[$guid] = Register-AddIn $guid $manifestPath $session
    return @{ path=$book; registration=$guid }
}

function Start-ResidentClientExcel {
    <# .SYNOPSIS
    Start the owned Excel process and begin its launch-to-add-in-ready measurement.
    #>
    param([string]$id, $workbook, $visibilityOverride)
    # Each group starts independently. An add-in that never registers must
    # not prevent other groups from launching their own Excel processes.
    if (Test-Path -LiteralPath (Join-Path $session 'finish.json')) { throw 'Resident session finished before workbook startup.' }
    Add-SessionEvent 'opening_started' $id $null
    $arguments = '/x ' + (Quote-Argument $workbook.path)
    # Freeze visibility for this process. Study groups use their immutable
    # admission setting; standalone sessions use the next-launch preference.
    $hideClient = Get-ResidentHideExcel
    if ($null -ne $visibilityOverride) { $hideClient = [bool]$visibilityOverride }
    $desktopName = $null
    if ($hideClient) {
        if ($null -eq $script:captureDesktop) { $script:captureDesktop = New-Object CaptureDesktop }
        $desktopName = $captureDesktop.Name
    } elseif ($env:EXCEL_SHRINK_EXPECTED_DESKTOP) {
        # Targeted launchers own this desktop. Specify it explicitly: a helper
        # started through PowerShell must not redirect Excel to Default.
        if ($env:EXCEL_SHRINK_EXPECTED_DESKTOP -eq 'Default') { throw 'Expected a private capture desktop.' }
        $desktopName = $env:EXCEL_SHRINK_EXPECTED_DESKTOP
    }
    # Browser processes may be shared within a desktop, but a visible reset
    # must not attach to a browser running on this group's private desktop.
    $profileRoot = Join-Path $stage 'webview2-profile'
    $metrics.clients[$id].webview_profile_policy = 'fresh-isolated'
    if ($env:EXCEL_SHRINK_RESIDENT_PROFILE_ROOT) {
        $profileRoot = [IO.Path]::GetFullPath($env:EXCEL_SHRINK_RESIDENT_PROFILE_ROOT)
        $metrics.clients[$id].webview_profile_policy = 'pooled-isolated'
    }
    $env:WEBVIEW2_USER_DATA_FOLDER = Join-Path $profileRoot $(if ($desktopName) { 'private' } else { 'interactive' })
    $metrics.clients[$id].webview2_user_data_folder = $env:WEBVIEW2_USER_DATA_FOLDER
    $openClock = [Diagnostics.Stopwatch]::StartNew()
    if ($poolLease) {
        $desktopName = [string]$poolLease.process.desktop
        $process = [Diagnostics.Process]::GetProcessById([int]$poolLease.process.pid)
        if ($process.StartTime.ToUniversalTime().Ticks -ne ([DateTimeOffset]::Parse($poolLease.process.started_utc)).UtcTicks) {
            throw 'Pooled Excel process identity changed.'
        }
        Invoke-WorkbookPoolCommand $poolConnection $poolLease 'open_working_copy' $workbook.path $StartupTimeoutSeconds | Out-Null
        $metrics.clients[$id].webview_profile_policy = 'warm-worker-owned'
    } else { $process = $owned.Start($excelExecutable, $arguments, [bool]$hideClient, $desktopName) }
    $clients[$id] = @{
        process=$process
        open_clock=$openClock
        seen=$false
        closed=$false
        registration=$workbook.registration
        error_checking_scope=$null
        desktop_name=$desktopName
        hide_excel=[bool]$hideClient
        private_desktop=($null -ne $desktopName)
    }
    $metrics.clients[$id].window_mode = if ($desktopName) { 'private_desktop' } elseif ($hideClient) { 'hidden_window' } else { 'interactive_desktop' }
    $metrics.clients[$id].desktop_name = $desktopName
    $metrics.clients[$id].pid = $process.Id
    $metrics.clients[$id].process_started_unix_ms = ([DateTimeOffset]$process.StartTime.ToUniversalTime()).ToUnixTimeMilliseconds()
    $metrics.clients[$id].process_alive = $true
    $metrics.clients[$id].hide_excel = [bool]$hideClient
    $metrics.clients[$id].status = 'opening'
    $metrics.clients[$id].stage = 'waiting_for_addin'
    $metrics.clients[$id].opened_at = [DateTime]::UtcNow.ToString('o')
    Write-ResourceMetrics
}

function Wait-ResidentClientAddIn {
    <# .SYNOPSIS
    Wait for the actual add-in registration and then publish the ready state.
    #>
    param([string]$id)
    while ($true) {
        Update-Resources
        $health = Read-HostHealth
        if ($clients[$id].seen) { break }
        if (Test-Path -LiteralPath (Join-Path $session 'finish.json')) { throw 'Resident session finished during workbook startup.' }
        if (Test-ResidentDeadline 'opening' $clients[$id].open_clock.Elapsed.TotalSeconds) { throw "Resident Office add-in startup timeout: $id" }
        Start-Sleep -Milliseconds 200
    }
    $metrics.clients[$id].seen_at = [DateTime]::UtcNow.ToString('o')
    $metrics.clients[$id].status = 'ready'
    $metrics.clients[$id].stage = 'waiting_for_job'
    Write-ResourceMetrics
}
