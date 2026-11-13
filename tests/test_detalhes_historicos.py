"""Detalhes ficam ligados à ocorrência, sanitizados e fora da síntese do modelo."""
import copy
import json
import tempfile
import unittest
from pathlib import Path
from types import SimpleNamespace
from kubeinsight.recuperacao.proveniencia import carregar_catalogo,enriquecer_referencias,extrair_detalhes_origem
from kubeinsight.aplicacao.apresentacao import construir_visao
from kubeinsight.validacao.analise import construir_catalogo
from kubeinsight.infraestrutura.configuracao import Configuracao
from kubeinsight.dominio.consultas import extrair_consulta
from kubeinsight.aplicacao.integrador import proteger_ferramentas
from langchain_core.tools import StructuredTool

class DetalhesHistoricosTests(unittest.TestCase):
    def setUp(self):
        self.tmp=tempfile.TemporaryDirectory();self.addCleanup(self.tmp.cleanup)
        self.arquivo=Path(self.tmp.name)/'origem.json'
        self.registros=[dict(Id=i,Application='Dummy.API',Environment='Homolog',TimestampUtc=f'2026-10-28T10:0{i}:00Z',
            Message='Falha de comunicação.',Exception=f'System.Net.Http.HttpRequestException: DETALHE_PRIVADO_{i}\n ---> System.Net.Sockets.SocketException: recusada {i}',
            StackTrace=f'at Dummy.Metodo{i}()',RequestPath=f'/rota/{i}',HttpMethod='POST',TraceId=f'trace-{i}',
            CorrelationId=f'correlacao-{i}',Level='Error',StatusCode=500) for i in (1,2)]
        self.arquivo.write_text(json.dumps(self.registros),encoding='utf-8')
        self.cat=carregar_catalogo(self.arquivo)
        refs=[dict(registro_id=r['Id'],timestamp_utc=r['TimestampUtc'],ambiente=r['Environment'],chunk_id=f"chunk-{r['Id']}") for r in self.registros]
        self.obs=dict(pergunta='Erros da aplicação Dummy.API em Homolog',origem='SistemaLog',evidencias=[dict(conteudo_id='conteudo-comum',
            aplicacao='Dummy.API',tipo_excecao='System.Net.Http.HttpRequestException',mensagem_erro=None,texto='Contexto técnico genérico.',referencias=refs)])
        enriquecer_referencias(self.obs,self.cat)
    def resultado(self):return dict(input='Erros da aplicação Dummy.API em Homolog',intermediate_steps=[(SimpleNamespace(tool='buscar_erros_historicos'),self.obs)])
    def visao(self):return construir_visao(self.resultado(),{'status':'inconclusiva'},modo='demo')
    def test_excecao_completa_preserva_excecao_interna_e_stack(self):
        d=self.obs['evidencias'][0]['referencias'][0]['detalhes_origem']
        self.assertIn('SocketException: recusada 1',d['excecao']);self.assertEqual(d['stack_trace'],'at Dummy.Metodo1()')
        self.assertEqual((d['caminho_requisicao'],d['metodo_http'],d['trace_id']),('/rota/1','POST','trace-1'))
    def test_mesma_mensagem_nao_mistura_detalhes_dos_registros(self):
        grupos=self.visao()['historico'];self.assertEqual(len(grupos),1)
        detalhes={r['registro_id']:r['detalhes_origem'] for r in grupos[0]['ocorrencias']}
        self.assertEqual(detalhes[1]['stack_trace'],'at Dummy.Metodo1()');self.assertEqual(detalhes[2]['stack_trace'],'at Dummy.Metodo2()')
        self.assertNotIn('PRIVADO_2',detalhes[1]['excecao'])
    def test_id_igual_em_outro_ambiente_nao_recebe_detalhes(self):
        ref=self.obs['evidencias'][0]['referencias'][0]
        ref['ambiente']='Prod';ref.pop('detalhes_origem');ref.pop('campos_origem')
        enriquecer_referencias(self.obs,self.cat)
        self.assertNotIn('detalhes_origem',ref)
    def test_chunks_duplicados_nao_duplicam_detalhes(self):
        self.obs['evidencias'].append(copy.deepcopy(self.obs['evidencias'][0]))
        self.assertEqual(len(self.visao()['historico'][0]['ocorrencias']),2)
    def test_campos_vazios_nao_inventam_stack(self):
        self.assertEqual(extrair_detalhes_origem(dict(Exception=None,StackTrace='')), {})
    def test_limites_de_tamanho_ficam_explicitos(self):
        d=extrair_detalhes_origem(dict(Exception='x'*12001,StackTrace='y'*20001))
        self.assertEqual(len(d['excecao']),12000);self.assertEqual(len(d['stack_trace']),20000)
        self.assertEqual(d['campos_limitados'],['excecao','stack_trace'])
    def test_mascara_credenciais_e_nao_carrega_dados_de_usuario(self):
        d=extrair_detalhes_origem(dict(Exception='Bearer abc123 token=segredo usuario@exemplo.com',
            PropertiesJson='não exportar',UserName='não exportar',IpAddress='127.0.0.1'))
        texto=json.dumps(d)
        for valor in ('abc123','segredo','usuario@exemplo.com','não exportar'):self.assertNotIn(valor,texto)
    def test_catalogo_de_sintese_nao_leva_stack_ou_excecao_completa(self):
        fontes,_=construir_catalogo(self.resultado());texto=json.dumps(fontes)
        self.assertNotIn('DETALHE_PRIVADO_',texto);self.assertNotIn('Dummy.Metodo',texto)
        self.assertTrue(any('mensagem' in f['campos'] for f in fontes.values()))
    def test_contexto_do_agente_nao_recebe_detalhes(self):
        def busca(pergunta:str,aplicacao:str,ambiente:str,inicio_utc:str='',fim_utc:str='')->dict:
            """Consulta DUMMY."""
            return self.obs
        f=StructuredTool.from_function(busca,name='buscar_erros_historicos')
        c=Configuracao(servicos={'api':'Dummy.API'});q=extrair_consulta('Erros de api em Homolog',c);coletadas=[]
        protegido=proteger_ferramentas([f],q,coletadas,compactar=True)[0]
        r=protegido.invoke(dict(pergunta='Erros',aplicacao='Dummy.API',ambiente='Homolog',inicio_utc='',fim_utc=''))
        self.assertNotIn('DETALHE_PRIVADO_',json.dumps(r));self.assertIn('detalhes_origem',coletadas[0][1]['evidencias'][0]['referencias'][0])
    def test_leitura_nao_modifica_arquivo_original(self):
        antes=self.arquivo.read_bytes();carregar_catalogo(self.arquivo)
        self.assertEqual(self.arquivo.read_bytes(),antes)
