"""Baixa apenas o vocabulário público, verifica SHA256 e salva cache local.

Não acessa credenciais nem APIs pagas. Execute explicitamente na instalação
para obter contagem BPE; sem ele o núcleo permanece offline com teto por bytes.
"""
import hashlib
import urllib.request
from pathlib import Path
raiz=Path(__file__).resolve().parents[1]
arquivo=raiz/'data/cache/tokenizer/9b5ad71b2ce5302211f9c61530b329a4922fc6a4'
esperado='223921b76ee99bde995b7ff738513eef100fb51d18c93597a113bcffe865b2a7'
if arquivo.exists() and hashlib.sha256(arquivo.read_bytes()).hexdigest()==esperado:print('Vocabulário já verificado.')
else:
    dados=urllib.request.urlopen('https://openaipublic.blob.core.windows.net/encodings/cl100k_base.tiktoken',timeout=30).read()
    if hashlib.sha256(dados).hexdigest()!=esperado:raise ValueError('Hash do vocabulário não corresponde ao esperado.')
    arquivo.parent.mkdir(parents=True,exist_ok=True);arquivo.write_bytes(dados);print('Vocabulário verificado e salvo.')
