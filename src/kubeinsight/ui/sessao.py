"""Estado da interface por sessão, sem dependência de Streamlit ou serviços."""
import uuid


# [R3.6, R5.4, R5.5] Conserva o identificador e as mensagens em cada atualização da página.
def garantir_sessao(estado):
    """Conserva o identificador e as mensagens em cada atualização da página."""
    estado.setdefault('sessao', str(uuid.uuid4()))
    estado.setdefault('mensagens', [])
    return estado['sessao']


# [R3.6, R5.4, R5.5] Abre uma conversa independente sem apagar o histórico persistido.
def reiniciar_sessao(estado):
    """Abre uma conversa independente sem apagar o histórico persistido."""
    estado['sessao'] = str(uuid.uuid4())
    estado['mensagens'] = []
    for chave in ('resultado_lote', 'resposta_caderno', 'busca_caderno', 'atualizacao_conhecimento', 'avaliacao_atual'):
        estado.pop(chave, None)


# [R3.6, R5.4, R5.5] Acrescenta a pergunta ao histórico visual da sessão atual.
def registrar_pergunta(estado, pergunta):
    estado['mensagens'].append(dict(role='user', texto=pergunta))


# [R3.6, R5.4, R5.5] Guarda os dados renderizáveis e exclui o objeto interno de mensagem LangChain.
def registrar_resposta(estado, resultado):
    # O objeto de mensagem LangChain pertence à persistência do núcleo.
    # A interface conserva somente os dados necessários para renderização.
    estado['mensagens'].append(dict(
        role='assistant',
        resultado={k: v for k, v in resultado.items() if k != 'history_output'},
    ))
