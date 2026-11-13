"""Avalia cada consulta e publica feedback/dataset em segundo plano, sem novas chamadas de LLM."""
import json
import logging
import os
import threading
import uuid
from concurrent.futures import ThreadPoolExecutor, wait
from datetime import datetime, timezone
from functools import lru_cache
from pathlib import Path

from langchain_core.tracers.langchain import get_client as cliente_traces
from langsmith import Client
from langsmith.utils import LangSmithConflictError, LangSmithNotFoundError

from kubeinsight.academia.online import VERSAO, avaliar_consulta
from kubeinsight.recuperacao.proveniencia import sanitizar

logger = logging.getLogger(__name__)


def _salvar(caminho, relatorio):
    caminho.parent.mkdir(parents=True, exist_ok=True)
    temporario = caminho.with_suffix('.tmp')
    temporario.write_text(json.dumps(relatorio, ensure_ascii=False, indent=2, allow_nan=False), encoding='utf-8')
    os.replace(temporario, caminho)


class PublicadorAvaliacoes:
    """Fila limitada; falhas de publicação não interrompem o chat e ficam no relatório local."""
    def __init__(self, cliente=None, limite=32):
        self.cliente = cliente
        self.executor = ThreadPoolExecutor(max_workers=1, thread_name_prefix='kubeinsight-avaliacao')
        self.vagas = threading.BoundedSemaphore(limite)
        self.lock = threading.Lock()
        self.futuros = set()
        self.datasets = {}
        self.projetos = {}

    def enfileirar(self, caminho, relatorio, entradas):
        if not self.vagas.acquire(blocking=False):
            relatorio['status_envio'] = 'fila_cheia'
            _salvar(caminho, relatorio)
            return
        try:
            futuro = self.executor.submit(self._executar, caminho, relatorio.copy(), entradas)
        except Exception:
            self.vagas.release()
            raise
        with self.lock:
            self.futuros.add(futuro)
        futuro.add_done_callback(self._concluir)

    def _concluir(self, futuro):
        with self.lock:
            self.futuros.discard(futuro)
        self.vagas.release()

    def aguardar(self, timeout=30):
        """Aguarda publicações pendentes para encerramento/verificação; não é usado no chat."""
        with self.lock:
            futuros = list(self.futuros)
        return not wait(futuros, timeout=timeout).not_done

    def fechar(self):
        self.executor.shutdown(wait=True)

    def _dataset(self, cliente, nome, projeto, modo):
        if nome not in self.datasets:
            try:
                dataset = cliente.read_dataset(dataset_name=nome)
            except LangSmithNotFoundError:
                try:
                    dataset = cliente.create_dataset(dataset_name=nome,
                        description='Perguntas observadas no aplicativo, vinculadas aos traces. Sem respostas de referência; revisão humana pendente.',
                        metadata=dict(projeto_origem=projeto, modo=modo, referencia_revisada=False, avaliador=VERSAO))
                except LangSmithConflictError:
                    dataset = cliente.read_dataset(dataset_name=nome)
            self.datasets[nome] = dataset
        return self.datasets[nome]

    def _executar(self, caminho, relatorio, entradas):
        try:
            self._publicar(relatorio, entradas)
            relatorio['status_envio'] = 'enviado'
        except Exception as erro:
            relatorio['status_envio'] = 'erro'
            relatorio['tipo_erro'] = type(erro).__name__
            logger.warning('Falha ao publicar avaliação %s (%s).', relatorio['trace_id'], type(erro).__name__)
        finally:
            relatorio['atualizado_em_utc'] = datetime.now(timezone.utc).isoformat()
            try:
                _salvar(caminho, relatorio)
            except Exception as erro:
                logger.warning('Falha ao salvar avaliação %s (%s).', relatorio['trace_id'], type(erro).__name__)

    def _publicar(self, relatorio, entradas):
        # Garante que o trace encerrado saiu do buffer antes de vincular feedback e exemplo.
        cliente_traces().flush(timeout=10)
        if self.cliente is None:
            self.cliente = Client(timeout_ms=10000, auto_batch_tracing=False)
        cliente = self.cliente
        nome = relatorio['projeto']
        if nome not in self.projetos:
            self.projetos[nome] = cliente.read_project(project_name=nome)
        projeto = self.projetos[nome]
        dataset = self._dataset(cliente, relatorio['dataset'], nome, relatorio['modo'])
        relatorio['dataset_url'] = dataset.url
        relatorio['projeto_url'] = projeto.url
        identificador = uuid.UUID(relatorio['trace_id'])
        try:
            cliente.create_example(dataset_id=dataset.id, example_id=uuid.uuid5(identificador, 'exemplo-' + VERSAO),
                inputs=entradas, reference_outputs=None, source_run_id=identificador, use_source_run_io=False,
                metadata=dict(modo=relatorio['modo'], status_observado=relatorio['status_consulta'],
                              session_id=relatorio['session_id'], referencia_revisada=False,
                              origem='uso_da_aplicacao', avaliador=VERSAO), split='revisao_pendente')
        except LangSmithConflictError:
            pass  # Reenvio do mesmo trace não duplica o exemplo.
        relatorio['exemplo_enviado'] = True
        relatorio['feedbacks_enviados'] = []
        for chave, metrica in relatorio['metricas'].items():
            if metrica['score'] is None:
                continue
            try:
                cliente.create_feedback(run_id=identificador, trace_id=identificador,
                    session_id=projeto.id,
                    key=chave, score=metrica['score'], feedback_id=uuid.uuid5(identificador, VERSAO + chave),
                    comment=f"{metrica['descricao']} n={metrica['n']}; denominador={metrica['denominador']}.",
                    source_info=dict(avaliador=VERSAO, sem_gabarito=True),
                    stop_after_attempt=2, extend_trace_retention=False)
            except LangSmithConflictError:
                pass
            relatorio['feedbacks_enviados'].append(chave)


@lru_cache(maxsize=1)
def obter_publicador():
    return PublicadorAvaliacoes()


def registrar_avaliacao(config, pergunta, resultado, trace_id, session_id, iniciado_em):
    """Calcula métricas locais imediatamente; rede roda na fila do publicador."""
    try:
        relatorio = dict(versao=VERSAO, trace_id=str(trace_id), session_id=session_id,
            iniciado_em_utc=iniciado_em.isoformat(), modo=config.modo, projeto=config.langsmith_project,
            dataset=f'{config.langsmith_dataset}-{config.modo}', status_consulta=resultado.get('status'),
            status_envio='pendente', metricas=avaliar_consulta(resultado),
            limite='Métricas de fluxo, citações e NLI experimental; não certificam correção semântica da resposta.')
        caminho = config.raiz / 'data' / 'avaliacoes' / f'{trace_id}.json'
        _salvar(caminho, relatorio)
        entradas = json.loads(sanitizar(json.dumps(dict(pergunta=pergunta,
            escopo_resolvido=resultado.get('escopo') or {}), ensure_ascii=False)))
        obter_publicador().enfileirar(caminho, relatorio, entradas)
        return relatorio
    except Exception as erro:
        logger.warning('Falha na avaliação local %s (%s).', trace_id, type(erro).__name__)
        return dict(trace_id=str(trace_id), status_envio='erro_local', tipo_erro=type(erro).__name__)


def ler_avaliacao(raiz, trace_id):
    """Lê o estado atualizado da publicação a partir de um UUID de trace."""
    caminho = Path(raiz) / 'data' / 'avaliacoes' / f'{uuid.UUID(str(trace_id))}.json'
    return json.loads(caminho.read_text(encoding='utf-8'))
