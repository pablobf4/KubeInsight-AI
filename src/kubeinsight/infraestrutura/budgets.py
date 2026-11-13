"""Contagem BPE local com fallback conservador; nunca baixa arquivos implicitamente."""
import hashlib
from functools import lru_cache
from kubeinsight.infraestrutura.caminhos import RAIZ_PROJETO

VOCABULARIO_SHA256='223921b76ee99bde995b7ff738513eef100fb51d18c93597a113bcffe865b2a7'

# [apoio R2.6] Carrega apenas vocabulário público com hash verificado no cache do projeto.
@lru_cache(maxsize=1)
def tokenizador_local():
    """Carrega apenas vocabulário público com hash verificado no cache do projeto.

    Regex e especiais correspondem ao cl100k_base do tiktoken 0.14.0 instalado.
    Ausência/corrupção usa bytes como teto; não tenta acessar a rede.
    """
    arquivo=RAIZ_PROJETO/'data/cache/tokenizer/9b5ad71b2ce5302211f9c61530b329a4922fc6a4'
    if not arquivo.is_file() or hashlib.sha256(arquivo.read_bytes()).hexdigest()!=VOCABULARIO_SHA256:return None
    import tiktoken
    from tiktoken.load import load_tiktoken_bpe
    return tiktoken.Encoding(name='kubeinsight_cl100k_local',
        pat_str=r"'(?i:[sdmt]|ll|ve|re)|[^\r\n\p{L}\p{N}]?+\p{L}++|\p{N}{1,3}+| ?[^\s\p{L}\p{N}]++[\r\n]*+|\s++$|\s*[\r\n]|\s+(?!\S)|\s",
        mergeable_ranks=load_tiktoken_bpe(str(arquivo),expected_hash=VOCABULARIO_SHA256),
        special_tokens={'<|endoftext|>':100257,'<|fim_prefix|>':100258,'<|fim_middle|>':100259,'<|fim_suffix|>':100260,'<|endofprompt|>':100276})

# [apoio R2.6] Conta BPE quando disponível; uso faturável vem exclusivamente do provedor.
def estimar_tokens(texto: str) -> int:
    """Conta BPE quando disponível; uso faturável vem exclusivamente do provedor.

    Sem vocabulário, bytes UTF-8 são teto conservador. Especiais presentes em
    logs são texto comum, não controlam a tokenização nem a política do agente.
    """
    tokenizador=tokenizador_local()
    return len(tokenizador.encode(texto,disallowed_special=())) if tokenizador else len(texto.encode('utf-8'))
