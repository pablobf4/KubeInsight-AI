"""Falhas antigas continuam detectáveis após muitas linhas informativas."""
import time
import unittest
from datetime import datetime,timezone
from unittest.mock import patch

from urllib3.exceptions import ReadTimeoutError

from kubeinsight.ferramentas.diagnostico import periodo_logs,periodo_logs_hoje
from kubeinsight.ferramentas.leitura_logs import ler_logs,BYTES_LINHA
from kubeinsight.dominio.sinais_logs import sinais_do_pod
from kubeinsight.aplicacao.resumo_usuario import construir_resumo_usuario


class Fluxo:
    def __init__(self,blocos):
        self.blocos=blocos
        self.fechado=False
        self.liberado=False
    def stream(self,**kwargs):
        for bloco in self.blocos:
            if isinstance(bloco,Exception):raise bloco
            yield bloco
    def close(self):self.fechado=True
    def release_conn(self):self.liberado=True


class VarreduraLogsTests(unittest.TestCase):
    def setUp(self):
        self.periodo=periodo_logs_hoje(datetime(2026,10,30,18,tzinfo=timezone.utc))
    def ler(self,fonte,**kwargs):
        args=dict(limite_bytes=2*1024*1024,prazo=time.monotonic()+10,
                  linhas_amostra=100,bytes_amostra=8192)
        args.update(kwargs)
        return ler_logs(fonte,self.periodo,**args)
    def test_erro_da_api_nao_desaparece_antes_de_mil_linhas_info(self):
        erro='2026-10-30T17:44:30.469957605Z [14:44:30 ERR] Erro na API. StatusCode: 502'
        excecao='2026-10-30T17:44:30.469966540Z LicitaSoft.Exceptions.ExternalServiceException: O serviço PNCP está temporariamente indisponível.'
        texto='\n'.join([erro,excecao]+[
            f'2026-10-30T17:50:00Z [14:50:00 INF] Executed DbCommand {i}' for i in range(1500)])
        log=self.ler(texto)
        self.assertEqual(log['linhas_no_periodo'],1502)
        self.assertEqual(log['analise_sinais']['linhas_com_marcador'],2)
        self.assertIn('StatusCode: 502',log['texto'])
        self.assertTrue(log['varredura']['concluida'])
        self.assertLessEqual(len(log['texto'].encode()),8192)
        log.update(container='api',anterior=False,status='ok')
        pod=dict(logs=[log],fase='Running',pod_ready=True,reinicializacoes=0)
        resumo=construir_resumo_usuario(dict(visao=dict(escopo={'servico':'api'},pods=[pod],
            pods_consultados=True,diagnosticos=[dict(pods=[pod],janela_logs=self.periodo)],
            verificacao={'status':'validada'})))
        self.assertEqual(resumo['situacao'],'Encontrei mensagens de erro nos registros')
        self.assertTrue(any('PNCP' in a['descricao'] for a in resumo['achados']))
        self.assertTrue(any('HTTP 502' in a['descricao'] for a in resumo['achados']))
    def test_varredura_sem_sinais_mostra_linhas_recentes(self):
        texto='\n'.join(f'2026-10-30T17:00:00Z [14:00:00 INF] leitura {i}' for i in range(200))
        log=self.ler(texto,linhas_amostra=5)
        self.assertEqual(log['linhas_no_periodo'],200)
        self.assertEqual(log['linhas_amostra'],5)
        self.assertIn('leitura 199',log['texto'])
        self.assertNotIn('leitura 0\n',log['texto'])
    def test_contagem_de_sinais_usa_varredura_e_nao_so_trecho_exibido(self):
        log=self.ler('\n'.join('[14:00:00 ERR] Falha '+str(i) for i in range(35)))
        log.update(container='api',anterior=False,status='ok')
        analise=sinais_do_pod({'logs':[log]})[0]
        self.assertEqual(analise['linhas_com_marcador'],35)
        self.assertEqual(len(analise['sinais']),20)
        self.assertTrue(analise['limitado'])
        self.assertEqual(analise['origem_linhas'],'leitura')
    def test_limite_de_bytes_fecha_resposta_e_marca_leitura_parcial(self):
        linha=b'2026-10-30T17:00:00Z ERROR teste\n'
        fluxo=Fluxo([linha*10])
        log=self.ler(fluxo,limite_bytes=len(linha)*2+5)
        self.assertEqual(log['linhas_no_periodo'],2)
        self.assertFalse(log['varredura']['concluida'])
        self.assertEqual(log['varredura']['motivo_limite'],'bytes')
        self.assertTrue(fluxo.fechado and fluxo.liberado)
    def test_falha_no_meio_do_fluxo_preserva_evidencia_e_fecha_conexao(self):
        fluxo=Fluxo([b'2026-10-30T17:00:00Z ERROR teste\n',ReadTimeoutError(None,None,'teste')])
        log=self.ler(fluxo)
        self.assertEqual(log['analise_sinais']['linhas_com_marcador'],1)
        self.assertFalse(log['varredura']['concluida'])
        self.assertEqual(log['varredura']['motivo_limite'],'falha_leitura')
        self.assertTrue(fluxo.fechado and fluxo.liberado)
    def test_utf8_e_timestamp_podem_ser_divididos_entre_blocos(self):
        texto='2026-10-30T17:00:00Z [14:00:00 ERR] Falha na operação\n'.encode()
        fluxo=Fluxo([texto[i:i+1] for i in range(len(texto))])
        log=self.ler(fluxo)
        self.assertIn('operação',log['texto'])
        self.assertTrue(log['varredura']['concluida'])
        self.assertEqual(log['analise_sinais']['linhas_com_marcador'],1)
    def test_intervalo_filtra_antes_de_classificar_erros(self):
        self.periodo=periodo_logs('2026-10-30T03:00:00Z','2026-10-30T17:00:00Z',
                                 datetime(2026,10,30,18,tzinfo=timezone.utc))
        log=self.ler('2026-10-30T02:59:59Z ERROR antes\n2026-10-30T17:00:01Z ERROR depois\n'
                     '2026-10-30T17:00:00Z INFO dentro\nERROR sem horário')
        self.assertEqual(log['analise_sinais']['linhas_com_marcador'],0)
        self.assertEqual(log['linhas_fora_periodo'],2)
        self.assertEqual(log['linhas_sem_timestamp'],1)
        self.assertEqual(log['linhas_no_periodo'],1)
    def test_segredos_nao_sao_preservados_nos_sinais_ou_contexto(self):
        log=self.ler('INFO contato teste@exemplo.com\nERROR Bearer segredo api_key=privado')
        self.assertNotIn('segredo',str(log))
        self.assertNotIn('privado',str(log))
        self.assertNotIn('teste@exemplo.com',str(log))
    def test_linha_enorme_nao_acumula_memoria_ou_cria_cobertura_completa(self):
        fluxo=Fluxo([b'ERROR '+b'x'*(BYTES_LINHA+1),b'x'*100,b'\nINFO fim\n'])
        log=self.ler(fluxo)
        self.assertEqual(log['linhas_recebidas'],2)
        self.assertEqual(log['analise_sinais']['linhas_com_marcador'],1)
        self.assertFalse(log['varredura']['concluida'])
        self.assertEqual(log['varredura']['linhas_truncadas'],1)
    def test_prazo_encerra_leitura_e_fecha_conexao(self):
        fluxo=Fluxo([b'ERROR exemplo\n'])
        log=self.ler(fluxo,prazo=time.monotonic()-1)
        self.assertEqual(log['varredura']['motivo_limite'],'tempo')
        self.assertFalse(log['varredura']['concluida'])
        self.assertTrue(fluxo.fechado and fluxo.liberado)
