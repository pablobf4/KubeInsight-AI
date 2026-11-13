"""Sinais são linhas literais na amostra, sem declarar causa ou zero erros."""
import unittest
from kubeinsight.dominio.sinais_logs import identificar_sinais,sinais_do_pod
from kubeinsight.aplicacao.apresentacao import resumir_diagnostico

class SinaisLogsTests(unittest.TestCase):
    def test_serilog_com_relogio_e_timestamp_kubernetes(self):
        linhas=['2026-10-30T17:44:30.469957605Z [14:44:30 ERR] Erro na API. StatusCode: 502',
                '2026-10-30T17:44:30.470950497Z [14:44:30 ERR] HTTP GET /api/exemplo responded 502',
                '[14:44:30.123 FTL] Falha', '[14:44:30 INF] Texto menciona error e Exception: exemplo',
                '2026-10-30T17:44:30Z [14:44:30 INF] ErrorCount: 0']
        r=identificar_sinais('\n'.join(linhas))
        self.assertEqual(r['linhas_com_marcador'],3)
        self.assertEqual([s['linha'] for s in r['sinais']],[1,2,3])
    def test_dotnet_com_timestamp_e_cor_ansi(self):
        texto='2026-10-28T20:23:07.123Z \x1b[31mfail: Dummy.Worker[0]\x1b[0m\n   at Dummy.Executar()'
        r=identificar_sinais(texto);self.assertEqual(r['linhas_com_marcador'],1)
        self.assertEqual(r['sinais'][0]['linha'],1);self.assertEqual(r['sinais'][0]['texto'],texto.splitlines()[0])
    def test_json_nivel_error_e_critico(self):
        r=identificar_sinais('{"Level":"Error","Message":"DUMMY"}\n{"severity":"critical"}')
        self.assertEqual(r['linhas_com_marcador'],2)
    def test_mencao_em_info_e_contagem_zero_nao_sao_erro(self):
        texto='INFO No errors found\n[INFO] ErrorCount: 0\n{"level":"info","message":"level=error"}\n0 errors\nErrorCount: 0'
        self.assertEqual(identificar_sinais(texto)['linhas_com_marcador'],0)
    def test_excecao_declarada_e_unhandled(self):
        texto='System.Net.Http.HttpRequestException: DUMMY\nUnhandled exception. DUMMY\nException: DUMMY'
        self.assertEqual(identificar_sinais(texto)['linhas_com_marcador'],3)
    def test_limite_indica_corte_sem_contar_incidentes(self):
        r=identificar_sinais('\n'.join(['ERROR DUMMY']*21))
        self.assertEqual(r['linhas_com_marcador'],21);self.assertEqual(len(r['sinais']),20);self.assertTrue(r['limitado'])
    def test_container_e_instancia_nao_sao_misturados(self):
        p={'logs':[dict(container='a',anterior=False,status='ok',texto='INFO DUMMY'),
            dict(container='b',anterior=True,status='ok',texto='ERROR DUMMY')],
            'pod_ready':True,'fase':'Running','reinicializacoes':1,'eventos_status':'ok'}
        r=sinais_do_pod(p);self.assertEqual(r[1]['container'],'b');self.assertTrue(r[1]['anterior'])
        resumo=resumir_diagnostico(dict(pods=[p]))
        self.assertIn('0 nos logs atuais e 1 nos anteriores',resumo)
    def test_negativa_fica_restrita_a_amostra_e_formatos(self):
        p=dict(logs=[dict(container='a',anterior=False,status='ok',texto='INFO DUMMY')],pod_ready=True,fase='Running',reinicializacoes=0,eventos_status='ok')
        resumo=resumir_diagnostico(dict(pods=[p]))
        self.assertIn('Isso não garante ausência de erros',resumo)
        self.assertNotIn('serviço sem erros',resumo)
    def test_coleta_parcial_nao_publica_negativa_global(self):
        p=dict(logs=[dict(container='a',anterior=False,status='ok',texto='INFO DUMMY')],pod_ready=True,fase='Running',reinicializacoes=0,eventos_status='ok')
        self.assertNotIn('Não identifiquei marcadores',resumir_diagnostico(dict(pods=[p],parcial=True)))
