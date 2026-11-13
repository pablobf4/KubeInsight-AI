param([ValidateSet('demo','real')][string]$Modo='demo',[switch]$SemNLI,[switch]$Web)
$ErrorActionPreference='Stop'
$raizProjeto=Split-Path -Parent $PSScriptRoot
Set-Location -LiteralPath $raizProjeto
$env:PYTHONPATH=Join-Path $raizProjeto 'src'
$env:PYTHONIOENCODING='utf-8'
$env:PYTHONDONTWRITEBYTECODE='1'
$env:KUBEINSIGHT_MODE=$Modo
if ($Web) { & .\.venv\Scripts\python.exe -m streamlit run app.py --server.address 127.0.0.1 }
elseif ($SemNLI) { & .\.venv\Scripts\python.exe -m kubeinsight --sem-nli }
else { & .\.venv\Scripts\python.exe -m kubeinsight }
