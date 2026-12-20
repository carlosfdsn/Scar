"""A finite, inspectable PT-BR intent grammar plus typed project requirements."""
import copy
import re
from .context import norm

SUPPORTED = "APIs locais Go/Python com coleção JSON em memória, campos string/number/boolean, inclusão, listagem e filtros; página HTML/CSS/JS consumidora."


def validate(spec):
    spec = copy.deepcopy(spec)
    if spec.get("language") not in {"go", "python"}:
        raise ValueError("Extensão não disponível. " + SUPPORTED)
    if not re.fullmatch(r"[a-z][a-z0-9-]{0,39}", spec.get("name", "")):
        raise ValueError("Nome: use letras minúsculas, números e hífen, até 40 caracteres.")
    if not re.fullmatch(r"/api/[a-z][a-z0-9_-]{0,39}", spec.get("endpoint", "")):
        raise ValueError("Endpoint esperado: /api/nome.")
    fields = spec.get("fields", [])
    if not 1 <= len(fields) <= 12:
        raise ValueError("Informe entre 1 e 12 campos.")
    seen = set()
    for f in fields:
        name = f.get("name", "")
        if not re.fullmatch(r"[a-z][a-z0-9_]{0,30}", name) or name in {"id", "__proto__", "constructor", "prototype"} or name in seen:
            raise ValueError("Campo inválido ou duplicado: " + name)
        if f.get("type") not in {"string", "number", "boolean"}:
            raise ValueError("Tipo de campo não suportado.")
        f["required"] = bool(f.get("required", True))
        seen.add(name)
    spec["filters"] = list(dict.fromkeys(spec.get("filters", [])))
    if any(f not in seen for f in spec["filters"]):
        raise ValueError("O filtro precisa corresponder a um campo.")
    spec["title"] = str(spec.get("title", spec["name"]))[:100]
    spec["storage"] = "memory"
    return spec


def requirements(text, prior=None):
    s = norm(text)
    unsupported = re.search(r"\b(login|autenticacao|jwt|oauth|postgres|mysql|sqlite|persistencia|persistente|pagamento|websocket|docker|upload|delete|excluir|remover|editar registros)\b", s)
    if unsupported:
        raise ValueError("Falta uma extensão validada para: " + unsupported[0] + ". " + SUPPORTED)
    language = "go" if re.search(r"\bgo\b|golang", s) else "python" if "python" in s else None
    if not prior and not language:
        raise ValueError("Escolha Go ou Python para a API. " + SUPPORTED)
    spec = copy.deepcopy(prior) if prior else {"name": "meu-projeto", "language": language, "endpoint": "/api/tarefas", "title": "Minhas tarefas", "fields": [{"name": "titulo", "type": "string", "required": True}, {"name": "concluida", "type": "boolean", "required": False}], "filters": []}
    if language:
        spec["language"] = language
    name = re.search(r"(?:chamad[oa]|nomead[oa]|nome)\s+([a-z][a-z0-9-]*)", s)
    if name:
        spec["name"] = name[1]
    endpoint = re.search(r"/api/[a-z][a-z0-9_-]*", s)
    if "produto" in s and not prior:
        spec.update(endpoint="/api/produtos", title="Catálogo de produtos", fields=[{"name": "nome", "type": "string", "required": True}, {"name": "preco", "type": "number", "required": True}])
    if endpoint:
        spec["endpoint"] = endpoint[0]
    declared = re.findall(r"(?:campo\s+)?([a-z][a-z0-9_]*)\s*:\s*(string|number|boolean|texto|numero|booleano)\b", s)
    if declared and not prior:
        spec["fields"] = []
    for name, kind in declared:
        kind = {"texto": "string", "numero": "number", "booleano": "boolean"}.get(kind, kind)
        spec["fields"] = [f for f in spec["fields"] if f["name"] != name] + [{"name": name, "type": kind, "required": True}]
    if "prioridade" in s and not any(f["name"] == "prioridade" for f in spec["fields"]):
        spec["fields"].append({"name": "prioridade", "type": "number", "required": True})
    if "filtro" in s or "filtr" in s:
        filter_text = re.split(r"\b(?:filtros?|filtr\w*)\s*(?:por|de|em)?\s*", s, maxsplit=1)[-1]
        mentioned = [f["name"] for f in spec["fields"] if f["name"] in filter_text or (f["name"] == "concluida" and "concluid" in filter_text)]
        if not mentioned:
            raise ValueError("Qual campo deve ser usado como filtro?")
        spec["filters"] = list(dict.fromkeys(spec["filters"] + mentioned))
    # Fail closed on unmapped requirements instead of silently delivering a task-list app.
    vocabulary = set(('a o as os um uma de da do das dos em com e para por no na ao que eu voce quero preciso por favor '
                      'crie criar cria gere gerar monte montar construa construir desenvolva desenvolver faca faz igual '
                      'api apis backend servico web go golang python html css js javascript pagina interface frontend '
                      'chamada chamado nome nomeada nomeado projeto sistema aplicacao app tarefas tarefa produtos produto '
                      'lista listagem colecao cadastro formulario json dados memoria local endpoint rota '
                      'adicione adicionar altere alterar mude mudar evolua evoluir inclua incluir agora anterior mesmo nessa nele '
                      'campo campos filtro filtros filtrar concluida concluidas concluido concluidos conclusao prioridade '
                      'string texto number numero boolean booleano obrigatorio obrigatoria titulo nome preco '
                      'get post teste testes funcionando realmente consome consumir consumo uma').split())
    vocabulary.update(f['name'] for f in spec['fields'])
    vocabulary.update(spec['name'].split('-'))
    vocabulary.update(spec['endpoint'].split('/'))
    unknown = set(re.findall(r'[a-z][a-z0-9_]*', s)) - vocabulary
    if unknown:
        raise ValueError('Não consegui mapear estes requisitos: ' + ', '.join(sorted(unknown)) + '. Informe campos tipados e endpoint ou use o contrato estruturado. ' + SUPPORTED)
    return validate(spec)


def acceptance(spec):
    return ["GET " + spec["endpoint"] + " retorna coleção JSON vazia inicialmente", "POST valida tipos/campos obrigatórios, retorna 201 e id; GET inclui o registro", "Campos desconhecidos e JSON inválido retornam 400", "Métodos não suportados retornam 405", "HTML usa app.js; formulário envia JSON à API e renderiza os dados retornados"] + ["GET aceita filtro exato por " + f for f in spec["filters"]]
