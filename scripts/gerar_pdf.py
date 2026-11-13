"""Gera o relatório a partir da fonte revisada, sem recalcular métricas.

Suporta tabelas, comandos, imagens com legenda e o diagrama de arquitetura.
Requer requirements-relatorio.txt ou o runtime de documentos do Codex.
"""
import hashlib
import html
import json
import re
from pathlib import Path

from pypdf import PdfReader
from reportlab.graphics.shapes import Drawing, Line, Polygon, Rect, String
from reportlab.lib import colors
from reportlab.lib.enums import TA_CENTER
from reportlab.lib.pagesizes import A4
from reportlab.lib.styles import ParagraphStyle, getSampleStyleSheet
from reportlab.pdfbase import pdfmetrics
from reportlab.pdfbase.ttfonts import TTFont
from reportlab.platypus import (
    Image, KeepTogether, PageBreak, Paragraph, Preformatted,
    SimpleDocTemplate, Spacer, Table, TableStyle,
)

RAIZ = Path(__file__).resolve().parents[1]
LARGURA = A4[0] - 120
AZUL = colors.HexColor('#143B55')
TEXTO = colors.HexColor('#34495B')
TURQUESA = colors.HexColor('#087E8B')
FUNDO = colors.HexColor('#EAF4F5')


def normalizar(texto):
    for origem, destino in [('—', '-'), ('–', '-'), ('‑', '-'), ('→', ' -> '), ('≥', '>='), ('≤', '<=')]:
        texto = texto.replace(origem, destino)
    return texto


def estilos_relatorio():
    pdfmetrics.registerFont(TTFont('ArialKI', 'C:/Windows/Fonts/arial.ttf'))
    pdfmetrics.registerFont(TTFont('ArialKIB', 'C:/Windows/Fonts/arialbd.ttf'))
    pdfmetrics.registerFont(TTFont('ConsolasKI', 'C:/Windows/Fonts/consola.ttf'))
    pdfmetrics.registerFontFamily('ArialKI', normal='ArialKI', bold='ArialKIB', italic='ArialKI', boldItalic='ArialKIB')
    estilos = getSampleStyleSheet()
    for nome, tamanho, entrelinha, depois in [
        ('CorpoKI', 9.6, 13.2, 8), ('TabelaKI', 8.6, 11.4, 0),
        ('CompactaKI', 8.4, 10.8, 0), ('LegendaKI', 8.2, 11, 10),
        ('ReferenciaKI', 8.7, 11.6, 6),
    ]:
        estilos.add(ParagraphStyle(nome, fontName='ArialKI', fontSize=tamanho,
                                  leading=entrelinha, spaceAfter=depois, textColor=TEXTO,
                                  splitLongWords=True))
    estilos.add(ParagraphStyle('SecaoKI', fontName='ArialKIB', fontSize=16, leading=20,
                              spaceAfter=13, textColor=AZUL, keepWithNext=True))
    estilos.add(ParagraphStyle('SubsecaoKI', fontName='ArialKIB', fontSize=11.2, leading=15,
                              spaceBefore=9, spaceAfter=8, textColor=AZUL, keepWithNext=True))
    estilos.add(ParagraphStyle('TituloKI', fontName='ArialKIB', fontSize=33, leading=39,
                              spaceAfter=16, textColor=AZUL))
    estilos.add(ParagraphStyle('SubtituloKI', fontName='ArialKI', fontSize=18, leading=24,
                              spaceAfter=18, textColor=TEXTO))
    estilos.add(ParagraphStyle('NumeroKI', fontName='ArialKIB', fontSize=23, leading=28,
                              alignment=TA_CENTER, textColor=AZUL, spaceAfter=4))
    estilos.add(ParagraphStyle('CentroKI', parent=estilos['LegendaKI'], alignment=TA_CENTER))
    estilos.add(ParagraphStyle('CodigoKI', fontName='ConsolasKI', fontSize=7.5, leading=10.5,
                              textColor=TEXTO, spaceBefore=3, spaceAfter=3))
    return estilos


def paragrafo(texto, estilos, estilo='CorpoKI'):
    valor = html.escape(normalizar(texto))
    valor = re.sub(r'`([^`]+)`', r'<font color="#143B55">\1</font>', valor)
    valor = re.sub(r'\*\*([^*]+)\*\*', r'<b>\1</b>', valor)
    valor = re.sub(r'\[([^\]]+)\]\((https?://[^)]+)\)',
                   r'<link href="\2" color="#087E8B"><u>\1</u></link>', valor)
    return Paragraph(valor, estilos[estilo])


def tabela(dados, estilos, compacta=False):
    n = len(dados[0])
    cabecalho = dados[0]
    if compacta:
        proporcoes = [36, 354, 85]
    elif n == 4:
        proporcoes = [205, 90, 90, 90] if cabecalho[0].startswith('Rótulo') else [102, 112, 121, 140]
    elif n == 3:
        if cabecalho[0] == 'Fase': proporcoes = [82, 133, 260]
        elif cabecalho[0].startswith('Exemplo'): proporcoes = [260, 142, 73]
        else: proporcoes = [139, 144, 192]
    elif cabecalho[0].startswith('Critério'): proporcoes = [140, 335]
    elif cabecalho[0].startswith('Evidência'): proporcoes = [249, 226]
    elif cabecalho[0].startswith('Métrica'): proporcoes = [350, 125]
    else: proporcoes = [150, 325]
    larguras = [LARGURA * p / sum(proporcoes) for p in proporcoes]
    estilo = 'CompactaKI' if compacta else 'TabelaKI'
    linhas = [[paragrafo(c, estilos, estilo) for c in row] for row in dados]
    t = Table(linhas, colWidths=larguras, repeatRows=1, hAlign='LEFT')
    preenchimento = 3.2 if compacta else 5.5
    regras = [
        ('BACKGROUND', (0, 0), (-1, 0), FUNDO),
        ('ROWBACKGROUNDS', (0, 1), (-1, -1), [colors.white, colors.HexColor('#F5F8FA')]),
        ('GRID', (0, 0), (-1, -1), .35, colors.HexColor('#CBD8E0')),
        ('VALIGN', (0, 0), (-1, -1), 'TOP'),
        ('LEFTPADDING', (0, 0), (-1, -1), 7), ('RIGHTPADDING', (0, 0), (-1, -1), 7),
        ('TOPPADDING', (0, 0), (-1, -1), preenchimento),
        ('BOTTOMPADDING', (0, 0), (-1, -1), preenchimento),
    ]
    t.setStyle(TableStyle(regras))
    return t


def diagrama():
    d = Drawing(LARGURA, 262)
    def caixa(x, y, w, titulo, subtitulo=None):
        d.add(Rect(x, y, w, 30, rx=4, ry=4, fillColor=FUNDO, strokeColor=TURQUESA, strokeWidth=.7))
        d.add(String(x + w / 2, y + (17 if subtitulo else 11), titulo,
                     fontName='ArialKIB', fontSize=9, textAnchor='middle', fillColor=AZUL))
        if subtitulo:
            d.add(String(x + w / 2, y + 6, subtitulo, fontName='ArialKI', fontSize=7.5,
                         textAnchor='middle', fillColor=TEXTO))
    def seta(x1, y1, x2, y2):
        d.add(Line(x1, y1, x2, y2, strokeColor=TURQUESA, strokeWidth=1))
        d.add(Polygon([x2 - 3, y2 + 5, x2 + 3, y2 + 5, x2, y2], fillColor=TURQUESA, strokeColor=TURQUESA))
    centro = LARGURA / 2
    caixa(87, 228, LARGURA - 174, 'Streamlit ou CLI')
    caixa(57, 183, LARGURA - 114, 'Memória de sessão e plano tipado')
    caixa(57, 138, LARGURA - 114, 'AgentExecutor e proteção de escopo')
    for x, titulo, subtitulo in [(0, 'Kubernetes', 'Pods, métricas, eventos e logs'),
                                 (163, 'SQLite', 'Investigações estruturadas'),
                                 (326, 'FAISS', 'Histórico por busca vetorial')]:
        w = (LARGURA - 24) / 3
        caixa(x, 91, w, titulo, subtitulo)
        seta(centro, 138, x + w / 2, 122)
        seta(x + w / 2, 91, centro, 76)
    caixa(20, 45, LARGURA - 40, 'Catálogo, seleção, referências, coerência e NLI')
    caixa(57, 0, LARGURA - 114, 'Resposta, limites e memória resumida')
    seta(centro, 228, centro, 214); seta(centro, 183, centro, 169)
    seta(centro, 45, centro, 31)
    return d


def capa(estilos, data):
    p = lambda texto, estilo='CorpoKI': paragrafo(texto, estilos, estilo)
    conteudo = [Spacer(1, 34), p('KUBEINSIGHT AI', 'TituloKI'),
                p('Relatório técnico de implementação e avaliação', 'SubtituloKI'),
                p('Pablo Caricio de Barros'), p('Revisão: ' + data), Spacer(1, 20)]
    badge = Table([[p('APLICAÇÃO INTEGRADA - EVIDÊNCIAS E LIMITAÇÕES', 'TabelaKI')],
                   [p('23 critérios com evidência identificada; 6 parciais. Validação acadêmica pendente.', 'TabelaKI')]],
                  colWidths=[LARGURA])
    badge.setStyle(TableStyle([('BACKGROUND', (0, 0), (-1, -1), FUNDO),
                              ('BOX', (0, 0), (-1, -1), .7, TURQUESA),
                              ('LEFTPADDING', (0, 0), (-1, -1), 12),
                              ('TOPPADDING', (0, 0), (-1, -1), 10),
                              ('BOTTOMPADDING', (0, 0), (-1, -1), 10)]))
    conteudo += [badge, Spacer(1, 22)]
    numeros = Table([
        [p('281', 'NumeroKI'), p('187', 'NumeroKI'), p('10/12', 'NumeroKI')],
        [p('testes offline registrados', 'CentroKI'), p('vetores no índice histórico', 'CentroKI'),
         p('rótulos NLI de teste corretos', 'CentroKI')],
    ], colWidths=[LARGURA / 3] * 3)
    numeros.setStyle(TableStyle([('VALIGN', (0, 0), (-1, -1), 'TOP')]))
    conteudo += [numeros, Spacer(1, 15), p('Resumo', 'SubsecaoKI'),
                p('O KubeInsight AI reúne evidências de Kubernetes, SQLite e FAISS em uma interface conversacional. O agente usa memória de sessão, ferramentas protegidas e análise de suporte estimado por NLI. A aplicação atende ao uso diário e incorpora os experimentos acadêmicos em módulos Python.'),
                p('Esta revisão sincroniza arquitetura, rubricas e evidências com a estrutura ativa. Os testes offline são o registro de 04/11/2026; o NLI foi reexecutado localmente em 10/11. Experimentos remotos anteriores conservam sua identificação histórica.'),
                p('Não há promessa de precisão universal ou atendimento integral às rubricas. O relatório distingue execução real, demonstração DUMMY, avaliação semântica e métricas de fluxo.'),
                Spacer(1, 8), p('Conteúdo', 'SubsecaoKI'),
                p('Arquitetura e decisões; agente e memória; SQL e FAISS; diagnóstico; NLI; testes e recuperação; LangSmith; matriz e lacunas; reprodução; evidências e fontes.'),
                PageBreak()]
    return conteudo


def construir_historia(texto, estilos, data):
    historia = capa(estilos, data)
    linhas = texto.splitlines(); i = 0; bloco = []; compacta = False
    def descarregar():
        if bloco:
            historia.append(paragrafo(' '.join(bloco), estilos)); bloco.clear()
    while i < len(linhas):
        l = linhas[i].strip()
        if l == '<!-- pagina -->':
            descarregar(); historia.append(PageBreak()); i += 1; continue
        if l == '<!-- arquitetura -->':
            descarregar(); historia.extend([diagrama(), Spacer(1, 9)]); i += 1; continue
        if l == '<!-- tabela-compacta -->':
            compacta = True; i += 1; continue
        if l.startswith('<!--') or l.startswith('# '):
            i += 1; continue
        if l.startswith('### '):
            descarregar(); historia.append(paragrafo(l[4:], estilos, 'SubsecaoKI')); i += 1; continue
        if l.startswith('## '):
            descarregar(); historia.append(paragrafo(l[3:], estilos, 'SecaoKI')); i += 1; continue
        if l.startswith('```'):
            descarregar(); i += 1; codigo = []
            while i < len(linhas) and not linhas[i].strip().startswith('```'):
                codigo.append(normalizar(linhas[i])); i += 1
            pre = Preformatted('\n'.join(codigo), estilos['CodigoKI'])
            t = Table([[pre]], colWidths=[LARGURA])
            t.setStyle(TableStyle([('BACKGROUND', (0, 0), (-1, -1), colors.HexColor('#F0F4F7')),
                                  ('BOX', (0, 0), (-1, -1), .4, colors.HexColor('#CBD8E0')),
                                  ('LEFTPADDING', (0, 0), (-1, -1), 9),
                                  ('TOPPADDING', (0, 0), (-1, -1), 8),
                                  ('BOTTOMPADDING', (0, 0), (-1, -1), 8)]))
            historia.extend([t, Spacer(1, 10)]); i += 1; continue
        if l.startswith('!['):
            descarregar(); m = re.fullmatch(r'!\[width=(\d+);caption=(.*)\]\(([^)]+)\)', l)
            if not m: raise ValueError('Figura inválida: ' + l)
            arquivo = (RAIZ / m[3]).resolve()
            if not arquivo.is_relative_to(RAIZ): raise ValueError('Figura fora do projeto.')
            imagem = Image(str(arquivo)); largura = min(float(m[1]), LARGURA)
            imagem.drawHeight *= largura / imagem.drawWidth; imagem.drawWidth = largura; imagem.hAlign = 'CENTER'
            historia.append(KeepTogether([imagem, Spacer(1, 5), paragrafo(m[2], estilos, 'LegendaKI')]))
            i += 1; continue
        if l.startswith('|'):
            descarregar(); dados = []
            while i < len(linhas) and linhas[i].strip().startswith('|'):
                valores = [v.strip() for v in linhas[i].strip().strip('|').split('|')]
                if not all(re.fullmatch(r':?-+:?', v) for v in valores): dados.append(valores)
                i += 1
            historia.extend([tabela(dados, estilos, compacta), Spacer(1, 10)]); compacta = False; continue
        if not l:
            descarregar()
        elif l.startswith('- '):
            descarregar(); historia.append(paragrafo('• ' + l[2:], estilos, 'ReferenciaKI'))
        elif l.startswith('Figura '):
            descarregar(); historia.append(paragrafo(l, estilos, 'LegendaKI'))
        else:
            bloco.append(l)
        i += 1
    descarregar()
    return historia


def main():
    fonte = RAIZ / 'docs/relatorio-tecnico.md'
    texto = fonte.read_text(encoding='utf-8')
    data = re.search(r'<!-- data: (.*?) -->', texto)[1]
    pasta = RAIZ / 'output/pdf'; pasta.mkdir(parents=True, exist_ok=True)
    saida = pasta / 'pablo_caricio_de_barros_ai-agents_langchain-agents.pdf'
    estilos = estilos_relatorio()
    def pagina(canvas, doc):
        w, h = A4; canvas.saveState()
        canvas.setStrokeColor(TURQUESA); canvas.setLineWidth(1); canvas.line(54, h - 43, w - 54, h - 43)
        canvas.setFont('ArialKIB', 8); canvas.setFillColor(AZUL)
        canvas.drawString(54, h - 34, 'KUBEINSIGHT AI  /  RELATÓRIO TÉCNICO')
        canvas.setFont('ArialKI', 7.7); canvas.setFillColor(TEXTO)
        canvas.drawString(54, 29, 'Pablo Caricio de Barros  |  Revisão de 10/11/2026')
        canvas.drawRightString(w - 54, 29, str(doc.page)); canvas.restoreState()
    doc = SimpleDocTemplate(str(saida), pagesize=A4, leftMargin=60, rightMargin=60,
                            topMargin=60, bottomMargin=54, title='KubeInsight AI - Relatório técnico revisado',
                            author='Pablo Caricio de Barros', subject='Aplicação integrada, evidências e limitações')
    doc.build(construir_historia(texto, estilos, data), onFirstPage=pagina, onLaterPages=pagina)
    leitor = PdfReader(saida); extraido = '\n'.join(p.extract_text() or '' for p in leitor.pages)
    matriz = json.loads((RAIZ / 'docs/rubricas.json').read_text(encoding='utf-8'))
    assert all(c['id'] in extraido for c in matriz['criterios'])
    assert '281' in extraido and '23 critérios' in extraido
    assert not any(p in extraido for p in ('67 testes', 'notebooks.json', '28, \'parcial\': 1'))
    verificacao = dict(arquivo=saida.name, paginas=len(leitor.pages), texto_extraivel=len(extraido),
                      imagens=sum(len(p.images) for p in leitor.pages), sha256=hashlib.sha256(saida.read_bytes()).hexdigest(),
                      fonte_sha256=hashlib.sha256(fonte.read_bytes()).hexdigest(), rubricas=matriz['contagens'],
                      renderizacao_visual='pendente')
    (pasta / 'verificacao.json').write_text(json.dumps(verificacao, indent=2, ensure_ascii=False), encoding='utf-8')
    print(json.dumps(verificacao, ensure_ascii=False))


if __name__ == '__main__':
    main()
