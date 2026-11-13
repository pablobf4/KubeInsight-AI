"""Ferramentas de leitura do Kubernetes para o KubeInsight."""

import re
import math
from decimal import InvalidOperation
from datetime import datetime, timezone
from urllib3.exceptions import HTTPError

from kubernetes import client, config
from kubernetes.client.exceptions import ApiException
from kubernetes.utils.quantity import parse_quantity
from langchain_core.tools import tool


# [R2.4, R4.2] Normaliza e valida o valor usado na label app.
def normalizar_servico(servico: str) -> str:
    """Normaliza e valida o valor usado na label app."""
    valor = servico.strip().strip("'\"").strip()

    if not valor:
        return ""

    padrao = r"[A-Za-z0-9](?:[-A-Za-z0-9_.]{0,61}[A-Za-z0-9])?"

    if not re.fullmatch(padrao, valor):
        raise ValueError("Nome de serviço inválido.")

    return valor


# [R2.4, R4.2] Converte uma quantidade Kubernetes, preservando ausências.
def converter_quantidade(valor, divisor=1, multiplicador=1):
    """Converte uma quantidade Kubernetes, preservando ausências."""
    if valor is None:
        return None

    try:
        n=float(parse_quantity(valor) * multiplicador / divisor)
        return round(n,6) if math.isfinite(n) and n>=0 else None
    except (ValueError,TypeError,InvalidOperation,OverflowError):
        return None


# [R2.4, R4.2] Configura o cliente e retorna ferramentas de leitura.
def criar_ferramentas_kubernetes(
    contexto: str = "",
    namespace: str = "default",
    timeout: int = 30,
):
    """Configura o cliente e retorna ferramentas de leitura."""
    if not contexto or not namespace:raise ValueError('Contexto e namespace explícitos são obrigatórios.')
    configuracao = client.Configuration()
    configuracao.retries = 0

    config.load_kube_config(
        context=contexto,
        client_configuration=configuracao,
    )

    cliente_api = client.ApiClient(configuracao)
    api_pods = client.CoreV1Api(cliente_api)
    api_metricas = client.CustomObjectsApi(cliente_api)

    # [R2.4, R4.2] Consulta estado, prontidão e reinicializações dos pods.
    @tool
    def consultar_pods(servico: str = "") -> dict:
        """Consulta estado, prontidão e reinicializações dos pods.

        Informe o valor da label app, como auth ou pesquisa-preco.
        Deixe vazio para consultar todos os pods do namespace configurado.
        Não confirma o funcionamento completo da aplicação.
        """
        try:
            servico = normalizar_servico(servico)

            resposta = api_pods.list_namespaced_pod(
                namespace=namespace,
                label_selector=f"app={servico}" if servico else "",
                _request_timeout=timeout,
            )
        except ValueError as erro:
            return {"erro": str(erro)}
        except (HTTPError, OSError, TimeoutError) as erro:
            return {"erro": "Falha de conexão com Kubernetes.", "tipo_erro": type(erro).__name__}
        except ApiException as erro:
            return {
                "erro": "Não foi possível consultar os pods.",
                "status_http": erro.status,
            }

        pods = []

        for pod in resposta.items:
            if pod.metadata is None:continue
            status=pod.status
            containers = (status.container_statuses or []) if status else []

            pods.append(
                {
                    "servico": (pod.metadata.labels or {}).get("app"),
                    "pod": pod.metadata.name,
                    "fase": status.phase if status else None,
                    "status_ausente": status is None,
                    "pod_ready": next((c.status == "True" for c in ((status.conditions or []) if status else []) if c.type == "Ready"), None),
                    "em_terminacao": pod.metadata.deletion_timestamp is not None,
                    "containers_prontos": sum(
                        1 for item in containers if item.ready
                    ) if status and status.container_statuses is not None else None,
                    "total_containers": len(pod.spec.containers or []) if pod.spec else None,
                    "reinicializacoes": sum(
                        item.restart_count or 0 for item in containers
                    ),
                }
            )

        return {
            "consultado_em_utc": datetime.now(timezone.utc).isoformat(),
            "contexto": contexto,
            "namespace": namespace,
            "filtro_servico": servico or "todos",
            "quantidade": len(pods),
            "pods": pods,
        }

    # [R2.4, R4.2] Consulta CPU e memória recentes dos containers dos pods.
    @tool
    def consultar_metricas(servico: str = "") -> dict:
        """Consulta CPU e memória recentes dos containers dos pods.

        Informe o valor da label app ou deixe vazio para todos.
        Retorna CPU em milicores e memória em MiB.
        Não fornece histórico nem latência da aplicação.
        """
        try:
            servico = normalizar_servico(servico)

            resposta = api_metricas.list_namespaced_custom_object(
                group="metrics.k8s.io",
                version="v1beta1",
                namespace=namespace,
                plural="pods",
                label_selector=f"app={servico}" if servico else "",
                _request_timeout=timeout,
            )
        except ValueError as erro:
            return {"erro": str(erro)}
        except (HTTPError, OSError, TimeoutError) as erro:
            return {"erro": "Falha de conexão com Kubernetes.", "tipo_erro": type(erro).__name__}
        except ApiException as erro:
            return {
                "erro": "Não foi possível consultar as métricas.",
                "status_http": erro.status,
            }

        pods = []

        for pod in resposta.get("items", []):
            containers = []

            for container in pod.get("containers", []):
                uso = container.get("usage", {})
                cpu = uso.get("cpu")
                memoria = uso.get("memory")

                containers.append(
                    {
                        "nome": container.get("name"),
                        "cpu_original": cpu,
                        "cpu_milicores": converter_quantidade(
                            cpu, multiplicador=1000
                        ),
                        "memoria_original": memoria,
                        "unidades_invalidas": [nome for nome,valor in [('cpu',cpu),('memory',memoria)] if valor is not None and converter_quantidade(valor) is None],
                        "memoria_mib": converter_quantidade(
                            memoria, divisor=1024 ** 2
                        ),
                    }
                )

            pods.append(
                {
                    "pod": pod.get('metadata',{}).get('name'),
                    "coletado_em": pod.get("timestamp"),
                    "janela": pod.get("window"),
                    "idade_segundos": idade_amostra(pod.get('timestamp')),
                    "amostra_antiga": (idade_amostra(pod.get('timestamp')) or 0)>300,
                    "containers": containers,
                }
            )

        return {
            "consultado_em_utc": datetime.now(timezone.utc).isoformat(),
            "contexto": contexto,
            "namespace": namespace,
            "filtro_servico": servico or "todos",
            "quantidade": len(pods),
            "pods": pods,
        }

    from kubeinsight.ferramentas.diagnostico import criar_ferramenta_diagnostico
    return [consultar_pods, consultar_metricas,criar_ferramenta_diagnostico(api_pods,contexto,namespace,timeout=min(timeout,10))]

# [R2.4, R4.2] Idade UTC; ausência ou data inválida não comprova atualidade.
def idade_amostra(timestamp):
    """Idade UTC; ausência ou data inválida não comprova atualidade."""
    if not timestamp:return None
    try:
        data=datetime.fromisoformat(timestamp.replace('Z','+00:00'))
        if data.tzinfo is None:return None
        return round((datetime.now(timezone.utc)-data).total_seconds(),3)
    except (ValueError,TypeError):return None
