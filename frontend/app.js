const $=s=>document.querySelector(s), esc=v=>String(v).replaceAll('&','&amp;').replaceAll('<','&lt;').replaceAll('>','&gt;').replaceAll('"','&quot;')
let token='',role='',page='',items=[],timer
function notify(t){clearTimeout(timer);$('#toast').textContent=t;$('#toast').hidden=false;timer=setTimeout(()=>$('#toast').hidden=true,4200)}
window.onunhandledrejection=e=>notify(e.reason.message)
async function api(path,body,method=body?'POST':'GET',key=token){
 const form=body instanceof FormData
 const r=await fetch('/api/'+path,{method,headers:{Authorization:'Bearer '+key,...(form?{}:{'Content-Type':'application/json'})},body:form?body:JSON.stringify(body)})
 if(!r.ok){let d=(await r.json()).detail;throw Error(Array.isArray(d)?d[0].msg:d)}
 if(r.headers.has('Content-Disposition')){
 let a=document.createElement('a');a.download=r.headers.get('Content-Disposition').split('=')[1];a.href=URL.createObjectURL(await r.blob());a.click();setTimeout(()=>URL.revokeObjectURL(a.href),5000);return {message:'Download ready'}}
 return r.json()
}
$('#signin').onsubmit=async e=>{
 e.preventDefault();let r=await api('login',Object.fromEntries(new FormData(e.target)));token=r.token;role=r.role;e.target.reset()
 $('#brand').textContent=new URL(await api('brand')).hostname+'  /  Operations'
 $('#role').textContent=role;$('#login').hidden=true;$('#shell').hidden=false;go('Overview')
}
$('#logout').onclick=async()=>{await api('logout',{});location.reload()}
const money=n=>'₹'+Number(n).toLocaleString('en-IN')
const card=(title,html)=>'<div class="card"><h2>'+title+'</h2>'+html+'</div>'
function table(rows,edit=false){
 if(!rows.length)return '<p>No matching records.</p>'
 let cols=Object.keys(rows[0])
 return '<div class="scroll"><table><thead><tr>'+cols.map(k=>'<th>'+esc(k)+'</th>').join('')+(edit?'<th>Actions</th>':'')+'</tr></thead><tbody>'+rows.map(r=>'<tr>'+cols.map(k=>'<td>'+(k=='price'?money(r[k]):k=='stock'?'<span class="pill '+(r.stock===0?'zero':r.stock<10?'low':'')+'">'+r.stock+' units</span>':esc(r[k]))+'</td>').join('')+(edit?'<td><button class="alt" onclick="editItem(\''+r.sku+'\')">Edit</button>'+(role=='admin'?'<button class="plain" onclick="removeItem(\''+r.sku+'\')">Archive</button>':'')+'</td>':'')+'</tr>').join('')+'</tbody></table></div>'
}
const sum=(a,k)=>a.reduce((n,r)=>n+r[k],0)
function charts(a,inv,days,stock=false){
 let bars=stock?inv.map(r=>({label:r.sku,revenue:r.stock})):a.monthly,max=Math.max(1,...bars.map(r=>r.revenue)),total=sum(a.monthly,'revenue')
 let metrics=[['Revenue · '+days+' days',money(total)],['Units sold',sum(a.monthly,'units')],['On hand',sum(inv,'stock')],['Below 10 units',inv.filter(r=>r.stock<10).length]]
 return '<div class="metrics">'+metrics.map(([k,v])=>'<div class="card"><p>'+k+'</p><b>'+v+'</b></div>').join('')+'</div><div class="grid">'+card(stock?'Stock by SKU':'Monthly revenue','<div class="plot">'+bars.map(r=>'<div class="bar" title="'+r.revenue+'">'+(stock?r.revenue:'₹'+Math.round(r.revenue/1000)+'k')+'<div style="height:'+Math.max(2,155*r.revenue/max)+'px"></div>'+esc(stock?r.label:r.label.slice(5)+'/'+r.label.slice(2,4))+'</div>').join('')+'</div>')+card('Revenue by category',a.category.map(r=>'<div class="row">'+esc(r.label)+'<b class="right">'+money(r.revenue)+'</b></div><progress value="'+r.revenue+'" max="'+total+'"></progress>').join(''))+'</div>'+card('Top products by revenue',table(a.top.slice(0,5)))
}
async function go(p){
 page=p;$('#title').textContent=p
 $('nav').innerHTML=['Overview','Inventory','Sales','Assistant','Connections',...(role=='admin'?['Activity']:[])].map((n,i)=>'<button class="'+(n==p?'active':'')+'" onclick="go(\''+n+'\')"><span>'+['◫','▤','↗','✧','⇄','◷'][i]+'</span>'+n+'</button>').join('')
 const out=$('#content');out.innerHTML=''
 if(p=='Overview'){let [a,b]=await Promise.all([api('analytics'),api('inventory')]);out.innerHTML=charts(a,b,180);return}
 if(p=='Activity'){out.innerHTML=card('Recent changes',table(await api('audit')));return}
 if(p=='Assistant'){assistant();return}
 if(p=='Connections'){connections();return}
 let inv=p=='Inventory',kind=p.toLowerCase(),can=role=='admin'||inv&&role=='manager'
 items=await api(kind)
 out.innerHTML='<div class="row"><input id="search" placeholder="Search records…"><select id="fmt"><option>xlsx</option><option>csv</option></select><button class="alt" id="download">Export</button>'+(can?'<button class="alt" id="import">Import</button><input hidden type="file" id="file" accept=".csv,.xlsx">'+(inv?'<button class="right" onclick="editItem()">+ New product</button>':''):'')+'</div><div class="card"><h2>'+items.length+' records</h2><div id="rows"></div></div>'
 $('#search').oninput=()=>$('#rows').innerHTML=table(items.filter(r=>Object.values(r).join(' ').toLowerCase().includes($('#search').value.toLowerCase())),can&&inv)
 $('#search').oninput()
 $('#download').onclick=()=>api('export/'+kind+'?fmt='+$('#fmt').value)
 if(can){$('#import').onclick=()=>$('#file').click();$('#file').onchange=async()=>{let f=new FormData();f.append('file',$('#file').files[0]);notify((await api('import/'+kind,f)).message);go(p)}}
}
async function removeItem(s){if(confirm('Archive '+s+'?')){await api('products/'+s,undefined,'DELETE');go(page)}}
function editItem(s){
 let r=items.find(i=>i.sku===s)||{},form=$('#editor')
 form.innerHTML='<h2>'+(s?'Edit product':'New product')+'</h2>'+['sku','name','category','price','stock'].map(k=>'<label>'+k.toUpperCase()+'<input required name="'+k+'" value="'+esc(r[k]??'')+'" '+(s&&k=='sku'?'readonly':'')+(['price','stock'].includes(k)?' type="number" min="'+(k=='stock'?0:1)+'"':'')+'></label>').join('')+'<button>Save product</button><button class="plain" type="button" onclick="this.closest(\'dialog\').close()">Cancel</button><p></p>'
 form.onsubmit=async e=>{e.preventDefault();try{await api('products?edit='+!!s,Object.fromEntries(new FormData(form)));$('dialog').close();go(page)}catch(err){$('#editor p').textContent=err.message}}
 $('dialog').showModal()
}
function assistant(){
 let examples=['Show stock below 10','Increase NK-101 by 5','Add NK-210 Runner category Running price 4999 stock 12','Delete NK-210','Sales dashboard last 90 days','Inventory chart','Upload inventory','Export sales CSV']
 $('#content').innerHTML=card('Command assistant','<form id="ask"><div class="row"><input required id="query" placeholder="Ask about your store…" name="text"><button>Run →</button></div><label>Optional spreadsheet <input type="file" id="attach" accept=".csv,.xlsx"></label></form><p>Choose a command and edit the values. Stock changes apply immediately.</p><div class="row examples">'+examples.map(t=>'<button class="alt">'+t+'</button>').join('')+'</div>')+'<section id="answer"></section>'
 document.querySelectorAll('.examples button').forEach(b=>b.onclick=()=>$('#query').value=b.textContent)
 $('#ask').onsubmit=async e=>{
 e.preventDefault();let f=new FormData(e.target);if($('#attach').files.length)f.set('file',$('#attach').files[0])
 let r=await api('prompt',f)
 if(r.confirm){if(!confirm(r.confirm))return;f.set('confirm','true');r=await api('prompt',f)}
 $('#answer').innerHTML=r.charts?charts(r.charts,r.inventory,r.days,r.view=='inventory'):card('Result',r.message?esc(r.message):table(r))
 }
}
function connections(){
 $('#content').innerHTML=card('Agent access','<p>Use a separate agent key. Requests go to the live API and MCP server.</p><label>Bearer key<input id="key" type="password"></label><div class="row"><button id="json">GET inventory JSON</button><button id="tools" class="alt">List MCP tools</button><button id="call" class="alt">MCP · low stock</button><button id="deny" class="alt">Test reader restriction</button></div><pre id="response">Waiting for a request…</pre>')
 const key=()=>$('#key').value
 const show=x=>$('#response').textContent=JSON.stringify(x,null,2)
 $('#json').onclick=async()=>show(await api('agent/inventory',undefined,'GET',key()))
 async function rpc(method,params={}){
 let r=await fetch('/mcp/',{method:'POST',headers:{Authorization:'Bearer '+key(),Accept:'application/json, text/event-stream','Content-Type':'application/json'},body:JSON.stringify({jsonrpc:'2.0',id:1,method,params})})
 if(!r.ok)throw Error('MCP HTTP '+r.status)
 return (await r.json()).result}
 $('#tools').onclick=async()=>show((await rpc('tools/list')).tools.map(t=>[t.name,t.description]))
 $('#call').onclick=async()=>show(await rpc('tools/call',{name:'get_inventory',arguments:{below:10}}))
 $('#deny').onclick=async()=>{if((await api('agent/me',undefined,'GET',key())).role!='reader')throw Error('Use a reader key')
 try{await api('agent/inventory/NK-101',{stock:10},'PATCH',key())}catch(e){show({action:'PATCH inventory/NK-101',error:e.message})}}
}
