"""Ranking por ocorrência com índice controlado, sem embeddings remotos."""
import copy
import tempfile
import unittest
from pathlib import Path
from types import SimpleNamespace
from unittest.mock import Mock, patch

from langchain_core.documents import Document

from kubeinsight.ferramentas.rag import criar_ferramenta_rag
from kubeinsight.recuperacao.ranking import buscar_mensagens
from kubeinsight.recuperacao.evidencias import recuperar_evidencias


def trecho(cid, texto, registro=1, *, aplicacao='App.Auth', ambiente='Homolog', instante='2026-11-04T10:00:00Z'):
    return Document(page_content=texto, metadata=dict(conteudo_id=cid, aplicacao=aplicacao,
        tipo_excecao='ExcecaoTeste', referencias=[dict(registro_id=registro, ambiente=ambiente,
                                                   timestamp_utc=instante, chunk_id=cid)]))


class IndiceControlado:
    def __init__(self, pares):
        self.pares = pares
        self.index = SimpleNamespace(ntotal=len(pares), d=2)
        self.index_to_docstore_id = {i: d.metadata['conteudo_id'] for i, (d, _) in enumerate(pares)}
        documentos = {d.metadata['conteudo_id']: d for d, _ in pares}
        self.docstore = SimpleNamespace(search=documentos.__getitem__)
        self.chamadas = []

    def similarity_search_with_score(self, pergunta, *, k, filter=None, fetch_k=None):
        self.chamadas.append(dict(pergunta=pergunta, k=k, fetch_k=fetch_k))
        return [(d, s) for d, s in self.pares if filter is None or filter(d.metadata)][:k]


class RankingRAGTests(unittest.TestCase):
    def setUp(self):
        self.contexto = trecho('contexto', 'Status HTTP: 500\nCaminho da requisição: /login', registro=10)
        self.mensagem = trecho('mensagem', 'Mensagem: Invalid salt: salt cannot be null or empty', registro=10)
        self.outro = trecho('outra', 'Mensagem: Senha inválida.', registro=20)
        self.indice = IndiceControlado([(self.contexto, .1), (self.outro, .2),
            (trecho('tecnico', 'Stack trace: detalhe técnico', registro=30), .3), (self.mensagem, .9)])
        self.docs = [d for d, _ in self.indice.pares]

    def test_mensagem_fora_do_top3_vetorial_e_promovida_sem_id_especial(self):
        resultado = buscar_mensagens(self.indice, 'erro interno no login', self.docs)
        self.assertNotIn('mensagem', [d.metadata['conteudo_id'] for d, _ in resultado['vetorial_top3']])
        self.assertEqual(resultado['resultados'][0][0].metadata['conteudo_id'], 'mensagem')
        self.assertEqual(resultado['resultados'][0][1], .9)  # Distância própria, não .1 do contexto.
        self.assertEqual(resultado['ranking'][0]['candidato_origem'], 'contexto')
        self.assertEqual(resultado['ranking'][0]['posicao_vetorial_origem'], 1)
        self.assertEqual(len(self.indice.chamadas), 1)

    def test_nao_repete_a_mesma_mensagem(self):
        self.indice.pares.insert(1, (trecho('contexto2', 'Exceção: teste', registro=10), .15))
        self.indice.index.ntotal += 1
        resultado = buscar_mensagens(self.indice, 'login', self.docs + [self.indice.pares[1][0]])
        ids = [d.metadata['conteudo_id'] for d, _ in resultado['resultados']]
        self.assertEqual(ids.count('mensagem'), 1)

    def test_mensagem_compartilhada_conserva_so_referencias_vinculadas_ao_seed(self):
        self.mensagem.metadata['referencias'].append(dict(registro_id=99, ambiente='Homolog',
            timestamp_utc='2026-11-05T10:00:00Z', chunk_id='outra-ocorrencia'))
        resultado = buscar_mensagens(self.indice, 'login', self.docs)
        referencias = resultado['resultados'][0][0].metadata['referencias']
        self.assertEqual([r['registro_id'] for r in referencias], [10])
        self.assertEqual(len(self.mensagem.metadata['referencias']), 2)
        evidencias = recuperar_evidencias(resultado['resultados'], self.docs)['evidencias']
        mensagem = next(e for e in evidencias if e['conteudo_id'] == 'mensagem')
        self.assertEqual(mensagem['total_referencias'], 2)
        self.assertTrue(mensagem['referencias_limitadas'])

    def test_mesmo_id_de_registro_em_outro_ambiente_nao_e_a_mesma_ocorrencia(self):
        for campo, valor in (('ambiente', 'Prod'), ('timestamp_utc', '2026-11-03T10:00:00Z'), ('origem', 'OutraOrigem')):
            with self.subTest(campo=campo):
                mensagem = copy.deepcopy(self.mensagem)
                mensagem.metadata['referencias'][0][campo] = valor
                indice = IndiceControlado([(self.contexto, .1), (mensagem, .9)])
                resultado = buscar_mensagens(indice, 'login', [self.contexto, mensagem])
                self.assertEqual(resultado['resultados'][0][0].metadata['conteudo_id'], 'contexto')

    def test_mesmo_registro_em_outra_aplicacao_nao_promove_mensagem(self):
        mensagem = copy.deepcopy(self.mensagem)
        mensagem.metadata['aplicacao'] = 'App.Outra'
        indice = IndiceControlado([(self.contexto, .1), (mensagem, .9)])
        resultado = buscar_mensagens(indice, 'login', [self.contexto, mensagem])
        self.assertEqual(resultado['resultados'][0][0].metadata['conteudo_id'], 'contexto')

    def test_filtra_antes_de_formar_top3(self):
        alheios = [(trecho(f'alheio-{i}', 'Mensagem: fora do recorte', aplicacao='App.Outra'), i / 100)
                   for i in range(25)]
        indice = IndiceControlado(alheios + self.indice.pares)
        resultado = buscar_mensagens(indice, 'login', [d for d, _ in indice.pares],
                                     filtro=lambda m: m['aplicacao'] == 'App.Auth')
        self.assertEqual(resultado['resultados'][0][0].metadata['conteudo_id'], 'mensagem')
        self.assertTrue(all(d.metadata['aplicacao'] == 'App.Auth' for d, _ in resultado['resultados']))

    def test_sem_mensagem_associada_preserva_contexto(self):
        resultado = buscar_mensagens(self.indice, 'login', [self.contexto])
        documento = resultado['resultados'][0][0]
        self.assertEqual(documento.page_content, self.contexto.page_content)
        self.assertEqual(documento.metadata['conteudo_id'], self.contexto.metadata['conteudo_id'])
        self.assertEqual(documento.metadata['referencias'], self.contexto.metadata['referencias'])
        self.assertEqual(documento.metadata['total_referencias_recorte'], 1)

    def test_nao_expande_referencia_fora_do_limite(self):
        contexto = copy.deepcopy(self.contexto)
        contexto.metadata['referencias'].append(dict(registro_id=11, ambiente='Homolog',
            timestamp_utc='2026-11-05T10:00:00Z', chunk_id='novo'))
        indice = IndiceControlado([(contexto, .1), (self.outro, .2),
            (trecho('tecnico', 'Stack trace: teste', registro=30), .3), (self.mensagem, .9)])
        resultado = buscar_mensagens(indice, 'login', [d for d, _ in indice.pares],
                                     max_candidatos=3, max_referencias=1)
        self.assertNotIn('mensagem', [d.metadata['conteudo_id'] for d, _ in resultado['resultados']])

    def test_sem_documentos_e_sem_referencias_nao_faz_busca(self):
        self.contexto.metadata['referencias'] = []
        resultado = buscar_mensagens(self.indice, 'login', [self.contexto])
        self.assertEqual(resultado['resultados'], [])
        self.assertFalse(self.indice.chamadas)

    def test_rejeita_limites_invalidos(self):
        with self.assertRaises(ValueError):
            buscar_mensagens(self.indice, 'login', self.docs, k=4, max_candidatos=3)


class FerramentaRankingTests(unittest.TestCase):
    def setUp(self):
        temporario = tempfile.TemporaryDirectory()
        self.addCleanup(temporario.cleanup)
        self.pasta = Path(temporario.name)
        (self.pasta / 'atual.json').write_text('{}', encoding='utf-8')
        contexto = trecho('contexto', 'Status HTTP: 500', registro=10)
        mensagem = trecho('mensagem', 'Mensagem: falha interna', registro=10)
        alheio = trecho('alheio', 'Mensagem: fora do recorte', registro=10, ambiente='Prod')
        self.indice = IndiceControlado([(contexto, .1), (alheio, .2), (mensagem, .9)])
        self.cfg = dict(modelo_embeddings='simulado', dimensoes=2, versao='indice-teste')
        for destino, valor in (
            ('kubeinsight.ferramentas.rag.OpenAIEmbeddings', Mock()),
            ('kubeinsight.recuperacao.indice.ler_geracao', (self.cfg, [], None)),
            ('kubeinsight.recuperacao.indice.carregar_v2', (self.indice, self.cfg)),
        ):
            remendo = patch(destino, return_value=valor)
            remendo.start()
            self.addCleanup(remendo.stop)

    def test_ferramenta_usa_ranking_preserva_distancia_e_recorte(self):
        f = criar_ferramenta_rag(self.pasta)
        resultado = f.invoke(dict(pergunta='falha no login', aplicacao='App.Auth', ambiente='Homolog',
            inicio_utc='2026-11-04T09:00:00Z', fim_utc='2026-11-04T11:00:00Z'))
        self.assertEqual(resultado['ranking'][0]['conteudo_id'], 'mensagem')
        self.assertEqual(resultado['evidencias'][0]['conteudo_id'], 'mensagem')
        self.assertEqual(resultado['evidencias'][0]['distancia'], .9)
        self.assertEqual(resultado['evidencias'][0]['origem_recuperacao'], 'ranking_por_ocorrencia')
        self.assertNotIn('alheio', [e['conteudo_id'] for e in resultado['evidencias']])
        self.assertTrue(all(r['ambiente'] == 'Homolog' for e in resultado['evidencias'] for r in e['referencias']))

    def test_falha_na_busca_nao_vira_retorno_vazio(self):
        f = criar_ferramenta_rag(self.pasta)
        self.indice.similarity_search_with_score = Mock(side_effect=RuntimeError('indisponível'))
        resultado = f.invoke(dict(pergunta='login', aplicacao='App.Auth', ambiente='Homolog'))
        self.assertIn('erro', resultado)
        self.assertEqual(resultado['tipo_erro'], 'RuntimeError')


if __name__ == '__main__':
    unittest.main()
