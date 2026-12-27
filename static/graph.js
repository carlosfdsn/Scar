/* Scar's original lightweight, canvas-based knowledge explorer. D3 supplies physics only. */
const graphDisposers = new Map();
function disposeGraphs(container) {
  for (const [graph,dispose] of graphDisposers) if (container.contains(graph)) dispose();
}

function renderGraph(container, data, options={}) {
  const pt=language==='pt', tr=(p,e)=>pt?p:e;
  const wrap=element('div','', 'graph-card scar-graph'+(options.large?' graph-large':''));
  const toolbar=element('div','','graph-controls');
  const detail=element('div','','graph-detail');
  const status=element('span','','graph-count');
  const graph=data.graph || {};
  const byId=new Map();
  for (const value of (Array.isArray(graph.nodes)?graph.nodes:[])) {
    if (!value || value.id==null) continue;
    const id=String(value.id);
    if (!byId.has(id)) byId.set(id,{...value,id,label:String(value.label??id),type:String(value.type??'other'),degree:0});
  }
  const nodes=[...byId.values()];
  const endpoint=value=>String(typeof value==='object'&&value!==null?value.id:value);
  const unique=new Map();
  for (const edge of (Array.isArray(graph.edges)?graph.edges:[])) {
    const source=endpoint(edge.source),target=endpoint(edge.target);
    if(source===target||!byId.has(source)||!byId.has(target))continue;
    const tag=JSON.stringify([source,target].sort());
    if(unique.has(tag)) {
      if(edge.relation)unique.get(tag).relations.add(String(edge.relation));
      continue;
    }
    unique.set(tag,{source,target,relations:new Set(edge.relation?[String(edge.relation)]:[])});
    byId.get(source).degree++; byId.get(target).degree++;
  }
  const links=[...unique.values()];
  wrap.append(toolbar);
  if(data.download_url) {
    const link=element('a',tr('Baixar vault .zip','Download vault .zip'),'graph-download');
    link.href=data.download_url;link.target='_blank';link.rel='noopener noreferrer';toolbar.append(link);
  }
  container.append(wrap);
  if (!window.d3 || !nodes.length) {
    wrap.append(element('p',nodes.length?tr('Visualização indisponível.','Visualization unavailable.'):tr('Nenhum nó conectado ainda.','No nodes yet.'),'graph-empty'));
    return ()=>{};
  }
  const typeNames={root:tr('Raiz','Root'),project:tr('Projetos','Projects'),folder:tr('Pastas','Folders'),file:tr('Arquivos','Files'),task:tr('Tarefas','Tasks'),note:tr('Notas','Notes'),topic:tr('Temas','Topics'),web:tr('Pesquisas','Research'),source:tr('Fontes','Sources'),activity:tr('Atividades','Activity'),section:tr('Seções','Sections')};
  const types=[...new Set(nodes.map(n=>n.type))].sort();
  const search=document.createElement('input');search.type='search';search.placeholder=tr('Buscar nó…','Find node…');search.setAttribute('aria-label',search.placeholder);search.className='graph-search';
  const matches=document.createElement('select');matches.className='graph-matches hidden';matches.setAttribute('aria-label',tr('Resultados da busca','Search results'));
  const filter=document.createElement('select');filter.setAttribute('aria-label',tr('Filtrar por tipo','Filter by type'));
  const all=element('option',tr('Todos os tipos','All types'));all.value='';filter.append(all);
  for(const type of types){const option=element('option',typeNames[type]||type);option.value=type;filter.append(option);}
  const tool=(label,title,handler)=>{const b=element('button',label,'graph-tool');b.type='button';b.title=title;b.setAttribute('aria-label',title);b.addEventListener('click',handler);return b;};
  const viewport=element('div','','graph-viewport');
  const canvas=document.createElement('canvas');canvas.tabIndex=0;canvas.setAttribute('aria-label',tr('Grafo interativo de conhecimento; use a busca para selecionar nós','Interactive knowledge graph; use search to select nodes'));viewport.append(canvas);
  const legend=element('div','','graph-legend');
  wrap.append(viewport,legend,detail);
  const ctx=canvas.getContext('2d');
  if(!ctx){viewport.replaceChildren(element('p',tr('Canvas indisponível.','Canvas unavailable.')));return ()=>{};}
  const d3=window.d3;
  let width=1,height=1,ratio=1,transform=d3.zoomIdentity,disposed=false,paused=false,userMoved=false,hover=null,selected=null,visible=new Set(nodes.map(n=>n.id)),shownLinks=links,query='',colors={};
  const palette={root:'#e9473e',project:'#e9473e',folder:'#c78f64',file:'#8b94a1',task:'#d0a34e',note:'#75a99a',topic:'#a68cc9',source:'#689bc7',web:'#689bc7',activity:'#86817b',section:'#c78f64'};
  const color=n=>palette[n.type]||colors.muted;
  const radius=n=>Math.min(11,Math.max(2.7,Math.sqrt(n.degree+1)*1.6+(n.type==='root'||n.type==='project'?1.5:0)));
  const adjacent=new Map(nodes.map(n=>[n.id,new Set()]));
  for(const l of links){adjacent.get(l.source).add(l.target);adjacent.get(l.target).add(l.source);}
  const linkId=v=>typeof v==='object'?v.id:v;
  const simulation=d3.forceSimulation(nodes).stop()
    .force('link',d3.forceLink(links).id(n=>n.id).distance(l=>l.source.type==='root'||l.target.type==='root'?82:49).strength(.45))
    .force('charge',d3.forceManyBody().strength(-38).distanceMax(360))
    .force('x',d3.forceX(0).strength(.025)).force('y',d3.forceY(0).strength(.025))
    .force('collision',d3.forceCollide(n=>radius(n)+3).iterations(1))
    .alphaDecay(.042).velocityDecay(.36);
  function readTheme(){
    const css=getComputedStyle(document.documentElement);
    colors={text:css.getPropertyValue('--text').trim(),muted:css.getPropertyValue('--muted').trim(),line:css.getPropertyValue('--muted').trim(),panel:css.getPropertyValue('--panel').trim(),accent:css.getPropertyValue('--accent').trim()};
  }
  function paint(){
    if(disposed)return;
    ctx.setTransform(ratio,0,0,ratio,0,0);ctx.clearRect(0,0,width,height);
    ctx.save();ctx.translate(transform.x,transform.y);ctx.scale(transform.k,transform.k);
    const focus=hover||selected;
    const neighbors=focus?adjacent.get(focus.id):null;
    const active=id=>!focus||focus.id===id||neighbors?.has(id);
    ctx.lineWidth=.8/transform.k;ctx.strokeStyle=colors.line;ctx.globalAlpha=focus?0.13:.32;
    ctx.beginPath();
    for(const l of shownLinks){ctx.moveTo(l.source.x,l.source.y);ctx.lineTo(l.target.x,l.target.y);}
    ctx.stroke();
    if(focus){ctx.strokeStyle=colors.accent;ctx.globalAlpha=.85;ctx.lineWidth=1.7/transform.k;ctx.beginPath();
      for(const l of shownLinks)if(l.source.id===focus.id||l.target.id===focus.id){ctx.moveTo(l.source.x,l.source.y);ctx.lineTo(l.target.x,l.target.y);}ctx.stroke();}
    const labels=[];
    for(const n of nodes){
      if(!visible.has(n.id))continue;
      const screen=transform.apply([n.x,n.y]);
      if(screen[0]<-30||screen[0]>width+30||screen[1]<-30||screen[1]>height+30)continue;
      ctx.globalAlpha=active(n.id)?1:.18;ctx.fillStyle=color(n);ctx.beginPath();ctx.arc(n.x,n.y,radius(n),0,Math.PI*2);ctx.fill();
      if(n===selected||n===hover){ctx.strokeStyle=colors.text;ctx.lineWidth=1.5/transform.k;ctx.beginPath();ctx.arc(n.x,n.y,radius(n)+3/transform.k,0,Math.PI*2);ctx.stroke();}
      if(n===focus||n===selected||n.type==='root'||(n.type==='project'&&transform.k>.35)||(query&&n.label.toLocaleLowerCase().includes(query))||(transform.k>1.2&&labels.length<65&&active(n.id))) labels.push(n);
    }
    ctx.restore();
    ctx.font='11px system-ui, sans-serif';ctx.textAlign='center';ctx.textBaseline='top';
    for(const n of labels.slice(0,80)){const [x,y]=transform.apply([n.x,n.y]);const text=n.label.length>32?n.label.slice(0,30)+'…':n.label;ctx.globalAlpha=active(n.id)?1:.25;ctx.lineWidth=3;ctx.strokeStyle=colors.panel;ctx.strokeText(text,x,y+radius(n)*transform.k+4);ctx.fillStyle=colors.text;ctx.fillText(text,x,y+radius(n)*transform.k+4);}
    ctx.globalAlpha=1;
  }
  const zoom=d3.zoom().extent(()=>[[0,0],[width,height]]).scaleExtent([.035,8])
    .filter(event=>event.type==='wheel'||(!event.button&&!hit(event)))
    .on('zoom',event=>{transform=event.transform;if(event.sourceEvent)userMoved=true;paint();});
  const selection=d3.select(canvas).call(zoom).on('dblclick.zoom',null);
  function fit(){
    const subset=nodes.filter(n=>visible.has(n.id)&&Number.isFinite(n.x)&&Number.isFinite(n.y));
    if(!subset.length)return;
    const minX=d3.min(subset,n=>n.x-radius(n)),maxX=d3.max(subset,n=>n.x+radius(n)),minY=d3.min(subset,n=>n.y-radius(n)),maxY=d3.max(subset,n=>n.y+radius(n));
    const k=Math.min(2.5,Math.max(.035,Math.min((width-56)/Math.max(1,maxX-minX),(height-56)/Math.max(1,maxY-minY))));
    selection.call(zoom.transform,d3.zoomIdentity.translate(width/2,height/2).scale(k).translate(-(minX+maxX)/2,-(minY+maxY)/2));
  }
  function hit(event){
    if(!event||!canvas.getBoundingClientRect().width)return null;
    const [x,y]=transform.invert(d3.pointer(event,canvas));
    let best=null,distance=Infinity;
    for(const n of nodes)if(visible.has(n.id)){
      const squared=(n.x-x)**2+(n.y-y)**2,limit=Math.max(radius(n)+2,6/transform.k);
      if(squared<distance&&squared<=limit**2){best=n;distance=squared;}
    }
    return best;
  }
  function showDetail(n){
    detail.replaceChildren();
    if(!n){detail.append(element('p',tr('Selecione um nó para ver suas relações.','Select a node to see its connections.')));return;}
    detail.append(element('strong',n.label),element('small',(typeNames[n.type]||n.type)+' · '+n.degree+tr(' conexões',' connections')));
    if(n.detail)detail.append(element('p',String(n.detail)));
    if(n.url&&/^https?:\/\//i.test(n.url)){const link=element('a',tr('Abrir fonte ↗','Open source ↗'));link.href=n.url;link.target='_blank';link.rel='noopener noreferrer';detail.append(link);}
    const list=element('div','','graph-connections');
    for(const id of [...adjacent.get(n.id)].slice(0,18)){const next=byId.get(id);const edge=links.find(l=>(linkId(l.source)===n.id&&linkId(l.target)===id)||(linkId(l.target)===n.id&&linkId(l.source)===id));const b=tool(next.label,[...(edge?.relations||[])].join(', ')||next.label,()=>selectNode(next,true));list.append(b);}
    detail.append(list);
  }
  function selectNode(n,center=false){
    if(n&&!visible.has(n.id)){filter.value='';applyFilter();}
    selected=n;hover=null;showDetail(n);
    if(n&&center){userMoved=true;const k=Math.max(transform.k,1.15);selection.call(zoom.transform,d3.zoomIdentity.translate(width/2,height/2).scale(k).translate(-n.x,-n.y));}
    paint();
  }
  function applyFilter(){
    visible=new Set(nodes.filter(n=>!filter.value||n.type===filter.value).map(n=>n.id));
    if(filter.value){for(const id of [...visible])for(const neighbor of adjacent.get(id))visible.add(neighbor);}
    shownLinks=links.filter(l=>visible.has(linkId(l.source))&&visible.has(linkId(l.target)));
    if(selected&&!visible.has(selected.id))selectNode(null);
    status.textContent=visible.size+tr(' nós · ',' nodes · ')+shownLinks.length+tr(' conexões',' connections');
    rebuildSearch();fit();paint();
  }
  function rebuildSearch(){
    query=search.value.trim().toLocaleLowerCase();matches.replaceChildren();
    const placeholder=element('option',tr('Resultados','Results'));placeholder.value='';matches.append(placeholder);
    if(query){for(const n of nodes.filter(n=>visible.has(n.id)&&n.label.toLocaleLowerCase().includes(query)).slice(0,50)){const option=element('option',n.label+' · '+(typeNames[n.type]||n.type));option.value=n.id;matches.append(option);}}
    matches.classList.toggle('hidden',!query);paint();
  }
  search.addEventListener('input',rebuildSearch);
  search.addEventListener('keydown',e=>{if(e.key==='Enter'&&matches.options.length>1){e.preventDefault();selectNode(byId.get(matches.options[1].value),true);}});
  matches.addEventListener('change',()=>{if(matches.value)selectNode(byId.get(matches.value),true);});
  filter.addEventListener('change',()=>{userMoved=true;applyFilter();});
  const pause=tool(tr('Pausar','Pause'),tr('Pausar física','Pause physics'),()=>{
    paused=!paused;if(paused)simulation.stop();else simulation.alpha(.4).restart();
    pause.textContent=paused?tr('Ativar','Resume'):tr('Pausar','Pause');pause.setAttribute('aria-pressed',String(paused));pause.setAttribute('aria-label',paused?tr('Ativar física','Resume physics'):tr('Pausar física','Pause physics'));});
  toolbar.prepend(search,matches,filter,tool('−',tr('Diminuir zoom','Zoom out'),()=>{userMoved=true;selection.call(zoom.scaleBy,.75);}),tool('+',tr('Aumentar zoom','Zoom in'),()=>{userMoved=true;selection.call(zoom.scaleBy,1.35);}),tool(tr('Enquadrar','Fit'),tr('Enquadrar grafo','Fit graph'),()=>{userMoved=true;fit();}),pause,status);
  for(const type of types){const item=element('span','','graph-legend-item');const marker=element('i');marker.style.background=palette[type]||'#888';item.append(marker,element('span',typeNames[type]||type));legend.append(item);}
  canvas.addEventListener('pointermove',event=>{const next=hit(event);if(next!==hover){hover=next;canvas.style.cursor=next?'grab':'move';paint();}});
  canvas.addEventListener('pointerleave',()=>{hover=null;paint();});
  canvas.addEventListener('click',event=>selectNode(hit(event)));
  selection.call(d3.drag().clickDistance(5)
    .subject(event=>{const node=hit(event.sourceEvent);return node?{node,x:transform.applyX(node.x),y:transform.applyY(node.y)}:null;})
    .on('start',event=>{const n=event.subject.node;userMoved=true;n.fx=n.x;n.fy=n.y;if(!paused)simulation.alphaTarget(.16).restart();})
    .on('drag',event=>{const n=event.subject.node;[n.fx,n.fy]=transform.invert([event.x,event.y]);if(paused){n.x=n.fx;n.y=n.fy;paint();}})
    .on('end',event=>{const n=event.subject.node;n.fx=null;n.fy=null;simulation.alphaTarget(0);paint();}));
  const resize=()=>{
    const rect=viewport.getBoundingClientRect();if(!rect.width||!rect.height)return;
    width=rect.width;height=rect.height;ratio=Math.min(window.devicePixelRatio||1,2);
    canvas.width=Math.round(width*ratio);canvas.height=Math.round(height*ratio);fit();
  };
  const observer=new ResizeObserver(resize);observer.observe(viewport);
  const theme=()=>{readTheme();paint();};document.addEventListener('scar-theme-changed',theme);
  function dispose(){if(disposed)return;disposed=true;simulation.stop();observer.disconnect();document.removeEventListener('scar-theme-changed',theme);selection.on('.zoom',null).on('.drag',null);graphDisposers.delete(wrap);}
  graphDisposers.set(wrap,dispose);
  readTheme();status.textContent=nodes.length+tr(' nós · ',' nodes · ')+links.length+tr(' conexões',' connections');showDetail(null);
  simulation.tick(Math.min(55,nodes.length>400?25:50));resize();
  simulation.on('tick',()=>{if(!wrap.isConnected){dispose();return;}paint();}).on('end',()=>{if(!userMoved)fit();});
  const reduced=window.matchMedia('(prefers-reduced-motion: reduce)').matches;
  if(!reduced)simulation.alpha(.5).restart();else {paused=true;pause.textContent=tr('Ativar','Resume');pause.setAttribute('aria-pressed','true');pause.setAttribute('aria-label',tr('Ativar física','Resume physics'));}
  return dispose;
}
