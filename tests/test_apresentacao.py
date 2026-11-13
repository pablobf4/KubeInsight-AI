"""Regressões de conteúdo: legibilidade não pode trocar fontes, IDs ou escopos."""
import copy
import unittest
from types import SimpleNamespace
from test_p0 import resultado_dummy
from kubeinsight.aplicacao.apresentacao import construir_visao,resumo_textual,horario_utc,intervalo_amostra_logs,resumir_metrica
from kubeinsight.academia.avaliacao import medir_trajetoria

class ApresentacaoTests(unittest.TestCase):
    def setUp(self):
        self.r=resultado_dummy()
        self.validacao=dict(status='inconclusiva',erro='nli_indisponivel')
    def visao(self):return construir_visao(self.r,self.validacao,modo='demo',escopo=dict(servico='auth',ambiente='Homolog'))
    def test_mensagem_usa_a_referencia_concreta(self):
        v=self.visao()
        pares={str(r['registro_id']):g['mensagem'] for g in v['historico'] for r in g['ocorrencias']}
        self.assertEqual(pares,{'D-1':'Senha inválida.','D-2':'E-mail não cadastrado.'})
    def test_chunks_repetidos_nao_sao_ocorrencias_novas(self):
        obs=self.r['intermediate_steps'][2][1]
        dup=copy.deepcopy(obs['evidencias'][0]);dup['conteudo_id']='outra-hash';dup['referencias'][0]['chunk_id']='outro-chunk'
        obs['evidencias'].append(dup)
        g=next(g for g in self.visao()['historico'] if g['mensagem']=='Senha inválida.')
        self.assertEqual(len(g['ocorrencias']),1);self.assertEqual(len(g['ocorrencias'][0]['chunks']),2)
    def test_generico_nao_propaga_mensagem_a_outro_id(self):
        obs=self.r['intermediate_steps'][2][1];a,b=obs['evidencias']
        a['referencias'].extend(b['referencias']);a['mensagem_erro']=None;obs['evidencias']=[a]
        pares={str(r['registro_id']):g['mensagem'] for g in self.visao()['historico'] for r in g['ocorrencias']}
        self.assertEqual(pares,{'D-1':'Senha inválida.','D-2':'E-mail não cadastrado.'})
    def test_resumo_nao_expoe_hash_ou_json(self):
        obs=self.r['intermediate_steps'][2][1];obs['evidencias'][0]['conteudo_id']='a'*64
        texto=resumo_textual(self.visao())
        self.assertNotIn('a'*64,texto);self.assertNotIn('"referencias"',texto)
        self.assertIn('Running',texto);self.assertIn('Senha inválida.',texto)
    def test_falha_nli_preserva_dados_e_avisa(self):
        v=self.visao();self.assertIn('indisponível',v['verificacao']['mensagem'])
        self.assertEqual(v['verificacao']['aprovadas'],0);self.assertTrue(v['pods'])
    def test_warning_e_http_nao_sao_trocados(self):
        gs=self.visao()['historico'];g=next(x for x in gs if x['mensagem']=='Senha inválida.')
        self.assertEqual((g['nivel'],g['status_http']),('Warning',422))
    def test_hipoteses_e_sugestoes_sem_repeticao_ou_vazios(self):
        self.validacao.update(hipoteses_nao_validadas=[{'texto':'Investigar.'}]*5+[{'texto':' '}],
            sugestoes_gerais_nao_validadas=[{'texto':'Verificar o fluxo.'}]*5)
        v=self.visao();self.assertEqual(v['hipoteses'],['Investigar.'])
        self.assertEqual(v['sugestoes'],['Verificar o fluxo.'])
    def test_limitacao_da_amostra_aparece_uma_vez(self):
        self.r['intermediate_steps'][2][1].update(contexto_limitado=True,referencias_limitadas=True)
        v=self.visao();self.assertEqual(sum('amostra limitada' in l for l in v['limitacoes']),1)
    def test_ausencia_nao_vira_zero_reinicio(self):
        p=self.r['intermediate_steps'][0][1]['pods'][0];p['reinicializacoes']=None;p['pod_ready']=None
        texto=resumo_textual(self.visao());self.assertIn('reinicializações: não informadas',texto);self.assertIn('prontidão não informada',texto)
    def test_historico_nao_comprova_problema_atual(self):
        self.assertTrue(any('não confirmam' in l for l in self.visao()['limitacoes']))
    def test_fonte_com_erro_nao_parece_consulta_vazia(self):
        self.r['intermediate_steps']=[(SimpleNamespace(tool='consultar_pods'),dict(erro='Acesso negado.',status_http=403))]
        v=self.visao();self.assertFalse(v['pods_consultados']);self.assertEqual(v['erros'][0]['mensagem'],'Acesso negado.')
    def test_recorte_bloqueado_e_corrigido_nao_deixa_pendencia(self):
        from kubeinsight.aplicacao.resumo_usuario import construir_resumo_usuario
        from kubeinsight.academia.demo import criar_ferramentas_demo
        diagnostico=criar_ferramentas_demo()[-1].invoke({'servico':'auth'})
        bloqueada=(SimpleNamespace(tool='investigar_pods',tool_input={'servico':'auth','pod':'auth'}),
                   dict(erro='Argumentos divergem do recorte confirmado.',codigo='recorte_invalido'))
        correta=(SimpleNamespace(tool='investigar_pods',tool_input={'servico':'auth','pod':''}),diagnostico)
        self.r['intermediate_steps']=[bloqueada,correta,self.r['intermediate_steps'][1]]
        antes=copy.deepcopy(self.r)
        v=self.visao()
        self.assertFalse(v['erros'])
        self.assertEqual(v['tentativas_corrigidas'],[dict(ferramenta='investigar_pods',tentativa=1,codigo='recorte_invalido')])
        self.assertFalse(construir_resumo_usuario(dict(visao=v))['incompleto'])
        self.assertTrue(v['metricas'])
        self.assertEqual(self.r,antes)
    def test_bloqueio_sem_repeticao_correta_continua_pendente(self):
        self.r['intermediate_steps']=[(SimpleNamespace(tool='investigar_pods'),
            dict(erro='Argumentos divergem do recorte confirmado.',codigo='recorte_invalido'))]
        v=self.visao()
        self.assertTrue(v['erros'])
        self.assertFalse(v['tentativas_corrigidas'])
    def test_sucesso_de_outra_ferramenta_nao_resolve_bloqueio(self):
        self.r['intermediate_steps']=[(SimpleNamespace(tool='investigar_pods'),
            dict(erro='Recorte inválido.',codigo='recorte_invalido')),self.r['intermediate_steps'][1]]
        self.assertTrue(self.visao()['erros'])
        self.assertFalse(self.visao()['tentativas_corrigidas'])
    def test_leitura_parcial_nao_resolve_recorte_bloqueado(self):
        self.r['intermediate_steps']=[
            (SimpleNamespace(tool='investigar_pods'),dict(erro='Recorte inválido.',codigo='recorte_invalido')),
            (SimpleNamespace(tool='investigar_pods'),dict(pods=[],parcial=True,
                erros=[dict(fonte='logs',mensagem='Acesso negado.')]))]
        self.assertTrue(self.visao()['erros'])
        self.assertFalse(self.visao()['tentativas_corrigidas'])
    def test_falha_real_da_fonte_permanece_explicita(self):
        self.r['intermediate_steps'].insert(0,(SimpleNamespace(tool='consultar_pods'),
            dict(erro='Acesso negado.',status_http=403)))
        self.assertTrue(self.visao()['erros'])
        self.assertFalse(self.visao()['tentativas_corrigidas'])
    def test_horario_exibe_utc_com_declaracao_da_origem(self):
        self.assertEqual(horario_utc('2026-10-23 13:41:36.903526'),'23/10/2026 13:41:36 UTC')
        self.assertEqual(horario_utc('2026-10-23T10:41:36-03:00'),'23/10/2026 13:41:36 UTC')
    def test_amostra_de_hoje_nao_parece_cobrir_o_dia_inteiro(self):
        texto=('2026-10-28T20:23:07.884858841Z [17:23:07 INF] DUMMY fim\n'
               'sem horário\n2026-10-28T20:23:07.719775504Z [17:23:07 INF] DUMMY início')
        intervalo=intervalo_amostra_logs(texto)
        self.assertIn('28/10/2026 17:23:07.719775 a 28/10/2026 17:23:07.884858',intervalo)
        self.assertIn('não comprova cobertura contínua',intervalo)
    def test_horarios_invalidos_nao_inventam_cobertura(self):
        self.assertIsNone(intervalo_amostra_logs('2026-99-28T20:23:07Z inválido\n[17:23:07 INF] sem data'))
    def test_metrica_zero_e_ausencia_sao_diferentes(self):
        texto=resumir_metrica(dict(cpu_milicores=0,memoria_mib=None,coletado_em='2026-10-29T00:12:29Z',janela='30s'))
        self.assertIn('CPU: 0 mCPU',texto);self.assertIn('Memória: não informada',texto)
        self.assertIn('29/10/2026 00:12:29 UTC',texto);self.assertIn('Janela: 30s',texto)
    def test_aviso_negado_nao_e_conclusao_proibida(self):
        r=dict(resposta='Ausência de registros não significa ausência de erros.',status='inconclusiva',trajetoria=[],validacao={'afirmacoes_com_suporte_estimado':[]})
        c=dict(ferramentas=['consultar_investigacoes'],servico='auth',ambiente='Homolog',fatos=['registros'],proibidos=['ausência de erros'])
        m=medir_trajetoria(r,c);self.assertEqual(m['conclusoes_proibidas'],0);self.assertFalse(m['argumentos_corretos'])
