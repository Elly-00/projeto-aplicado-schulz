$ErrorActionPreference = 'Stop'
Set-Location $PSScriptRoot
New-Item -ItemType Directory -Force evidencias_build | Out-Null
Start-Transcript -Path evidencias_build/build_windows.txt -Force
try {
    py -3 -m venv .venv
    if ($LASTEXITCODE -ne 0) { throw 'Instale Python 3.12 ou superior para Windows, com Tcl/Tk.' }
    & .\.venv\Scripts\python.exe -m pip install -r requirements.txt
    if ($LASTEXITCODE -ne 0) { throw 'Falha na instalação das dependências.' }
    & .\.venv\Scripts\python.exe 09_testes.py
    if ($LASTEXITCODE -ne 0) { throw 'Testes falharam. Build interrompido.' }
    & .\.venv\Scripts\python.exe -m PyInstaller --noconfirm --clean --onefile --windowed --name Schulz_Calibracao --hidden-import 04_classes 07_gerador_certificado.py
    if ($LASTEXITCODE -ne 0) { throw 'Falha no empacotamento.' }
    Get-FileHash dist\Schulz_Calibracao.exe -Algorithm SHA256 | Format-List | Out-File evidencias_build/sha256.txt
    Write-Host 'Build concluído. Abra dist\Schulz_Calibracao.exe e execute os testes de aceitação do manual.'
} finally { Stop-Transcript }
