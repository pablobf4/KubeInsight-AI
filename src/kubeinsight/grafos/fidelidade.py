"""Política determinística aplicada ao contrato de saída, sem depender de um provedor."""

FONTES = {"pods": "consultar_pods", "metricas": "consultar_metricas",
          "historico": "buscar_erros_historicos", "investigacoes": "consultar_investigacoes",
          "diagnostico": "investigar_pods"}


def conferir_escopo(pedido, saida):
    falhas = []
    for campo in ("servico", "ambiente", "aplicacao", "pod", "inicio_utc", "fim_utc"):
        if pedido.get(campo, "") != saida["escopo"].get(campo, ""):
            falhas.append("escopo:" + campo)
    for passo in saida["trajetoria"]:
        nome = passo["ferramenta"]
        campos = ["aplicacao", "ambiente"] if nome == "buscar_erros_historicos" else ["servico"]
        if nome == "investigar_pods":
            campos.append("pod")
        if nome in ("investigar_pods", "buscar_erros_historicos", "consultar_investigacoes"):
            campos.extend(["inicio_utc", "fim_utc"])
        for campo in campos:
            if passo["argumentos"].get(campo, "") != pedido.get(campo, ""):
                falhas.append("argumento:" + campo)
    return sorted(set(falhas))


def conferir_cobertura(pedido, saida):
    esperadas = {FONTES[i] for i in pedido["intencoes"]}
    executadas = {t["ferramenta"] for t in saida["trajetoria"]}
    completas = {t["ferramenta"] for t in saida["trajetoria"] if t["status"] == "ok"}
    exibidas = set(saida["fontes"])
    falhas = ["extra:" + n for n in (executadas | exibidas) - esperadas]
    falhas += ["omitida:" + n for n in esperadas - (exibidas & completas)]
    return sorted(falhas)


def decidir(falhas):
    if any(not f.startswith("omitida:") for f in falhas):
        return "bloquear"
    return "parcial" if falhas else "liberar"
