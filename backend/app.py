from .core import *
from fastapi import FastAPI,Depends,Header,UploadFile,Form,Body
from fastapi.responses import Response
from fastapi.staticfiles import StaticFiles
import re,time,sys
sys.path.insert(0,str(ROOT/'mcp-server'))
from server import mcp,agent_context
from contextlib import asynccontextmanager

@asynccontextmanager
async def lifespan(app):
    async with mcp.session_manager.run(): yield

transport=mcp.streamable_http_app()
app=FastAPI(lifespan=lifespan)
sessions={}

@app.middleware('http')
async def gate(req,call):
    if req.url.path.startswith('/mcp'):
        try: actor=auth_agent(req.headers.get('authorization','').removeprefix('Bearer '))
        except HTTPException:return Response(status_code=401)
        agent_context.set(actor)
    return await call(req)

@app.post('/api/login')
def login(user:str=Body(),password:str=Body()):
    expected=os.getenv(user.upper()+'_PASSWORD','') if user in ['admin','manager','analyst'] else ''
    check(expected and secrets.compare_digest(password.encode(),expected.encode()),'Invalid login',401)
    key=secrets.token_urlsafe(32)
    sessions[key]=(user,time.time()+28800)
    return dict(token=key,role=user)

def human(authorization:str=Header('')):
    user,end=sessions.get(authorization.removeprefix('Bearer '),(None,0))
    check(end>time.time(),'Sign in again',401)
    return user

def agent(authorization:str=Header('')):
    return auth_agent(authorization.removeprefix('Bearer '))

@app.post('/api/logout')
def logout(authorization:str=Header('')):
    sessions.pop(authorization.removeprefix('Bearer '),None)

@app.get('/api/agent/me')
def me(actor=Depends(agent)):return dict(role=actor)

@app.get('/api/agent/{kind}')
def api(kind:str,days:int=180,below:int|None=None,actor=Depends(agent)):
    check(kind!='audit','Forbidden',403)
    return read(kind,days,below)

@app.patch('/api/agent/inventory/{sku}')
def update(sku:str,stock:int=Body(embed=True),actor=Depends(agent)):
    return change(actor,'stock',sku,value=stock)

@app.post('/api/products')
def save(item:Item,edit:bool=False,user=Depends(human)):
    return change(user,'edit' if edit else 'create',item.sku,item)

@app.delete('/api/products/{sku}')
def delete(sku:str,user=Depends(human)):return change(user,'delete',sku)

def upload(actor,kind,data,filename):
    permit(actor,'edit' if kind=='inventory' else 'sales')
    check(kind in ('inventory','sales'))
    try:
        rows=parse(data,filename)
        with db() as c:
            import_rows(c,kind,rows)
            c.execute('insert into audit(actor,action) values(?,?)',(actor,f'Imported {len(rows)} {kind} rows'))
    except HTTPException:raise
    except Exception:raise HTTPException(400,'Invalid file. Check headers, SKU, dates and integer values.')
    return {'message':f'Imported {len(rows)} {kind} rows'}

def export(kind,fmt,below=None):
    check(kind in ('inventory','sales') and fmt in ('xlsx','csv'))
    rows=read(kind,below=below)
    keys=['sku','date','units','price'] if kind=='sales' else ['sku','name','category','price','stock']
    values=[keys]+[list(r.values()) for r in rows]
    if fmt=='csv':
        out=io.StringIO()
        csv.writer(out).writerows(values)
    else:
        out=io.BytesIO()
        w=Workbook()
        for r in values:w.active.append(r)
        w.save(out)
    return Response(out.getvalue(),media_type='application/octet-stream',headers={'Content-Disposition':f'attachment; filename={kind}.{fmt}'})

@app.post('/api/import/{kind}')
def load(kind:str,file:UploadFile,user=Depends(human)):
    return upload(user,kind,file.file.read(2000001),file.filename)

@app.get('/api/export/{kind}')
def download(kind:str,fmt:str='xlsx',user=Depends(human)):return export(kind,fmt)

@app.post('/api/prompt')
def prompt(text:str=Form(),file:UploadFile|None=None,confirm:bool=Form(False),user=Depends(human)):
    t=text.lower().strip().rstrip('.')
    kind='sales' if 'sales' in t else 'inventory'
    low=re.search(r'(?:under|below|less than|fewer than)\s+(\d+)',t)
    below=int(low[1]) if low else 1 if 'out of stock' in t else 10 if 'low' in t else None
    if re.match('export|download',t):return export(kind,'csv' if 'csv' in t else 'xlsx',below)
    if re.match('upload|import',t):
        check(file,'Attach a file first')
        return upload(user,kind,file.file.read(2000001),file.filename)
    if re.search('dashboard|chart|report|graph',t):
        period=re.search(r'(\d+) (days?|months?)',t)
        days=int(period[1])*(30 if 'month' in period[2] else 1) if period else 180
        return dict(days=days,charts=read('analytics',days),inventory=read(),view='inventory' if 'inventory' in t and 'sales' not in t else 'sales')
    m=re.fullmatch(r'(increase|decrease|set|update) (?:the )?(?:stock (?:of |for )?)?(?:sku )?([\w-]+)(?: stock)? (by|to) (\d+)(?: units)?',t)
    if m:
        n=int(m[4])*(-1 if m[1]=='decrease' else 1)
        check((m[1] in ('increase','decrease'))==(m[3]=='by'))
        return [change(user,'adjust' if m[3]=='by' else 'stock',m[2].upper(),value=n)]
    m=re.fullmatch(r'(?:delete|remove) (?:product )?(?:sku )?([\w-]+)',t)
    if m:
        permit(user,'delete')
        if not confirm:return dict(confirm='Archive '+m[1].upper()+'? Sales history will remain.')
        return [change(user,'delete',m[1].upper())]
    m=re.fullmatch(r'(?:add|create) (?:product )?([\w-]+) (.+) category (.+) price (\d+) stock (\d+)',text.strip(),re.I)
    if m:
        try:item=Item(sku=m[1].upper(),name=m[2],category=m[3],price=m[4],stock=m[5])
        except ValueError:raise HTTPException(400,'Check product fields')
        return [change(user,'create',item.sku,item)]
    if re.match('show|find|list|get',t):
        rows=read(kind,below=below)
        sku=re.search(r'\b[\w]+-[\w-]+\b',t.replace('low-stock','low stock'))
        return [r for r in rows if not sku or r['sku']==sku[0].upper()][:100]
    raise HTTPException(400,'Try one of the example commands')

@app.get('/api/{kind}')
def data(kind:str,days:int=180,user=Depends(human)):
    if kind=='brand':
        with db() as c:return c.execute('select url from brand').fetchone()['url']
    if kind=='audit':permit(user,'audit')
    return read(kind,days)

app.mount('/mcp',transport)
app.mount('/',StaticFiles(directory=ROOT/'frontend',html=True))
