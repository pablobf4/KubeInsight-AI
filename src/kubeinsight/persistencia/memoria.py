"""Histórico persistente isolado por usuário/sessão; janela explícita por tokens.

Banco próprio, separado das investigações. Apenas mensagens resumidas e
sanitizadas são guardadas; hipótese não vira causa. Interface local não autentica
usuários remotos: implantação multiusuário exige autenticação externa.
"""
import hashlib
import json
import sqlite3
from contextlib import contextmanager,closing
from pathlib import Path
from langchain_core.chat_history import BaseChatMessageHistory
from langchain_core.messages import messages_from_dict,messages_to_dict
from kubeinsight.recuperacao.proveniencia import sanitizar

# [R3.1, R3.2, R5.4] Histórico LangChain persistente com escopo isolado por usuário e sessão e janela por tokens.
class MemoriaSQLite(BaseChatMessageHistory):
    # [R3.1, R3.2, R5.4] Cria o armazenamento próprio e a chave de isolamento, separado do banco de investigações.
    def __init__(self,caminho: Path,usuario: str,sessao: str,max_tokens=2500):
        if not usuario or not sessao: raise ValueError('Usuário e sessão obrigatórios.')
        self.caminho=Path(caminho);self.caminho.parent.mkdir(parents=True,exist_ok=True)
        self.chave=hashlib.sha256(json.dumps([usuario,sessao]).encode()).hexdigest()
        self.max_tokens=max_tokens
        with self.conectar() as c:
            c.executescript('CREATE TABLE IF NOT EXISTS mensagens (id INTEGER PRIMARY KEY, sessao TEXT NOT NULL, dados TEXT NOT NULL); CREATE TABLE IF NOT EXISTS escopos (sessao TEXT PRIMARY KEY,dados TEXT NOT NULL);')
    # [R3.1, R3.2, R5.4] Abre transação e fecha explicitamente a conexão para liberar o arquivo também no Windows.
    @contextmanager
    def conectar(self):
        # sqlite3.Connection.__exit__ confirma a transação, mas não fecha o
        # arquivo. O fechamento explícito é essencial no Windows.
        with closing(sqlite3.connect(self.caminho,timeout=5)) as c:
            with c:yield c
    # [R3.1, R3.2, R5.4] Janela final de mensagens completas; não corta conteúdo no meio.
    @property
    def messages(self):
        """Janela final de mensagens completas; não corta conteúdo no meio."""
        from kubeinsight.infraestrutura.budgets import estimar_tokens
        with self.conectar() as c:
            linhas=c.execute('SELECT dados FROM mensagens WHERE sessao=? ORDER BY id DESC',(self.chave,)).fetchall()
        escolhidas=[];total=0
        for (linha,) in linhas:
            obj=json.loads(linha);n=estimar_tokens(obj['data']['content'])+8
            if total+n>self.max_tokens: break
            escolhidas.append(obj);total+=n
        return messages_from_dict(list(reversed(escolhidas)))
    # [R3.1, R3.2, R5.4] Persiste atomicamente; máximo 200 mensagens/sessão, sem logs completos.
    def add_messages(self,messages):
        """Persiste atomicamente; máximo 200 mensagens/sessão, sem logs completos."""
        dados=messages_to_dict(messages)
        for d in dados:
            d['data']['content']=sanitizar(str(d['data']['content']))
            d['data']['additional_kwargs']={};d['data']['response_metadata']={}
        with self.conectar() as c:
            c.executemany('INSERT INTO mensagens(sessao,dados) VALUES (?,?)',[(self.chave,json.dumps(d,ensure_ascii=False)) for d in dados])
            c.execute('DELETE FROM mensagens WHERE sessao=? AND id NOT IN (SELECT id FROM mensagens WHERE sessao=? ORDER BY id DESC LIMIT 200)',(self.chave,self.chave))
    # [R3.1, R3.2, R5.4] Limpa só a sessão atual, mediante ação explícita da interface.
    def clear(self):
        """Limpa só a sessão atual, mediante ação explícita da interface."""
        with self.conectar() as c:
            c.execute('DELETE FROM mensagens WHERE sessao=?',(self.chave,));c.execute('DELETE FROM escopos WHERE sessao=?',(self.chave,))
    # [R3.1, R3.2, R5.4] Recupera entidades confirmadas fora da janela de mensagens para resolver continuações.
    def ler_escopo(self):
        with self.conectar() as c: r=c.execute('SELECT dados FROM escopos WHERE sessao=?',(self.chave,)).fetchone()
        return json.loads(r[0]) if r else {}
    # [R3.1, R3.2, R5.4] Persiste o recorte confirmado da sessão com atualização parametrizada.
    def gravar_escopo(self,escopo):
        with self.conectar() as c:
            c.execute('INSERT INTO escopos VALUES (?,?) ON CONFLICT(sessao) DO UPDATE SET dados=excluded.dados',(self.chave,json.dumps(escopo)))
