from pathlib import Path
from types import SimpleNamespace
import json
import sqlite3
import time
import zipfile
import threading

import pytest

from app.automations import AutomationStore
from app.content_search import ContentSearch
from app.context import snapshot
from app.engine import split_chain, normalize_command
from app.extensions import Extensions
from app.knowledge import Knowledge
from app.memory import MemoryStore
from app.planning import Planner
from app.script_runner import prepare, execute
from app.timeline import Timeline
from skills.todo import TodoStore


@pytest.fixture
def sandbox(tmp_path):
    root=tmp_path/'workspace';root.mkdir();root=root.resolve()
    def allowed(path):
        path=Path(path).resolve()
        if root != path and root not in path.parents:
            raise ValueError('Outside allowed roots.')
        return path
    settings=SimpleNamespace(allowed=allowed)
    return root,settings


def test_fts_documents_updates_and_optout(tmp_path,sandbox):
    root,settings=sandbox
    (root/'code.py').write_text('def árvore(): pass',encoding='utf-8')
    (root/'password.txt').write_text('sensitive needle',encoding='utf-8')
    with zipfile.ZipFile(root/'document.docx','w') as archive:
        archive.writestr('word/document.xml','<document><p>document needle</p></document>')
    from openpyxl import Workbook
    workbook=Workbook();workbook.active['A1']='spreadsheet needle';workbook.save(root/'table.xlsx')
    from pypdf import PdfWriter
    from pypdf.generic import NameObject, DictionaryObject, DecodedStreamObject
    writer=PdfWriter();page=writer.add_blank_page(width=200,height=200)
    font=DictionaryObject({NameObject('/Type'):NameObject('/Font'),NameObject('/Subtype'):NameObject('/Type1'),NameObject('/BaseFont'):NameObject('/Helvetica')})
    page[NameObject('/Resources')]=DictionaryObject({NameObject('/Font'):DictionaryObject({NameObject('/F1'):writer._add_object(font)})})
    stream=DecodedStreamObject();stream.set_data(b'BT /F1 12 Tf 10 10 Td (pdf needle) Tj ET');page[NameObject('/Contents')]=writer._add_object(stream)
    writer.write(root/'document.pdf')
    index=ContentSearch(tmp_path/'content.db',settings)
    assert index.search('needle')==[]
    assert index.add(root)==4
    assert {Path(r['path']).suffix for r in index.search('needle')}=={'.docx','.xlsx','.pdf'}
    assert index.search('arvore')[0]['path'].endswith('code.py')
    (root/'code.py').write_text('replacement',encoding='utf-8');index.upsert(root/'code.py')
    assert index.search('arvore')==[] and index.search('replacement')
    assert not index.search('sensitive')
    index.remove_root(root)
    assert index.search('needle')==[]


def test_script_requires_approval_and_hash_pin(tmp_path,sandbox):
    root,settings=sandbox
    target=root/'worked';script=root/'script.py'
    script.write_text('from pathlib import Path\nPath("worked").write_text("ok")',encoding='utf-8')
    state=SimpleNamespace(event=lambda *a:None,lock=threading.RLock(),pending={})
    store=AutomationStore(tmp_path/'jobs.db',settings,SimpleNamespace(),state)
    with pytest.raises(ValueError):store.save('RPA','script',str(script),'manual','')
    job=store.save('RPA','script',str(script),'manual','',approve_script=True)
    store.run_now(job);assert store.tick();assert target.read_text()=='ok'
    script.write_text('raise RuntimeError("changed")',encoding='utf-8')
    store.run_now(job);assert store.tick();assert store.list()['runs'][0]['status']=='failed'
    assert 'changed' in store.list()['runs'][0]['detail'].lower()


def test_plan_backup_persistence_and_verification(tmp_path,sandbox):
    root,settings=sandbox
    project=root/'project';project.mkdir();(project/'main.txt').write_text('hello')
    def make_backup(path,backup):
        target=root/'backup.zip'
        with zipfile.ZipFile(target,'w') as archive:archive.write(project/'main.txt','main.txt')
        return {'ok':True,'path':str(target),'message':'created'}
    actions=SimpleNamespace(zip=make_backup)
    planner=Planner(tmp_path/'plans.db',settings,actions)
    plan=planner.create('backup',project)
    assert plan['status']=='ready'
    finished=planner.execute(plan['id'])
    assert finished['status']=='done' and finished['history'][-1]['step']=='verify_backup'
    assert Planner(tmp_path/'plans.db',settings,actions).get(plan['id'])['status']=='done'
    with pytest.raises(ValueError):planner.create('unknown',project)


def test_extension_permissions_and_no_code(tmp_path,sandbox):
    root,settings=sandbox
    events=[];actions=SimpleNamespace(status=lambda:{'ok':True,'message':'ready'})
    store=Extensions(tmp_path/'ext.db',settings,actions,SimpleNamespace(event=lambda *args:events.append(args)))
    manifest={'name':'daily-status','description':'Status','steps':[{'action':'status'},{'action':'notify','argument':'done'}]}
    item=store.create(manifest)
    assert not item['enabled']
    with pytest.raises(ValueError):store.execute(item['name'])
    with pytest.raises(ValueError):store.approve(item['name'],['status'],True)
    store.approve(item['name'],['status','notify'],True)
    assert store.execute(item['name'])['ok'] and events==[('timer','done')]
    store.approve(item['name'],[],False)
    with pytest.raises(ValueError):store.execute(item['name'])
    with pytest.raises(ValueError):store.create({'name':'bad','steps':[{'action':'shell','argument':'anything'}]})
    with pytest.raises(ValueError):store.import_github('https://raw.githubusercontent.com/user/repo/main/skill.json')
    store.delete(item['name']);assert not store.list()


def test_memory_scopes_context_and_knowledge_graph(tmp_path,sandbox):
    root,settings=sandbox
    file=root/'main.py';file.write_text('pass')
    folder=root/'src';folder.mkdir();nested=folder/'helper.py';nested.write_text('pass')
    secret=root/'password.txt';secret.write_text('private')
    memory=MemoryStore(tmp_path/'memory.db')
    memory.save('note','personal','topic','topic personal')
    memory.save('note','project','topic','topic project',project_id='p1')
    assert len(memory.search('topic',project_id=''))==1
    assert len(memory.search('topic',project_id='p1'))==1
    memory.save('note','project','topic','topic imported again')
    assert len(memory.search('topic',project_id='p1'))==1
    todo=TodoStore(tmp_path/'todos.db');todo.add('Review project',project_id='p1')
    timeline=Timeline(tmp_path/'timeline.db');timeline.record('find','Project',True,project_id='p1');timeline.record('find','Project',True,project_id='p1')
    projects=SimpleNamespace(lock=threading.RLock(),projects=[{'id':'p1','name':'Project','path':str(root)}],active_id='p1')
    dbpath=tmp_path/'files.db'
    db=sqlite3.connect(dbpath);db.row_factory=sqlite3.Row;db.execute('CREATE TABLE files(path,name,type,modified)');db.executemany('INSERT INTO files VALUES (?,?,?,?)',[(str(p),p.name,'file',time.time()) for p in (file,nested,secret)]);db.commit()
    index=SimpleNamespace(lock=threading.RLock(),_connect=lambda:db,settings=settings)
    graph=Knowledge(tmp_path/'knowledge.db',projects,memory,todo,index,timeline)
    data=graph.refresh();nodes={n['id']:n for n in data['nodes']}
    assert {'root','project','file','note','task','activity'} <= {n['type'] for n in nodes.values()}
    assert any(nodes[e['source']]['type']=='project' and nodes[e['target']]['type']=='task' for e in data['edges'])
    assert sum(n['type']=='activity' for n in nodes.values())==2
    assert not any(n['label']=='password.txt' for n in nodes.values())
    assert any(nodes[e['source']]['label']=='src' and nodes[e['target']]['label']=='helper.py' for e in data['edges'])
    assert all(e['source'] in nodes and e['target'] in nodes for e in data['edges'])
    assert graph.graph()==data
    assert snapshot(projects,todo,timeline)['pending_tasks']==1
    db.close()


def test_quoted_chains_are_not_split_inside_arguments():
    assert split_chain('note "a && b" && status')==['note "a && b"','status']
    assert split_chain("note don't worry && status")==["note don't worry",'status']
    assert normalize_command('minhas tarefas')=='/todo'


def test_event_bus_isolates_listener_errors():
    from app.events import EventBus
    seen=[];errors=[]
    bus=EventBus(lambda topic,exc:errors.append(topic))
    bus.subscribe("file.created",lambda value:(_ for _ in ()).throw(ValueError("broken listener")))
    bus.subscribe("file.created",lambda value:seen.append(value))
    bus.publish("file.created","sample")
    assert seen==["sample"] and errors==["file.created"]


def test_paused_automation_reminder_stays_queued(tmp_path,sandbox):
    root,settings=sandbox
    settings.alerts_paused=True
    events=[]
    state=SimpleNamespace(event=lambda *a:events.append(a),lock=threading.RLock(),pending={})
    store=AutomationStore(tmp_path/"notify.db",settings,SimpleNamespace(),state)
    identifier=store.save("Notification","notify","message","manual","")
    store.run_now(identifier)
    assert not store.tick() and not events
    assert store.list()["runs"][0]["status"]=="queued"
    settings.alerts_paused=False
    assert store.tick() and events==[("timer","message")]
