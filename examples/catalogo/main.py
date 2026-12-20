"""Local API generated from requirements; records live only in memory."""
import json
import os
from http.server import BaseHTTPRequestHandler, HTTPServer
from pathlib import Path
from urllib.parse import urlsplit, parse_qs

SPEC = json.loads('{"name": "catalogo", "language": "python", "endpoint": "/api/produtos", "title": "Catálogo de produtos", "fields": [{"name": "nome", "type": "string", "required": true}, {"name": "preco", "type": "number", "required": true}], "filters": ["preco"], "storage": "memory"}')
ROWS = []


def validate(row):
    if not isinstance(row, dict) or set(row) - {f['name'] for f in SPEC['fields']}:
        raise ValueError('Campos inválidos')
    for f in SPEC['fields']:
        if f['name'] not in row:
            if f['required']:
                raise ValueError('Campo obrigatório: ' + f['name'])
            continue
        value = row[f['name']]
        valid = {'string': isinstance(value, str) and bool(value.strip()) if isinstance(value, str) else False,
                 'number': type(value) in (int, float), 'boolean': type(value) is bool}[f['type']]
        if not valid:
            raise ValueError('Tipo inválido: ' + f['name'])
    return row


class Handler(BaseHTTPRequestHandler):
    def send(self, code, data, mime='application/json; charset=utf-8'):
        body = data if isinstance(data, bytes) else json.dumps(data, ensure_ascii=False, allow_nan=False).encode()
        self.send_response(code)
        self.send_header('Content-Type', mime)
        self.send_header('Content-Length', str(len(body)))
        self.end_headers()
        self.wfile.write(body)

    def do_GET(self):
        url = urlsplit(self.path)
        if url.path == SPEC['endpoint']:
            query = parse_qs(url.query, keep_blank_values=True)
            if set(query) - set(SPEC['filters']):
                return self.send(400, {'error': 'Filtro desconhecido'})
            def value(v):
                return str(v).lower() if isinstance(v, bool) else str(v)
            return self.send(200, [r for r in ROWS if all(value(r.get(k)) == v[0] for k, v in query.items())])
        file = {'/': ('index.html', 'text/html; charset=utf-8'), '/app.js': ('app.js', 'text/javascript; charset=utf-8'), '/style.css': ('style.css', 'text/css; charset=utf-8')}.get(url.path)
        if file:
            return self.send(200, (Path(__file__).parent / file[0]).read_bytes(), file[1])
        self.send(404, {'error': 'Não encontrado'})

    def do_POST(self):
        if self.path != SPEC['endpoint']:
            return self.send(404, {'error': 'Não encontrado'})
        try:
            size = int(self.headers.get('Content-Length', '0'))
            if not 0 < size <= 65536:
                raise ValueError('Tamanho inválido')
            row = validate(json.loads(self.rfile.read(size), parse_constant=lambda s: (_ for _ in ()).throw(ValueError('Número inválido'))))
            row['id'] = len(ROWS) + 1
            ROWS.append(row)
            self.send(201, row)
        except (ValueError, TypeError) as exc:
            self.send(400, {'error': str(exc)})

    def do_DELETE(self):
        self.send(405, {'error': 'Método não suportado'})

    do_PUT = do_PATCH = do_DELETE


if __name__ == '__main__':
    server = HTTPServer(('127.0.0.1', int(os.environ.get('PORT', '8080'))), Handler)
    print('API: http://127.0.0.1:' + str(server.server_port), flush=True)
    server.serve_forever()
