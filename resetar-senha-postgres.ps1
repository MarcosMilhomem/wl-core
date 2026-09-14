# Redefine a senha do usuario postgres da instalacao local do Windows.
#
# RODE NO POWERSHELL COMO ADMINISTRADOR (nao no Git Bash):
#   .\resetar-senha-postgres.ps1 -NovaSenha 'a-senha-que-voce-quer'
#
# Como funciona: troca a autenticacao local para 'trust' por alguns segundos, altera a
# senha, e devolve o pg_hba.conf ao que era. O bloco finally garante a restauracao
# mesmo se algo falhar no meio -- sem ele, um erro deixaria o banco sem senha nenhuma.
#
# Este arquivo e descartavel: pode apagar depois que funcionar.

param(
    [Parameter(Mandatory = $true)]
    [string]$NovaSenha,

    [string]$Versao = '17'
)

$ErrorActionPreference = 'Stop'

# Precisa de admin para escrever em Program Files e reiniciar o servico.
$identidade = [Security.Principal.WindowsIdentity]::GetCurrent()
$principal = New-Object Security.Principal.WindowsPrincipal($identidade)
if (-not $principal.IsInRole([Security.Principal.WindowsBuiltInRole]::Administrator)) {
    Write-Host "ERRO: abra o PowerShell COMO ADMINISTRADOR e rode de novo." -ForegroundColor Red
    Write-Host "  (menu Iniciar -> digite PowerShell -> botao direito -> Executar como administrador)"
    exit 1
}

$base = "C:\Program Files\PostgreSQL\$Versao"
$hba = "$base\data\pg_hba.conf"
$psql = "$base\bin\psql.exe"
$servico = "postgresql-x64-$Versao"

foreach ($caminho in @($hba, $psql)) {
    if (-not (Test-Path $caminho)) {
        Write-Host "ERRO: nao encontrei $caminho" -ForegroundColor Red
        Write-Host "  Se sua versao do PostgreSQL nao e a $Versao, rode com: -Versao 16"
        exit 1
    }
}

if (-not (Get-Service -Name $servico -ErrorAction SilentlyContinue)) {
    Write-Host "ERRO: servico '$servico' nao existe." -ForegroundColor Red
    Get-Service -Name 'postgresql*' | Select-Object Name, Status
    exit 1
}

$backup = "$hba.bak-reset"
Copy-Item $hba $backup -Force
Write-Host "backup do pg_hba.conf em $backup"

try {
    Write-Host "liberando a autenticacao local temporariamente..."
    (Get-Content $hba) -replace 'scram-sha-256', 'trust' | Set-Content $hba -Encoding ascii
    Restart-Service $servico
    Start-Sleep -Seconds 2

    Write-Host "alterando a senha..."
    # A senha vai entre aspas simples no SQL; dobra aspas simples internas.
    $escapada = $NovaSenha.Replace("'", "''")
    & $psql -U postgres -h localhost -c "ALTER USER postgres PASSWORD '$escapada'" | Out-Null
    if ($LASTEXITCODE -ne 0) { throw "psql falhou ao alterar a senha" }

    Write-Host "senha alterada." -ForegroundColor Green
}
finally {
    Copy-Item $backup $hba -Force
    Restart-Service $servico
    Start-Sleep -Seconds 2
    Write-Host "pg_hba.conf restaurado e servico reiniciado."
}

Write-Host ""
Write-Host "Agora, no Git Bash, dentro da pasta do projeto:" -ForegroundColor Cyan
Write-Host "  PGSENHA='sua-senha' ./bootstrap.sh"
