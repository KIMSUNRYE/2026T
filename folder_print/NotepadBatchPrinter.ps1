param()

Add-Type -AssemblyName System.Windows.Forms
Add-Type -AssemblyName System.Drawing

$SelfTest = $args -contains '-SelfTest'

trap {
    try {
        $errorPath = Join-Path $PSScriptRoot 'startup-error.txt'
        $details = "메모장 일괄 인쇄 실행 오류`r`n시간: $([datetime]::Now)`r`n`r`n$($_ | Out-String)"
        [System.IO.File]::WriteAllText($errorPath, $details, (New-Object System.Text.UTF8Encoding($true)))
        [void][System.Windows.Forms.MessageBox]::Show(
            "앱을 실행하지 못했습니다.`r`n오류 내용은 startup-error.txt 파일에 저장했습니다.",
            '메모장 일괄 인쇄',
            [System.Windows.Forms.MessageBoxButtons]::OK,
            [System.Windows.Forms.MessageBoxIcon]::Error
        )
    }
    catch {}
    exit 1
}

[System.Windows.Forms.Application]::EnableVisualStyles()

function Get-DefaultPrinterName {
    try {
        $settings = New-Object System.Drawing.Printing.PrinterSettings
        if ($settings.IsValid -and -not [string]::IsNullOrWhiteSpace($settings.PrinterName)) {
            return $settings.PrinterName
        }
    }
    catch {}
    return $null
}

function Get-TargetFiles {
    param(
        [Parameter(Mandatory = $true)][string]$Folder,
        [Parameter(Mandatory = $true)][bool]$Recursive
    )

    $items = if ($Recursive) {
        Get-ChildItem -LiteralPath $Folder -File -Force -Recurse -ErrorAction SilentlyContinue
    }
    else {
        Get-ChildItem -LiteralPath $Folder -File -Force -ErrorAction SilentlyContinue
    }

    return @($items | Sort-Object FullName | ForEach-Object { $_.FullName })
}

function Show-Message {
    param(
        [string]$Text,
        [string]$Title = '메모장 일괄 인쇄',
        [System.Windows.Forms.MessageBoxIcon]$Icon = [System.Windows.Forms.MessageBoxIcon]::Information
    )
    [void][System.Windows.Forms.MessageBox]::Show(
        $form,
        $Text,
        $Title,
        [System.Windows.Forms.MessageBoxButtons]::OK,
        $Icon
    )
}

$form = New-Object System.Windows.Forms.Form
$form.Text = '메모장 일괄 인쇄'
$form.StartPosition = 'CenterScreen'
$form.Size = New-Object System.Drawing.Size(760, 610)
$form.MinimumSize = New-Object System.Drawing.Size(760, 610)
$form.Font = New-Object System.Drawing.Font('Malgun Gothic', 9)
$form.MaximizeBox = $false

$titleLabel = New-Object System.Windows.Forms.Label
$titleLabel.Text = '폴더 안의 모든 파일을 현재 기본 프린터로 인쇄합니다.'
$titleLabel.Location = New-Object System.Drawing.Point(22, 18)
$titleLabel.Size = New-Object System.Drawing.Size(690, 27)
$titleLabel.Font = New-Object System.Drawing.Font('Malgun Gothic', 12, [System.Drawing.FontStyle]::Bold)
$form.Controls.Add($titleLabel)

$printerCaption = New-Object System.Windows.Forms.Label
$printerCaption.Text = '현재 기본 프린터'
$printerCaption.Location = New-Object System.Drawing.Point(23, 55)
$printerCaption.Size = New-Object System.Drawing.Size(120, 22)
$form.Controls.Add($printerCaption)

$printerValue = New-Object System.Windows.Forms.Label
$printerValue.Location = New-Object System.Drawing.Point(145, 55)
$printerValue.Size = New-Object System.Drawing.Size(480, 22)
$printerValue.ForeColor = [System.Drawing.Color]::DarkBlue
$form.Controls.Add($printerValue)

$refreshPrinterButton = New-Object System.Windows.Forms.Button
$refreshPrinterButton.Text = '새로 고침'
$refreshPrinterButton.Location = New-Object System.Drawing.Point(632, 50)
$refreshPrinterButton.Size = New-Object System.Drawing.Size(90, 30)
$form.Controls.Add($refreshPrinterButton)

$folderCaption = New-Object System.Windows.Forms.Label
$folderCaption.Text = '인쇄할 폴더'
$folderCaption.Location = New-Object System.Drawing.Point(23, 96)
$folderCaption.Size = New-Object System.Drawing.Size(110, 22)
$form.Controls.Add($folderCaption)

$folderTextBox = New-Object System.Windows.Forms.TextBox
$folderTextBox.Location = New-Object System.Drawing.Point(23, 120)
$folderTextBox.Size = New-Object System.Drawing.Size(595, 27)
$form.Controls.Add($folderTextBox)

$browseButton = New-Object System.Windows.Forms.Button
$browseButton.Text = '폴더 선택'
$browseButton.Location = New-Object System.Drawing.Point(632, 116)
$browseButton.Size = New-Object System.Drawing.Size(90, 32)
$form.Controls.Add($browseButton)

$recursiveCheckBox = New-Object System.Windows.Forms.CheckBox
$recursiveCheckBox.Text = '하위 폴더의 파일도 포함'
$recursiveCheckBox.Location = New-Object System.Drawing.Point(23, 160)
$recursiveCheckBox.Size = New-Object System.Drawing.Size(205, 25)
$recursiveCheckBox.Checked = $true
$form.Controls.Add($recursiveCheckBox)

$delayCaption = New-Object System.Windows.Forms.Label
$delayCaption.Text = '파일 간 대기 시간(초)'
$delayCaption.Location = New-Object System.Drawing.Point(390, 162)
$delayCaption.Size = New-Object System.Drawing.Size(155, 22)
$form.Controls.Add($delayCaption)

$delayInput = New-Object System.Windows.Forms.NumericUpDown
$delayInput.Location = New-Object System.Drawing.Point(550, 159)
$delayInput.Size = New-Object System.Drawing.Size(68, 27)
$delayInput.Minimum = 1
$delayInput.Maximum = 30
$delayInput.Value = 2
$form.Controls.Add($delayInput)

$scanButton = New-Object System.Windows.Forms.Button
$scanButton.Text = '파일 확인'
$scanButton.Location = New-Object System.Drawing.Point(632, 157)
$scanButton.Size = New-Object System.Drawing.Size(90, 32)
$form.Controls.Add($scanButton)

$warningPanel = New-Object System.Windows.Forms.Panel
$warningPanel.Location = New-Object System.Drawing.Point(23, 200)
$warningPanel.Size = New-Object System.Drawing.Size(699, 59)
$warningPanel.BackColor = [System.Drawing.Color]::FromArgb(255, 247, 224)
$form.Controls.Add($warningPanel)

$warningLabel = New-Object System.Windows.Forms.Label
$warningLabel.Text = "주의: 확장자와 관계없이 모든 파일을 메모장으로 인쇄합니다.`r`n이미지, PDF, 실행 파일 같은 비텍스트 파일은 읽을 수 없는 문자로 인쇄될 수 있습니다."
$warningLabel.Location = New-Object System.Drawing.Point(10, 8)
$warningLabel.Size = New-Object System.Drawing.Size(675, 45)
$warningLabel.ForeColor = [System.Drawing.Color]::FromArgb(120, 72, 0)
$warningPanel.Controls.Add($warningLabel)

$progressBar = New-Object System.Windows.Forms.ProgressBar
$progressBar.Location = New-Object System.Drawing.Point(23, 275)
$progressBar.Size = New-Object System.Drawing.Size(699, 23)
$form.Controls.Add($progressBar)

$statusLabel = New-Object System.Windows.Forms.Label
$statusLabel.Text = '폴더를 선택해 주세요.'
$statusLabel.Location = New-Object System.Drawing.Point(23, 305)
$statusLabel.Size = New-Object System.Drawing.Size(699, 23)
$form.Controls.Add($statusLabel)

$logBox = New-Object System.Windows.Forms.RichTextBox
$logBox.Location = New-Object System.Drawing.Point(23, 334)
$logBox.Size = New-Object System.Drawing.Size(699, 155)
$logBox.ReadOnly = $true
$logBox.BackColor = [System.Drawing.Color]::White
$logBox.DetectUrls = $false
$form.Controls.Add($logBox)

$printButton = New-Object System.Windows.Forms.Button
$printButton.Text = '인쇄 시작'
$printButton.Location = New-Object System.Drawing.Point(486, 510)
$printButton.Size = New-Object System.Drawing.Size(112, 38)
$printButton.BackColor = [System.Drawing.Color]::FromArgb(32, 101, 209)
$printButton.ForeColor = [System.Drawing.Color]::White
$printButton.FlatStyle = 'Flat'
$form.Controls.Add($printButton)

$cancelButton = New-Object System.Windows.Forms.Button
$cancelButton.Text = '중지'
$cancelButton.Location = New-Object System.Drawing.Point(610, 510)
$cancelButton.Size = New-Object System.Drawing.Size(112, 38)
$cancelButton.Enabled = $false
$form.Controls.Add($cancelButton)

$script:files = @()
$script:index = 0
$script:activeProcess = $null
$script:activeFile = $null
$script:activeStarted = [datetime]::MinValue
$script:nextStartAt = [datetime]::MinValue
$script:successCount = 0
$script:failureCount = 0
$script:cancelRequested = $false

function Add-LogLine {
    param([string]$Text)
    $logBox.AppendText("$Text`r`n")
    $logBox.SelectionStart = $logBox.TextLength
    $logBox.ScrollToCaret()
}

function Refresh-PrinterDisplay {
    $name = Get-DefaultPrinterName
    if ($null -eq $name) {
        $printerValue.Text = '사용 가능한 기본 프린터가 없습니다.'
        $printerValue.ForeColor = [System.Drawing.Color]::DarkRed
    }
    else {
        $printerValue.Text = $name
        $printerValue.ForeColor = [System.Drawing.Color]::DarkBlue
    }
    return $name
}

function Set-RunningState {
    param([bool]$Running)
    $browseButton.Enabled = -not $Running
    $scanButton.Enabled = -not $Running
    $printButton.Enabled = -not $Running
    $folderTextBox.Enabled = -not $Running
    $recursiveCheckBox.Enabled = -not $Running
    $delayInput.Enabled = -not $Running
    $refreshPrinterButton.Enabled = -not $Running
    $cancelButton.Enabled = $Running
}

function Complete-Run {
    $timer.Stop()
    Set-RunningState $false
    $progressBar.Value = [Math]::Min($progressBar.Maximum, $script:index)

    if ($script:cancelRequested) {
        $statusLabel.Text = "중지됨: 성공 $($script:successCount)개, 실패 $($script:failureCount)개"
        Add-LogLine '--- 사용자가 나머지 인쇄를 중지했습니다. ---'
    }
    else {
        $statusLabel.Text = "완료: 성공 $($script:successCount)개, 실패 $($script:failureCount)개"
        Add-LogLine '--- 모든 파일 처리가 끝났습니다. ---'
        [System.Media.SystemSounds]::Asterisk.Play()
    }
}

$timer = New-Object System.Windows.Forms.Timer
$timer.Interval = 250
$timer.Add_Tick({
    if ($script:cancelRequested) {
        Complete-Run
        return
    }

    if ($null -ne $script:activeProcess) {
        $finished = $false
        try { $finished = $script:activeProcess.HasExited } catch { $finished = $true }

        if ($finished) {
            $script:successCount++
            Add-LogLine "완료  : $($script:activeFile)"
            try { $script:activeProcess.Dispose() } catch {}
            $script:activeProcess = $null
            $script:activeFile = $null
            $script:nextStartAt = [datetime]::Now.AddSeconds([double]$delayInput.Value)
        }
        elseif (([datetime]::Now - $script:activeStarted).TotalSeconds -ge 45) {
            $script:successCount++
            Add-LogLine "전달됨: $($script:activeFile) (메모장 응답 대기 시간이 길어 다음 파일로 진행)"
            $script:activeProcess = $null
            $script:activeFile = $null
            $script:nextStartAt = [datetime]::Now.AddSeconds([double]$delayInput.Value)
        }
        return
    }

    if ($script:index -ge $script:files.Count) {
        Complete-Run
        return
    }

    if ([datetime]::Now -lt $script:nextStartAt) { return }

    $file = $script:files[$script:index]
    $script:index++
    $progressBar.Value = [Math]::Min($progressBar.Maximum, $script:index)
    $statusLabel.Text = "$($script:index) / $($script:files.Count) : $file"

    try {
        $startInfo = New-Object System.Diagnostics.ProcessStartInfo
        $startInfo.FileName = "$env:WINDIR\System32\notepad.exe"
        $startInfo.Arguments = '/p "' + $file + '"'
        $startInfo.UseShellExecute = $false
        $startInfo.CreateNoWindow = $true
        $process = [System.Diagnostics.Process]::Start($startInfo)
        if ($null -eq $process) { throw '메모장을 시작하지 못했습니다.' }
        $script:activeProcess = $process
        $script:activeFile = $file
        $script:activeStarted = [datetime]::Now
        Add-LogLine "인쇄  : $file"
    }
    catch {
        $script:failureCount++
        Add-LogLine "실패  : $file - $($_.Exception.Message)"
        $script:nextStartAt = [datetime]::Now.AddSeconds([double]$delayInput.Value)
    }
})

$browseButton.Add_Click({
    $dialog = New-Object System.Windows.Forms.FolderBrowserDialog
    $dialog.Description = '인쇄할 파일이 있는 폴더를 선택하세요.'
    $dialog.ShowNewFolderButton = $false
    if (-not [string]::IsNullOrWhiteSpace($folderTextBox.Text) -and
        (Test-Path -LiteralPath $folderTextBox.Text -PathType Container)) {
        $dialog.SelectedPath = $folderTextBox.Text
    }
    if ($dialog.ShowDialog($form) -eq [System.Windows.Forms.DialogResult]::OK) {
        $folderTextBox.Text = $dialog.SelectedPath
        $statusLabel.Text = '파일 확인을 누르면 인쇄할 파일 수를 셉니다.'
    }
    $dialog.Dispose()
})

$scanButton.Add_Click({
    $folder = $folderTextBox.Text.Trim()
    if ([string]::IsNullOrWhiteSpace($folder) -or
        -not (Test-Path -LiteralPath $folder -PathType Container)) {
        Show-Message '올바른 폴더를 선택해 주세요.' '폴더 확인' ([System.Windows.Forms.MessageBoxIcon]::Warning)
        return
    }
    $found = @(Get-TargetFiles -Folder $folder -Recursive $recursiveCheckBox.Checked)
    $statusLabel.Text = "인쇄 대상 파일: $($found.Count)개"
    $logBox.Clear()
    Add-LogLine "확인한 폴더: $folder"
    Add-LogLine "파일 수: $($found.Count)개"
})

$refreshPrinterButton.Add_Click({ [void](Refresh-PrinterDisplay) })

$printButton.Add_Click({
    $folder = $folderTextBox.Text.Trim()
    if ([string]::IsNullOrWhiteSpace($folder) -or
        -not (Test-Path -LiteralPath $folder -PathType Container)) {
        Show-Message '올바른 폴더를 선택해 주세요.' '폴더 확인' ([System.Windows.Forms.MessageBoxIcon]::Warning)
        return
    }

    $printer = Refresh-PrinterDisplay
    if ($null -eq $printer) {
        Show-Message 'Windows에서 기본 프린터를 먼저 설정해 주세요.' '프린터 확인' ([System.Windows.Forms.MessageBoxIcon]::Warning)
        return
    }

    $script:files = @(Get-TargetFiles -Folder $folder -Recursive $recursiveCheckBox.Checked)
    if ($script:files.Count -eq 0) {
        Show-Message '선택한 폴더에 인쇄할 파일이 없습니다.' '파일 확인' ([System.Windows.Forms.MessageBoxIcon]::Information)
        return
    }

    $answer = [System.Windows.Forms.MessageBox]::Show(
        $form,
        "프린터: $printer`r`n파일 수: $($script:files.Count)개`r`n`r`n모든 파일을 메모장으로 인쇄하시겠습니까?`r`n비텍스트 파일은 읽을 수 없는 문자로 인쇄될 수 있습니다.",
        '인쇄 시작 확인',
        [System.Windows.Forms.MessageBoxButtons]::YesNo,
        [System.Windows.Forms.MessageBoxIcon]::Warning,
        [System.Windows.Forms.MessageBoxDefaultButton]::Button2
    )
    if ($answer -ne [System.Windows.Forms.DialogResult]::Yes) { return }

    $script:index = 0
    $script:activeProcess = $null
    $script:activeFile = $null
    $script:nextStartAt = [datetime]::Now
    $script:successCount = 0
    $script:failureCount = 0
    $script:cancelRequested = $false
    $progressBar.Minimum = 0
    $progressBar.Maximum = $script:files.Count
    $progressBar.Value = 0
    $logBox.Clear()
    Add-LogLine "기본 프린터: $printer"
    Add-LogLine "인쇄 시작: $($script:files.Count)개 파일"
    Set-RunningState $true
    $timer.Start()
})

$cancelButton.Add_Click({
    $script:cancelRequested = $true
    $cancelButton.Enabled = $false
    $statusLabel.Text = '중지하는 중입니다...'
})

$form.Add_FormClosing({
    param($sender, $eventArgs)
    if ($timer.Enabled) {
        $answer = [System.Windows.Forms.MessageBox]::Show(
            $form,
            '인쇄 작업이 진행 중입니다. 아직 전달하지 않은 파일의 인쇄를 중지하고 닫을까요?',
            '앱 종료 확인',
            [System.Windows.Forms.MessageBoxButtons]::YesNo,
            [System.Windows.Forms.MessageBoxIcon]::Question
        )
        if ($answer -ne [System.Windows.Forms.DialogResult]::Yes) {
            $eventArgs.Cancel = $true
        }
        else {
            $timer.Stop()
        }
    }
})

[void](Refresh-PrinterDisplay)
if ($SelfTest) {
    $testFolder = Split-Path -Parent $PSCommandPath
    $testFiles = @(Get-TargetFiles -Folder $testFolder -Recursive $false)
    if ($testFiles.Count -lt 2) { throw 'Self-test could not enumerate the app files.' }
    Write-Output "SELFTEST_OK files=$($testFiles.Count)"
    $timer.Dispose()
    $form.Dispose()
    return
}
[void]$form.ShowDialog()
$timer.Dispose()
$form.Dispose()
