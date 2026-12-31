# Instala Noobinal para esta persona, sin permisos de administrador, en %LOCALAPPDATA%\Noobinal.
# Trae su propio Python, el oficial, en esa misma carpeta: no cambia el que haya en la computadora.
# Las opciones son para probarlo: -Destino otra carpeta, -Python un paquete ya bajado, -Librerias una carpeta con las librerías, -SinAbrir, -SinAcceso.
param([string]$Destino = (Join-Path $env:LOCALAPPDATA "Noobinal"), [string]$Python, [string]$Librerias, [switch]$SinAbrir, [switch]$SinAcceso)
$ErrorActionPreference = "Stop"
$ProgressPreference = "SilentlyContinue"  # con la barra, Windows PowerShell baja mucho más lento
$Aqui = $PSScriptRoot
$Url = "https://api.nuget.org/v3-flatcontainer/python/3.12.10/python.3.12.10.nupkg"
$Huella = "u9pNz2iKlCEbYtUJaKkbOPMF0LjR7NkCafdKhvigpPzrt8oWKgdTpHaR6z3wyWQAm9PYGUxv0Zr66NX9AeHMDw=="  # SHA-512 que publica nuget.org

function Decir($t) { Write-Host ""; Write-Host "  $t" }

function Get-Huella($archivo) {
    $sha = [Security.Cryptography.SHA512]::Create()
    $flujo = [IO.File]::OpenRead($archivo)
    try { [Convert]::ToBase64String($sha.ComputeHash($flujo)) } finally { $flujo.Dispose(); $sha.Dispose() }
}

try {
    if (-not [Environment]::Is64BitOperatingSystem) { throw "Noobinal necesita un Windows de 64 bits." }
    try {
        $r = Invoke-WebRequest "http://127.0.0.1:8770/api/programa" -UseBasicParsing -TimeoutSec 2
        $abierto = $r.StatusCode -eq 200
    } catch { $abierto = $false }
    if ($abierto -and -not $SinAbrir) { throw "Noobinal está abierto. Cerralo, esperá unos segundos y volvé a hacer doble clic en Instalar Noobinal." }

    Write-Host ""
    Write-Host "  Instalando Noobinal en $Destino"
    New-Item -ItemType Directory -Force $Destino | Out-Null
    $exe = Join-Path $Destino "python\python.exe"

    if (-not (Test-Path $exe)) {
        Decir "1 de 3. Bajando Python (15 MB)..."
        $temporal = Join-Path $Destino "python.tmp"
        $paquete = Join-Path $Destino "python.nupkg"
        if ($Python) { Copy-Item $Python $paquete -Force }
        else {
            [Net.ServicePointManager]::SecurityProtocol = [Net.ServicePointManager]::SecurityProtocol -bor [Net.SecurityProtocolType]::Tls12
            Invoke-WebRequest $Url -OutFile $paquete -UseBasicParsing
            if ((Get-Huella $paquete) -ne $Huella) { Remove-Item $paquete; throw "Python no se bajó bien. Probá de nuevo." }
        }
        if (Test-Path $temporal) { Remove-Item -Recurse -Force $temporal }
        Add-Type -AssemblyName System.IO.Compression.FileSystem
        [IO.Compression.ZipFile]::ExtractToDirectory($paquete, $temporal)
        Move-Item (Join-Path $temporal "tools") (Join-Path $Destino "python")
        Remove-Item -Recurse -Force $temporal
        Remove-Item $paquete
    } else { Decir "1 de 3. Python ya estaba." }

    Decir "2 de 3. Bajando las librerías (45 MB). Puede tardar unos minutos..."
    $pedido = @("-m", "pip", "install", "--quiet", "--disable-pip-version-check", "--no-warn-script-location", "--only-binary", ":all:", "--require-hashes", "-r", (Join-Path $Aqui "requirements.txt"))
    if ($Librerias) { $pedido += @("--no-index", "--find-links", $Librerias) }
    $ErrorActionPreference = "Continue"  # pip escribe advertencias que no son errores
    & $exe $pedido
    $bien = $LASTEXITCODE -eq 0
    $ErrorActionPreference = "Stop"
    if (-not $bien) { throw "No se pudieron bajar las librerías. Fijate si hay internet y probá de nuevo." }

    Decir "3 de 3. Copiando Noobinal..."
    # los datos de la persona (mi_*.json y mis_*.json) no vienen en el paquete, así que volver a instalar no los pisa
    foreach ($c in "hud", "datos") { Copy-Item (Join-Path $Aqui $c) $Destino -Recurse -Force }
    foreach ($a in "requirements.txt", "README.md", "instalar.ps1", "Instalar Noobinal.bat", ".gitattributes", "version.json") { Copy-Item -LiteralPath (Join-Path $Aqui $a) $Destino -Force }
    Get-ChildItem $Destino -Recurse -File -Include *.py, *.pyw, *.bat, *.ps1 | Where-Object { $_.FullName -notlike "$Destino\python\*" } | Unblock-File
    $proyecto = (Get-Content (Join-Path $Aqui "version.json") -Raw -Encoding UTF8 | ConvertFrom-Json).proyecto
    [IO.File]::WriteAllText((Join-Path $Destino "instalacion.json"), (ConvertTo-Json @{ proyecto = $proyecto }))  # sin la marca BOM, que Python no espera
    foreach ($a in "actualizacion.json", "actualizando.tmp") { $x = Join-Path $Destino $a; if (Test-Path $x) { Remove-Item $x } }

    $programa = Join-Path $Destino "python\pythonw.exe"
    if (-not $SinAcceso) {
        $shell = New-Object -ComObject WScript.Shell
        foreach ($lugar in "Desktop", "Programs") {
            $acceso = $shell.CreateShortcut((Join-Path ([Environment]::GetFolderPath($lugar)) "Noobinal.lnk"))
            $acceso.TargetPath = $programa
            $acceso.Arguments = '"' + (Join-Path $Destino "hud\app.pyw") + '"'
            $acceso.WorkingDirectory = Join-Path $Destino "hud"
            $acceso.IconLocation = Join-Path $Destino "hud\noobinal.ico"
            $acceso.Save()
        }
    }
    Decir "Listo. Noobinal quedó instalado, con un ícono en el escritorio."
    if (-not $SinAbrir) {
        Decir "Se está abriendo. La primera vez tarda un poco más. Ya podés cerrar esta ventana."
        Start-Process $programa ('"' + (Join-Path $Destino "hud\app.pyw") + '"') -WorkingDirectory (Join-Path $Destino "hud")
    }
    exit 0
} catch {
    Write-Host ""
    Write-Host "  No se pudo instalar: $($_.Exception.Message)" -ForegroundColor Red
    exit 1
}
