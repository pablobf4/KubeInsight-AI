"""Avaliação executável pelo aplicativo, sem kernels Jupyter."""
import json
import uuid
from datetime import datetime, timezone

from kubeinsight.academia.avaliacao import medir_trajetoria, avaliar_nli
from kubeinsight.aplicacao.fabrica import criar_conversa
from kubeinsight.infraestrutura.configuracao import Configuracao


# [R5.1, R5.6] Executa cada caso versionado em sessão independente e agrega acertos de ferramentas e argumentos.
def executar_avaliacao(raiz):
    dataset = json.loads((raiz / 'evaluation/trajetorias_v1.json').read_text(encoding='utf-8'))
    config = Configuracao(raiz=raiz, modo='demo')
    bot = criar_conversa(config, usar_nli=False)
    execucao = uuid.uuid4().hex
    linhas = []
    for caso in dataset['casos']:
        resultado = bot.invoke(caso['pergunta'], sessao=f'avaliacao-app:{execucao}:{caso["id"]}')
        linhas.append(dict(id=caso['id'], **medir_trajetoria(resultado, caso),
                           trajetoria=resultado.get('trajetoria', [])))
    return dict(camada='offline; modelo e ferramentas DUMMY; NLI desligado',
                executado_em_utc=datetime.now(timezone.utc).isoformat(), dataset=dataset['versao'],
                n=len(linhas), ferramentas_corretas=sum(l['ferramentas_corretas'] for l in linhas),
                argumentos_corretos=sum(l['argumentos_corretos'] for l in linhas),
                conclusoes_proibidas=sum(l['conclusoes_proibidas'] for l in linhas), casos=linhas)


# [R5.1, R5.6] Carrega apenas o NLI em cache e avalia os splits sem ajustar limiares no teste.
def executar_avaliacao_nli(config):
    from kubeinsight.validacao.analise import VerificadorNLI
    dataset = json.loads((config.raiz / 'evaluation/nli_v1.json').read_text(encoding='utf-8'))
    verificador = VerificadorNLI(revision=config.revision_nli, local_files_only=True)
    return avaliar_nli(verificador, dataset)
