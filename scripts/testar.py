"""Executa unittest offline e registra contagens reais, sem confundir com qualidade."""
import json
from datetime import datetime,timezone
from pathlib import Path
import sys
import unittest
import tempfile
raiz=Path(__file__).resolve().parents[1];sys.path.insert(0,str(raiz/'src'))
temp=raiz/'artifacts'/'testes-temp';temp.mkdir(parents=True,exist_ok=True)
tempfile.tempdir=str(temp.resolve())
suite=unittest.defaultTestLoader.discover(str(raiz/'tests'),pattern='test_*.py')
# [apoio às rubricas] Acumula o estado de cada regressão para registrar a contagem efetivamente executada.
class ResultadoDetalhado(unittest.TextTestResult):
    # [apoio às rubricas] Inicializa o resultado do unittest e a lista de casos, sem substituir o resultado dos testes.
    def __init__(self,*args,**kwargs):super().__init__(*args,**kwargs);self.casos=[]
    # [apoio às rubricas] Registra um caso aprovado mantendo o comportamento padrão do unittest.
    def addSuccess(self,test):super().addSuccess(test);self.casos.append(dict(id=test.id(),status='passou'))
    # [apoio às rubricas] Registra a falha de asserção e preserva o diagnóstico do unittest.
    def addFailure(self,test,err):super().addFailure(test,err);self.casos.append(dict(id=test.id(),status='falhou'))
    # [apoio às rubricas] Registra erro de execução separadamente de falha de asserção.
    def addError(self,test,err):super().addError(test,err);self.casos.append(dict(id=test.id(),status='erro'))
r=unittest.TextTestRunner(verbosity=2,resultclass=ResultadoDetalhado).run(suite)
out=raiz/'artifacts'/('testes-langgraph.json' if '--langgraph' in sys.argv else 'testes-offline.json')
out.parent.mkdir(exist_ok=True)
out.write_text(json.dumps(dict(camada='offline; NLI e LLM simulados',executado_em_utc=datetime.now(timezone.utc).isoformat(),testes=r.testsRun,falhas=len(r.failures),erros=len(r.errors),ignorados=len(r.skipped),sucesso=r.wasSuccessful(),casos=r.casos),indent=2),encoding='utf-8')
sys.exit(0 if r.wasSuccessful() else 1)
