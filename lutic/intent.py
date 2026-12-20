"""Small PT-BR classifier with inspectable evidence and contextual follow-ups.

This is a finite local classifier, not unrestricted semantic understanding.
"""
import math
import re
from .context import norm, terms

EXAMPLES = {
    "builder": ["crie uma api em go com pagina html", "construa um backend python", "monte um servico web em go", "desenvolva uma api de produtos", "adicione um campo e filtro ao anterior", "faz igual ao anterior"],
    "memory": ["lembre que prefiro respostas curtas", "memorize esta decisao", "aprenda que o projeto usa python", "prefiro passos curtos"],
    "recall": ["mostre memorias", "recupere decisoes do projeto", "o que voce lembra", "busque local arquivos"],
    "inspect": ["analise os arquivos", "diagnostique o projeto", "liste arquivos da pasta"],
}


def classify(text, has_project=False):
    s, query = norm(text), terms(text)
    scored = []
    for intent, examples in EXAMPLES.items():
        best = max(len(query & terms(e)) / math.sqrt(max(1,len(query)*len(terms(e)))) for e in examples)
        scored.append((best, intent))
    scored.sort(reverse=True)
    score, intent = scored[0]
    reference = bool(re.search(r"anterior|mesmo projeto|nele|nessa api", s))
    if reference and has_project:
        intent, score = "builder", max(score,.75)
    if re.search(r"\b(api|backend|golang)\b", s) and re.search(r"crie|criar|monte|quero|construa|desenvolva|adicione|altere", s):
        intent, score = "builder", max(score,.8)
    if not reference and re.match(r"^(o que e|explique|qual a diferenca)",s):
        intent, score = "unknown", 0
    return {"intent": intent if score >= .35 else "unknown", "score": round(score,3), "reference": reference, "contextUsed": reference and has_project, "alternatives": [{"intent": i,"score":round(v,3)} for v,i in scored[:2]]}
