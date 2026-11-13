"""Migração reversível de origem, com backup SQLite; não altera conteúdo legado."""
import sqlite3
from contextlib import closing
from pathlib import Path

# [apoio R3.1, R4.3] Classifica somente IDs explicitamente revisados; destino de backup deve ser novo.
def marcar_origem(caminho,ids,origem,backup):
    """Classifica somente IDs explicitamente revisados; destino de backup deve ser novo."""
    caminho,backup=Path(caminho),Path(backup)
    if origem not in ('demo','real') or not caminho.is_file(): raise ValueError('Banco/origem inválido.')
    if backup.exists(): raise FileExistsError('Backup já existe.')
    backup.parent.mkdir(parents=True,exist_ok=True)
    with closing(sqlite3.connect(caminho)) as c,c:
        with closing(sqlite3.connect(backup)) as b:c.backup(b)
        c.execute("CREATE TABLE IF NOT EXISTS investigacoes_origem(investigacao_id INTEGER PRIMARY KEY,origem TEXT NOT NULL CHECK(origem IN ('demo','real')))")
        for i in ids:
            if not c.execute('SELECT 1 FROM investigacoes WHERE id=?',(i,)).fetchone():raise ValueError('Investigação inexistente.')
            c.execute('INSERT INTO investigacoes_origem VALUES (?,?) ON CONFLICT(investigacao_id) DO UPDATE SET origem=excluded.origem',(i,origem))

# [apoio R3.1, R4.3] Remove só classificações indicadas; investigação original permanece intacta.
def desfazer_marcas(caminho,ids):
    """Remove só classificações indicadas; investigação original permanece intacta."""
    with closing(sqlite3.connect(caminho)) as c,c:
        c.executemany('DELETE FROM investigacoes_origem WHERE investigacao_id=?',[(i,) for i in ids])
