"""Composition of reviewed components; no downloaded code or project scripts."""
import html
import json
from pathlib import Path
from .specs import acceptance, validate

COMPONENTS = Path(__file__).parent / "components"


class APIExtension:
    def __init__(self, language):
        self.language = language

    def render(self, spec):
        spec = validate(spec)
        raw = json.dumps(spec, ensure_ascii=False)
        fields = []
        for f in spec["fields"]:
            kind = {"string": "text", "number": "number", "boolean": "checkbox"}[f["type"]]
            required = " required" if f["required"] and kind != "checkbox" else ""
            fields.append(f'<label>{f["name"]}<input name="{f["name"]}" type="{kind}" step="any"{required}></label>')
        filters = ''.join(f'<label>Filtrar {f}<input name="{f}" placeholder="Valor exato; vazio = todos"></label>' for f in spec["filters"])
        files = {
            "index.html": '<!doctype html><html lang="pt-BR"><meta charset="utf-8"><meta name="viewport" content="width=device-width,initial-scale=1"><title>' + html.escape(spec["title"]) + '</title><link rel="stylesheet" href="/style.css"><main><h1>' + html.escape(spec["title"]) + '</h1><p>API local · dados em memória; reiniciar esvazia os registros.</p><form id="create">' + ''.join(fields) + '<button>Adicionar</button></form><form id="filters">' + filters + '<button>Atualizar lista</button></form><p id="status" role="status"></p><ul id="items"></ul></main><script src="/app.js"></script></html>',
            "app.js": (COMPONENTS / "client.js.txt").read_text(encoding="utf-8").replace("__SPEC__", raw),
            "style.css": 'body{font:16px system-ui;background:#121925;color:#eef2ff;margin:0}main{max-width:850px;margin:5vh auto;padding:24px}form{display:flex;gap:16px;flex-wrap:wrap;background:#202b3b;padding:20px;border-radius:14px;margin:18px 0}label{display:grid;gap:8px}input,button{font:inherit;padding:10px;border-radius:6px;border:1px solid #778}button{background:#a5b4fc;color:#121925;cursor:pointer}li{padding:12px}input[type=checkbox]{height:22px}#status{color:#b4c8e8}',
            "requirements.json": json.dumps({"spec": spec, "acceptance": acceptance(spec)}, ensure_ascii=False, indent=2),
        }
        if self.language == "go":
            files.update({"go.mod": "module lutic.local/" + spec["name"] + "\n\ngo 1.22\n", "main.go": (COMPONENTS / "api.go.txt").read_text(encoding="utf-8").replace("__SPEC__", json.dumps(raw, ensure_ascii=False)), "main_test.go": (COMPONENTS / "api_test.go.txt").read_text(encoding="utf-8")})
        else:
            files["main.py"] = (COMPONENTS / "api.py.txt").read_text(encoding="utf-8").replace("__SPEC__", repr(raw))
        files["README.md"] = '# ' + spec["title"] + '\n\nAPI local com página consumidora.\n\nIniciar: `' + ('go run .' if self.language == 'go' else 'python main.py') + '`. Abra http://127.0.0.1:8080. Configure PORT para outra porta.\n\nDados ficam em memória; sem autenticação, destinado a uso local. Dependências: somente bibliotecas padrão.\n\n## Aceitação\n\n' + '\n'.join('- ' + a for a in acceptance(spec)) + '\n'
        return files


# Extensions must be registered in reviewed local source. No dynamic imports from pages/paths.
EXTENSIONS = {name: APIExtension(name) for name in ("go", "python")}


def render(spec):
    return EXTENSIONS[spec["language"]].render(spec)
