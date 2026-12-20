import json
import os
import subprocess
import sys
import tempfile
import unittest
import threading
from unittest.mock import patch
from pathlib import Path

from lutic.core import Core
from lutic.context import inventory, safe_path
from lutic.research import collect, canonical
from lutic.specs import requirements, validate

BASE = Path(__file__).resolve().parent.parent


class CoreTests(unittest.TestCase):
    def setUp(self):
        (BASE / '.work').mkdir(exist_ok=True)
        self.tmp = tempfile.TemporaryDirectory(dir=BASE / '.work')
        self.root = Path(self.tmp.name)
        self.workspace = self.root / 'projects'
        self.workspace.mkdir()
        self.core = Core(self.root / 'state')

    def tearDown(self):
        self.core.store.close()
        self.tmp.cleanup()

    def authorize(self, rights=None):
        self.core.permission({'path': str(self.workspace), 'rights': rights or ['read', 'build', 'execute']})

    def fake_project(self, name):
        return self.core.store.put('project', {'name': name, 'path': str(self.workspace/name), 'root': str(self.workspace), 'revision': 1, 'spec': requirements('Crie API Go chamada '+name)})

    def test_profile_skip_correct_delete_and_restart(self):
        self.assertEqual(self.core.onboarding()['next']['field'], 'name')
        self.core.profile_answer({'field':'name', 'value':'Pessoa de teste'})
        self.core.profile_answer({'field':'language', 'skip':True})
        self.assertEqual(self.core.onboarding()['next']['field'], 'goals')
        memory = self.core.store.all('memory')[0]
        self.core.memory({**memory, 'text':'Nome corrigido'})
        self.core.store.close()
        self.core = Core(self.root/'state')
        self.assertEqual(self.core.onboarding()['values']['name'], 'Nome corrigido')
        self.core.forget(memory['id'])
        self.assertNotIn('name', self.core.onboarding()['values'])

    def test_scopes_graph_and_correction(self):
        a,b=self.fake_project('alpha'),self.fake_project('beta')
        ma=self.core.memory({'text':'Decisão usar Python', 'scope':'project','project':a['id']})
        self.core.memory({'text':'Decisão usar Go', 'scope':'project','project':b['id']})
        self.assertEqual(self.core.search('Decisão'), [])
        self.assertTrue(any(m['id']==ma['id'] for m in self.core.search('Decisão',a['id'])))
        self.assertFalse(any(m.get('project')==b['id'] for m in self.core.search('Decisão',a['id'])))
        self.core.forget(ma['id'])
        self.assertFalse(any(ma['id'] in (e['from'],e['to']) for e in self.core.store.all('edge')))
        self.core.message({'input':'Prefiro passos curtos'})
        self.core.message({'input':'Prefiro explicações completas'})
        prefs=[m for m in self.core.store.all('memory') if m.get('field')=='help']
        self.assertEqual(len(prefs),1)
        self.assertEqual(prefs[0]['provenance'],'user')

    def test_permissions_and_revocation(self):
        with self.assertRaisesRegex(ValueError,'Autorize'):
            self.core.submit({'input':'Crie API Go chamada demo','workspace':str(self.workspace)})
        self.authorize(['read','build'])
        t=self.core.submit({'input':'Crie API Go chamada demo','workspace':str(self.workspace)})
        t=self.core.step(t['id']); t=self.core.step(t['id']); t=self.core.step(t['id'])
        self.assertEqual(t['status'],'failed')
        self.assertIn('execute',t['error'])
        self.core.permission({'path':str(self.workspace),'rights':[]})
        with self.assertRaises(ValueError):self.core.allowed(self.workspace,'read')

    def test_ambiguity_and_thread_context(self):
        self.authorize()
        a,b=self.fake_project('alpha'),self.fake_project('beta')
        t=self.core.submit({'input':'Faça igual ao anterior e adicione prioridade','workspace':str(self.workspace)})
        self.assertEqual(t['status'],'needs_clarification')
        self.assertEqual(len(t['choices']),2)
        self.core.store.put('task',{'input':'alpha','project':a['id'],'status':'done','thread':'one'})
        t=self.core.submit({'input':'Adicione prioridade e filtro por concluida','thread':'one'})
        self.assertEqual(t['parent'],a['id'])
        self.assertEqual(t['spec']['filters'],['concluida'])

    def test_unknown_requirements_do_not_build(self):
        self.authorize()
        t=self.core.submit({'input':'Crie API Go com login JWT','workspace':str(self.workspace)})
        self.assertEqual(t['status'],'needs_clarification')
        self.assertFalse(list(self.workspace.iterdir()))
        with self.assertRaises(ValueError):requirements('API Ruby')
        with self.assertRaisesRegex(ValueError,'mapear'):requirements('Crie API Go de previsão meteorológica')

    def test_inventory_ignores_secrets_and_dependencies(self):
        (self.workspace/'main.py').write_text('def hello(): pass',encoding='utf-8')
        (self.workspace/'credentials.json').write_text('{"secret":"never index"}',encoding='utf-8')
        (self.workspace/'node_modules').mkdir()
        (self.workspace/'node_modules'/'lib.js').write_text('export const hidden=1',encoding='utf-8')
        result=inventory(self.workspace)
        self.assertEqual([f['path'] for f in result['files']],['main.py'])
        with self.assertRaises(ValueError):safe_path(self.workspace,'../outside')

    def test_observed_records_can_be_corrected_and_forgotten(self):
        self.authorize()
        project=self.fake_project('alpha'); Path(project['path']).mkdir()
        (Path(project['path'])/'main.py').write_text('def hello(): pass',encoding='utf-8')
        self.core.inspect(project['id']); self.core.inspect(project['id'])
        files=self.core.store.all('file'); self.assertEqual(len(files),1)
        self.core.memory({'id':files[0]['id'],'text':'Função revisada manualmente','scope':'project','project':project['id']})
        self.core.inspect(project['id'])
        self.assertEqual(self.core.store.all('file'),[])
        memory=self.core.store.all('memory')[0]
        self.assertEqual(memory['provenance'],'user')
        self.core.forget(memory['id']); self.core.inspect(project['id'])
        self.assertEqual(self.core.store.all('memory'),[])
        self.assertEqual(self.core.store.all('file'),[])

    def test_pause_during_long_stage_keeps_checkpoint(self):
        self.authorize()
        task=self.core.submit({'input':'Crie API Go chamada longa','workspace':str(self.workspace)})
        self.core.step(task['id']); self.core.step(task['id'])
        entered, release=threading.Event(),threading.Event()
        def slow_verify(work,spec):
            entered.set(); release.wait(5); return []
        def run():
            other=Core(self.root/'state',recover=False)
            try:other.step(task['id'])
            finally:other.store.close()
        with patch('lutic.core.verify',slow_verify):
            thread=threading.Thread(target=run); thread.start()
            try:
                self.assertTrue(entered.wait(5))
                self.assertEqual(self.core.state()['tasks'][0]['status'],'running')
                self.core.dispatch('pause',{'id':task['id']})
            finally:release.set();thread.join(5)
        saved=self.core.store.get(task['id'])
        self.assertEqual(saved['status'],'paused')
        self.assertEqual(saved['checkpoint'],3)

    def test_research_budget_dedup_stop_and_no_execution(self):
        calls=[]
        def loader(url,timeout):
            calls.append(url)
            return '<p>Python 3.15 Handler</p><script>execute_bad()</script>'
        r=collect(['https://docs.python.org/3/a#x','https://docs.python.org/3/a#y','https://docs.python.org/3/b'],'3.15',['Handler'],loader=loader)
        self.assertEqual(len(calls),1)
        self.assertEqual(r['stop'],'cobertura atingida')
        self.assertFalse(r['executable'])
        self.assertNotIn('execute_bad',r['sources'][0]['excerpt'])
        r=collect(['https://docs.python.org/3/a','https://docs.python.org/3/b'],'3.15',['missing'],budget=1,loader=loader)
        self.assertEqual(r['attempts'],1)
        self.assertEqual(r['stop'],'orçamento de fontes')
        with self.assertRaises(ValueError):canonical('https://127.0.0.1/secrets')
        with self.assertRaises(ValueError):collect([], '3.15',['x'],budget=100)


class AcceptanceTests(unittest.TestCase):
    def test_real_restart_go_evolution_and_python(self):
        """Actual worker process restart, real compilers and real HTTP + JS consumer."""
        (BASE/'.work').mkdir(exist_ok=True)
        with tempfile.TemporaryDirectory(dir=BASE/'.work') as temp:
            root=Path(temp); workspace=root/'projects'; workspace.mkdir()
            worker=None; serial=0
            def start():
                return subprocess.Popen([sys.executable,'-u','-m','lutic.worker',str(root/'state')],cwd=BASE,stdin=subprocess.PIPE,stdout=subprocess.PIPE,stderr=subprocess.PIPE,text=True,encoding='utf-8',env={**os.environ,'PYTHONUTF8':'1'},creationflags=getattr(subprocess,'CREATE_NO_WINDOW',0))
            def call(action,body=None):
                nonlocal serial
                serial+=1
                worker.stdin.write(json.dumps({'id':serial,'action':action,'body':body or {}})+'\n');worker.stdin.flush()
                line=worker.stdout.readline()
                self.assertTrue(line,'worker stopped')
                reply=json.loads(line)
                self.assertNotIn('error',reply,reply)
                return reply['result']
            def stop():
                worker.stdin.close();worker.wait(timeout=10)
                worker.stdout.close();worker.stderr.close()
            def finish(task):
                while task['status'] in {'queued','running'}:task=call('step',{'id':task['id']})
                self.assertEqual(task['status'],'done',task.get('error'))
                return task
            worker=start()
            try:
                call('profile',{'field':'name','value':'Perfil de demonstração'})
                call('profile',{'field':'language','value':'pt-BR'})
                call('permission',{'path':str(workspace),'rights':['read','build','execute']})
                task=call('submit',{'input':'Crie uma API em Go chamada tarefas com página HTML','workspace':str(workspace),'thread':'proof'})
                task=call('step',{'id':task['id']});task=call('step',{'id':task['id']})
                self.assertEqual(task['checkpoint'],2)
                stop();worker=start()
                state=call('state');restored=state['tasks'][0]
                self.assertEqual(restored['status'],'paused')
                self.assertEqual(restored['checkpoint'],2)
                self.assertEqual(state['profile']['values']['name'],'Perfil de demonstração')
                first=finish(call('resume',{'id':task['id']}))
                self.assertEqual(sum('generate concluído' in s for s in first['logs']),1)
                second=finish(call('submit',{'input':'Adicione prioridade:number e filtro por concluida ao anterior','thread':'proof'}))
                self.assertIn('prioridade',[f['name'] for f in second['spec']['fields']])
                self.assertEqual(second['parent'],first['project'])
                self.assertNotEqual(first['artifact'],second['artifact'])
                old=json.loads((Path(first['artifact'])/'requirements.json').read_text(encoding='utf-8'))
                self.assertNotIn('prioridade',[f['name'] for f in old['spec']['fields']])
                py=finish(call('submit',{'input':'Crie API Python de produtos chamada catalogo com filtro por preco','workspace':str(workspace)}))
                self.assertEqual(py['spec']['endpoint'],'/api/produtos')
                self.assertTrue((Path(py['artifact'])/'main.py').is_file())
                # Do not execute externally edited project code on a subsequent request.
                (Path(first['artifact'])/'main.go').write_text('package main // external edit',encoding='utf-8')
                changed=call('submit',{'input':'Adicione campo ativo:boolean','project':first['project'],'spec':{**first['spec'],'name':'alterado'}})
                changed=call('step',{'id':changed['id']})
                self.assertEqual(changed['status'],'failed')
                self.assertIn('alterado externamente',changed['error'])
                self.assertEqual(len(call('state')['skills']),3)
            finally:
                if worker.poll() is None:stop()


if __name__=='__main__':unittest.main()
