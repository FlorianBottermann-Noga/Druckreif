# Druckreif unter Windows installieren oder erneuern. In PowerShell:
#
#   irm https://raw.githubusercontent.com/FlorianBottermann-Noga/Druckreif/main/installieren.ps1 | iex
#
# Das Skript holt den geprueften Installer aus der Freigabe auf GitHub,
# vergleicht seine Pruefsumme und startet ihn. Druckreif landet nur im eigenen
# Benutzerkonto, ohne Administratorrechte. Vorhandene Werke bleiben unberuehrt.
#
# Bewusst nur ASCII: Windows PowerShell 5.1 liest Umlaute ohne BOM falsch.

& {
    $ErrorActionPreference = 'Stop'
    $ProgressPreference = 'SilentlyContinue'   # der Fortschrittsbalken bremst den Download stark

    # DRUCKREIF_QUELLE: andere Adresse mit denselben Dateien (fuer die Pruefung in der CI)
    $quelle = 'https://github.com/FlorianBottermann-Noga/Druckreif/releases/download/entwicklung'
    if ($env:DRUCKREIF_QUELLE) { $quelle = $env:DRUCKREIF_QUELLE }
    $name = 'Druckreif-Setup.exe'
    $ordner = $null

    try {
        if ($env:OS -ne 'Windows_NT') {
            throw 'Dieses Skript ist nur zum Einrichten unter Windows. Den Befehl zum Einrichten unter Linux nennt https://github.com/FlorianBottermann-Noga/Druckreif'
        }
        if (-not [Environment]::Is64BitOperatingSystem -or [Environment]::OSVersion.Version.Build -lt 17763) {
            throw 'Druckreif braucht Windows 11 oder Windows 10 ab Version 1809, jeweils mit 64 Bit.'
        }
        [Net.ServicePointManager]::SecurityProtocol = [Net.ServicePointManager]::SecurityProtocol -bor [Net.SecurityProtocolType]::Tls12

        $ordner = Join-Path ([IO.Path]::GetTempPath()) ('Druckreif-' + [Guid]::NewGuid().ToString('N'))
        $null = New-Item -ItemType Directory -Path $ordner
        $datei = Join-Path $ordner $name
        $summen = Join-Path $ordner 'SHA256SUMS'

        Write-Host 'Lade Druckreif von GitHub ...'
        try {
            Invoke-WebRequest -UseBasicParsing -Uri "$quelle/SHA256SUMS" -OutFile $summen
            Invoke-WebRequest -UseBasicParsing -Uri "$quelle/$name" -OutFile $datei
        } catch {
            throw "Der Download ist fehlgeschlagen. Bitte noch einmal versuchen. ($($_.Exception.Message))"
        }
        $soll = Get-Content $summen | Where-Object { $_ -match '^([0-9a-f]{64})  Druckreif-Setup\.exe$' } | ForEach-Object { $Matches[1] }
        if (-not $soll -or (Get-FileHash -Algorithm SHA256 -LiteralPath $datei).Hash -ne $soll) {
            throw 'Der Download ist nicht heil angekommen. Bitte noch einmal versuchen.'
        }

        Write-Host 'Installiere Druckreif ...'
        $lauf = Start-Process -FilePath $datei -ArgumentList '/SILENT', '/SUPPRESSMSGBOXES', '/NORESTART', '/CLOSEAPPLICATIONS' -PassThru
        $null = $lauf.Handle      # sonst kennt Windows PowerShell den Exitcode nicht
        $lauf.WaitForExit()       # nicht -Wait: das wartet auch auf das gestartete Druckreif
        if ($lauf.ExitCode -ne 0) { throw "Der Installer hat abgebrochen (Code $($lauf.ExitCode))." }

        Write-Host 'Druckreif ist installiert und startet gleich im Browser: http://localhost:8091/' -ForegroundColor Green
        Write-Host 'Das Symbol liegt auf dem Desktop. Frei nur zur nicht kommerziellen Nutzung (PolyForm Noncommercial 1.0.0).'
        $global:LASTEXITCODE = 0
    } catch {
        Write-Host "Druckreif wurde nicht installiert: $($_.Exception.Message)" -ForegroundColor Red
        $global:LASTEXITCODE = 1
    } finally {
        if ($ordner) { Remove-Item -Recurse -Force -LiteralPath $ordner -ErrorAction SilentlyContinue }
    }
}
