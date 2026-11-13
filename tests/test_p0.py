"""Regressões offline; todo NLI/LLM deste arquivo é simulado explicitamente."""
import copy
import json
import math
import tempfile
import unittest
from pathlib import Path
from types import SimpleNamespace
from pydantic import ValidationError
from langchain_core.documents import Document
from kubeinsight.validacao.analise import construir_catalogo,validar_analise,executar_analise,VerificadorNLI,_selo,completar_cobertura
from kubeinsight.dominio.contratos import AnaliseEstruturada
from kubeinsight.academia.demo import criar_ferramentas_demo
from kubeinsight.recuperacao.evidencias import extrair_mensagem_erro,recuperar_evidencias,validar_citacoes

class NLISimulado:
    nome='SIMULADO';revision='SIMULADO'
    def __init__(self,saida=None,erro=None):self.saida=saida or dict(entailment=.99,neutral=.009,contradiction=.001);self.chamadas=0;self.erro=erro
    def avaliar(self,p,h):
        self.chamadas+=1
        if self.erro:raise self.erro
        return self.saida

def resultado_dummy():
    return dict(run_id='dummy-regressao',input='Consulte pods e erros do auth em Homolog',intermediate_steps=[
        (SimpleNamespace(tool=f.name),f.invoke(dict(servico='auth') if f.name!='buscar_erros_historicos' else dict(pergunta='login',aplicacao='Dummy.Auth',ambiente='Homolog')))
        for f in criar_ferramentas_demo()])

class ProvenienciaTests(unittest.TestCase):
    def setUp(self):
        self.resultado=resultado_dummy();self.fontes,_=construir_catalogo(self.resultado)
        self.f=next(f for f in self.fontes.values() if 'mensagem' in f['campos'])
        self.a={'afirmacoes':[dict(fonte_id=self.f['fonte_id'],campo_id='mensagem')],'hipoteses':[],'sugestoes':[]}
    def validar(self,a=None,nli=None):return validar_analise(a or self.a,self.fontes,nli or NLISimulado())
    def test_suporte_simulado(self):self.assertEqual(len(self.validar()['afirmacoes_com_suporte_estimado']),1)
    def test_selecao_incompleta_recebe_campos_das_fontes_disponiveis(self):
        proposta,diag=completar_cobertura(dict(afirmacoes=[],hipoteses=[],sugestoes=[]),self.fontes)
        r=validar_analise(proposta,self.fontes,NLISimulado())
        self.assertEqual({a['escopo'] for a in r['afirmacoes_com_suporte_estimado']},{'atual','historico','investigacao'})
        self.assertTrue(diag['completadas']);self.assertEqual(diag['omitidas_por_limite'],0)
    def test_fonte_inventada_antes_nli(self):
        self.a['afirmacoes'][0]['fonte_id']='inventado';n=NLISimulado();r=self.validar(nli=n)
        self.assertEqual(n.chamadas,0);self.assertEqual(r['afirmacoes_bloqueadas'][0]['motivo'],'fonte_inexistente')
    def test_hash_nao_e_registro(self):
        self.a['afirmacoes'][0]['campo_id']='conteudo_id';n=NLISimulado();r=self.validar(nli=n)
        self.assertEqual(n.chamadas,0);self.assertEqual(r['afirmacoes_bloqueadas'][0]['motivo'],'campo_inexistente')
    def test_ids_livres_rejeitados(self):
        for campo,valor in [('registro_id','123570'),('texto','Senha válida no registro 123570.'),('trecho_literal','fase: "Running".'),('escopo','atual')]:
            with self.subTest(campo=campo),self.assertRaises(ValidationError):
                a=copy.deepcopy(self.a);a['afirmacoes'][0][campo]=valor;AnaliseEstruturada.model_validate(a)
    def test_cabecalho_nao_citavel(self):
        self.a['afirmacoes'][0]['campo_id']='aviso';self.assertEqual(self.validar()['afirmacoes_bloqueadas'][0]['motivo'],'campo_inexistente')
    def test_troca_conteudo_detectada(self):
        self.fontes[self.f['fonte_id']]['dados']['referencia']['registro_id']='outro'
        n=NLISimulado();self.assertEqual(self.validar(nli=n)['afirmacoes_bloqueadas'][0]['motivo'],'fonte_alterada');self.assertEqual(n.chamadas,0)
    def test_mensagens_separadas(self):
        fs=[f for f in self.fontes.values() if 'mensagem' in f['campos']]
        self.assertEqual({f['dados']['referencia']['registro_id']:f['campos']['mensagem']['trecho_literal'] for f in fs},{'D-1':'Senha inválida.','D-2':'E-mail não cadastrado.'})
    def test_warning_422_diferente_error_500(self):
        fs=[f for f in self.fontes.values() if 'status_http' in f['campos']]
        self.assertEqual([(f['campos']['status_http']['valor_json'],f['campos']['nivel']['valor_json']) for f in fs],[('422','"Warning"'),('500','"Error"')])
    def test_premissa_sem_hash_e_aviso(self):
        for f in self.fontes.values():
            for c in f['campos'].values():self.assertNotIn(f['fonte_id'],c['premissa']);self.assertNotIn('não descreve o estado atual',c['premissa'])
    def test_saude_nao_e_campo(self):
        self.a['afirmacoes'][0]['campo_id']='saude_total';self.assertFalse(self.validar()['afirmacoes_com_suporte_estimado'])
    def test_nli_neutro(self):self.assertEqual(self.validar(nli=NLISimulado(dict(entailment=.01,neutral=.98,contradiction=.01)))['afirmacoes_bloqueadas'][0]['motivo'],'nli_neutral')
    def test_nli_contradicao(self):self.assertEqual(self.validar(nli=NLISimulado(dict(entailment=.01,neutral=.01,contradiction=.98)))['afirmacoes_bloqueadas'][0]['motivo'],'nli_contradiction')
    def test_nli_indisponivel(self):self.assertEqual(validar_analise(self.a,self.fontes,None)['afirmacoes_bloqueadas'][0]['motivo'],'nli_indisponivel')
    def test_nli_falha(self):self.assertEqual(self.validar(nli=NLISimulado(erro=TimeoutError()))['afirmacoes_bloqueadas'][0]['motivo'],'falha_nli')
    def test_nli_invalido(self):
        for v in [float('nan'),float('inf'),-.1,True]:
            with self.subTest(v=v):self.assertEqual(self.validar(nli=NLISimulado(dict(entailment=v,neutral=0.,contradiction=0.)))['afirmacoes_bloqueadas'][0]['motivo'],'escore_invalido')
    def test_nli_soma_invalida(self):self.assertEqual(self.validar(nli=NLISimulado(dict(entailment=.99,neutral=.9,contradiction=.01)))['afirmacoes_bloqueadas'][0]['motivo'],'escore_invalido')
    def test_nli_contexto_excessivo(self):self.assertEqual(self.validar(nli=NLISimulado({'erro':'contexto_excessivo'}))['afirmacoes_bloqueadas'][0]['motivo'],'contexto_excessivo')
    def test_hipotese_sugestao_livre_rejeitada(self):
        for campo in ['hipoteses','sugestoes']:
            with self.subTest(campo=campo),self.assertRaises(ValidationError):
                a=copy.deepcopy(self.a);a[campo]=['Monitorar garante saúde.'];AnaliseEstruturada.model_validate(a)
    def test_conflito_mesma_entidade_bloqueia_ambos(self):
        outro=copy.deepcopy(self.f);outro['fonte_id']='outra';outro['campos']['mensagem']['valor_json']='"mensagem conflitante"';outro['integridade']=_selo(outro)
        self.fontes['outra']=outro;self.a['afirmacoes'].append(dict(fonte_id='outra',campo_id='mensagem'))
        self.assertEqual([x['motivo'] for x in self.validar()['afirmacoes_bloqueadas']],['incoerencia_mesma_entidade']*2)
    def test_ocorrencias_distintas_nao_conflitam(self):
        self.a['afirmacoes']=[dict(fonte_id=f['fonte_id'],campo_id='mensagem') for f in self.fontes.values() if 'mensagem' in f['campos']]
        self.assertEqual(len(self.validar()['afirmacoes_com_suporte_estimado']),2)
    def test_sem_fonte_nao_e_sucesso(self):self.assertEqual(executar_analise({},None,NLISimulado())['erro'],'sem_evidencia')
    def test_sem_nli_nao_chama_gerador(self):self.assertEqual(executar_analise(self.resultado,object(),None)['erro'],'nli_indisponivel')
    def test_catalogo_excessivo(self):self.assertEqual(executar_analise(self.resultado,object(),NLISimulado(),max_caracteres_catalogo=1)['erro'],'catalogo_excessivo')
    def test_recusa_interrupcao_schema_timeout(self):
        class Modelo:
            def __init__(self,retorno):self.retorno=retorno
            def with_structured_output(self,*args,**kw):
                assert kw==dict(method='json_schema',strict=True,include_raw=True)
                return self
            def invoke(self,*args,**kw):
                if isinstance(self.retorno,Exception):raise self.retorno
                return self.retorno
        for retorno,motivo,etapa in [
            ({'raw':SimpleNamespace(additional_kwargs={'refusal':'x'},response_metadata={})},'recusa','geracao'),
            ({'raw':SimpleNamespace(additional_kwargs={},response_metadata={'finish_reason':'length'})},'interrompida','geracao'),
            ({'parsing_error':ValueError('sensitive input')},'formato_invalido','schema'),
            (TimeoutError('secret'),'timeout','geracao'),({'parsed':None},'sem_saida','geracao')]:
            with self.subTest(motivo=motivo):
                r=executar_analise(self.resultado,Modelo(retorno),NLISimulado());self.assertEqual((r['erro'],r['etapa']),(motivo,etapa));self.assertNotIn('secret',json.dumps(r))

class ExtracaoTests(unittest.TestCase):
    def test_vizinho_irrelevante_nao_vira_afirmacao(self):
        r=resultado_dummy();r['input']='Procure erro de saldo da carteira';a,obs=r['intermediate_steps'][2];obs['pergunta']=r['input']
        fs,avisos=construir_catalogo(r)
        self.assertFalse(any(f['escopo']=='historico' for f in fs.values()))
        self.assertTrue(any(v.get('motivo')=='candidato_omitido_da_sintese' for v in avisos))
    def test_status_http_explicito_nao_aceita_outro(self):
        from kubeinsight.dominio.relevancia import verificar_relevancia
        self.assertFalse(verificar_relevancia('HTTP 500',{'status_http':422})['elegivel'])
        self.assertTrue(verificar_relevancia('HTTP 500',{'status_http':500})['elegivel'])
    def test_marcador_no_meio_da_excecao(self):self.assertIsNone(extrair_mensagem_erro('Exceção: falha em Mensagem: não é mensagem'))
    def test_multiplos_paragrafos(self):self.assertEqual(extrair_mensagem_erro('Mensagem: Primeiro.\n\nSegundo.\nExceção: X'),'Primeiro.\n\nSegundo.')
    def test_expansao_generica_nao_cruza_ids(self):
        def doc(cid,texto,ids):return Document(page_content=texto,metadata=dict(conteudo_id=cid,aplicacao='Dummy.Auth',tipo_excecao='X',referencias=[dict(registro_id=i,ambiente='H',timestamp_utc='2026-01-01',chunk_id=cid+str(i)) for i in ids]))
        generico=doc('g','Stack trace genérico',[1,2]);a=doc('a','Mensagem: Senha inválida.',[1]);b=doc('b','Mensagem: E-mail não cadastrado.',[2])
        r=recuperar_evidencias([(generico,.1)],[generico,a,b],ambiente='H')
        self.assertEqual({e['conteudo_id']:[x['registro_id'] for x in e['referencias']] for e in r['evidencias']},{'g':[2,1],'a':[1],'b':[2]})
        with self.assertRaises(ValueError):validar_citacoes([dict(conteudo_id='a',aplicacao='Dummy.Auth',mensagem_erro='Senha inválida.',registro_id=2)],r['evidencias'])

class LimiteSimuladoTests(unittest.TestCase):
    def test_limite_par_com_especiais(self):
        class Tokenizer:
            def encode(self,s,**kwargs):return s.split()
            def num_special_tokens_to_add(self,pair=True):return 4
            def __call__(self,*a,**kw):raise RuntimeError('inferência atingida')
        n=object.__new__(VerificadorNLI);n.tokenizer=Tokenizer();n.max_tokens=512
        for total in [511,512,513]:
            with self.subTest(total=total):
                p='x '*(total-5);h='y';self.assertEqual(n.contar_par(p,h),total)
                if total>512:self.assertEqual(n.avaliar(p,h)['erro'],'contexto_excessivo')
                else:
                    with self.assertRaisesRegex(RuntimeError,'inferência atingida'):n.avaliar(p,h)
    def test_revision_mutavel_rejeitada(self):
        with self.assertRaises(ValueError):VerificadorNLI(revision='main')
