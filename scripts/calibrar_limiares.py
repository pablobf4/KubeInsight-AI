"""Inspeção reproduzível dos limiares usando só o split de calibração.

Empate preserva a política previamente fixada. Não diminui limiar para aprovar
exemplo, não calibra probabilidades e não acessa casos do split de teste.
"""
import json
from pathlib import Path
raiz=Path(__file__).resolve().parents[1]
rel=json.loads((raiz/'artifacts/integracoes.json').read_text(encoding='utf-8'))['nli']
casos=rel['calibracao']['casos'];curva=[]
for limiar in [.90,.95,.975,.99,.995]:
    for contradicao in [.01,.025,.05]:
        fs=fb=0
        for c in casos:
            e=c['escores'];aprova=e['entailment']>=limiar and e['contradiction']<=contradicao
            fs+=int(aprova and c['rotulo']!='entailment');fb+=int(not aprova and c['rotulo']=='entailment')
        curva.append(dict(limiar=limiar,max_contradicao=contradicao,falsos_suportes=fs,falsos_bloqueios=fb))
escolha=min(curva,key=lambda c:(c['falsos_suportes'],c['falsos_bloqueios'],abs(c['limiar']-.90)+abs(c['max_contradicao']-.05)))
out=dict(status='inspecao_experimental_executada',split_usado='calibracao',n=len(casos),revision=rel['revision'],politica_escolhida=escolha,
         probabilidades_calibradas=False,revisao_independente='pendente',limite='Amostra pequena; não certifica generalização no domínio.',curva=curva)
(raiz/'artifacts/calibracao-limiares.json').write_text(json.dumps(out,ensure_ascii=False,indent=2),encoding='utf-8')
print(json.dumps({k:v for k,v in out.items() if k!='curva'},ensure_ascii=False))
