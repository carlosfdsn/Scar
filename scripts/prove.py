"""Reproducible acceptance with real worker restart and delivered example projects.

Run from the repository: python -m scripts.prove
Uses a fictional demonstration profile, never inferred personal data.
"""
import json
import os
import subprocess
import sys
import argparse
from pathlib import Path

BASE = Path(__file__).resolve().parent.parent


def main():
    parser = argparse.ArgumentParser()
    parser.add_argument('--output', default='examples')
    parser.add_argument('--state', default='.lutic/proof')
    options = parser.parse_args()
    root = (BASE / options.output).resolve()
    state = (BASE / options.state).resolve()
    if not root.is_relative_to(BASE) or not state.is_relative_to(BASE):
        raise SystemExit('Use pastas dentro do repositório para a demonstração.')
    root.mkdir(parents=True,exist_ok=True)
    if any((root / name).exists() for name in ('tarefas','tarefas-r2','catalogo')):
        raise SystemExit('Exemplos já existem. Use tests/test_core.py para repetir em pastas temporárias sem substituí-los.')
    def start():
        return subprocess.Popen([sys.executable, '-u', '-m', 'lutic.worker', str(state)], cwd=BASE, stdin=subprocess.PIPE, stdout=subprocess.PIPE, text=True, encoding='utf-8', env={**os.environ, 'PYTHONUTF8':'1'}, creationflags=getattr(subprocess,'CREATE_NO_WINDOW',0))
    worker = start()
    def call(action, body=None):
        worker.stdin.write(json.dumps({'id':1,'action':action,'body':body or {}})+'\n'); worker.stdin.flush()
        reply = json.loads(worker.stdout.readline())
        if 'error' in reply: raise RuntimeError(reply['error'])
        return reply['result']
    def stop():
        worker.stdin.close(); worker.wait(timeout=10); worker.stdout.close()
    def finish(task):
        while task['status'] in {'queued','running'}:
            print(task['input'] + ' · etapa ' + str(task['checkpoint']+1), flush=True)
            task = call('step', {'id':task['id']})
        if task['status'] != 'done': raise RuntimeError(task.get('error',task['status']))
        return task
    try:
        for field, value in [('name','Perfil de demonstração'),('language','pt-BR'),('goals','Validar o LUTIC Builder'),('projects','API de tarefas e catálogo'),('help','Mostrar resultados e testes em poucas linhas')]:
            call('profile',{'field':field,'value':value})
        call('permission',{'path':str(root),'rights':['read','build','execute']})
        task = call('submit',{'input':'Crie uma API em Go chamada tarefas com página HTML','workspace':str(root),'thread':'proof'})
        task = call('step',{'id':task['id']}); task = call('step',{'id':task['id']})
        stop(); worker = start()
        restored = call('state')['tasks'][0]
        assert restored['status']=='paused' and restored['checkpoint']==2
        first = finish(call('resume',{'id':task['id']}))
        second = finish(call('submit',{'input':'Adicione prioridade:number e filtro por concluida ao anterior','thread':'proof'}))
        third = finish(call('submit',{'input':'Crie API Python de produtos chamada catalogo com filtro por preco','workspace':str(root)}))
        report = {'profile':call('state')['profile'],'restart':{'checkpoint':restored['checkpoint'],'status':restored['status'],'newProcess':True},'tasks':[first,second,third], 'limitations':['Perfil fictício, não configura identidade do usuário.','Coleções em memória.','Teste JS usa adaptador DOM mínimo e API real; não substitui um navegador completo.','Diretório/processo isolado, não VM.']}
        (BASE/'docs'/'proof.json').write_text(json.dumps(report,ensure_ascii=False,indent=2),encoding='utf-8')
        print('Prova concluída. Projetos em '+str(root.relative_to(BASE))+'; evidências em docs/proof.json.',flush=True)
    finally:
        if worker.poll() is None:stop()


if __name__=='__main__':main()
