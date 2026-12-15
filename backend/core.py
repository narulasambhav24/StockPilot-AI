import csv, io, os, sqlite3, secrets, random, zipfile
from pathlib import Path
from datetime import date,timedelta
from contextlib import contextmanager
from openpyxl import load_workbook, Workbook
from dotenv import load_dotenv
from fastapi import HTTPException
from pydantic import BaseModel,Field,ConfigDict

ROOT=Path(__file__).resolve().parents[1]
load_dotenv(ROOT/'.env')
DB=os.getenv('DB_PATH',str(ROOT/'store.db'))
def check(ok,msg='Invalid input',code=400):
    if not ok: raise HTTPException(code,msg)

DATABASE_URL=os.getenv('DATABASE_URL')

class Postgres:
    def __init__(self,connection):
        self.connection=connection

    def execute(self,sql,params=()):
        return self.connection.execute(sql.replace('?', '%s'),params)

@contextmanager
def db():
    if DATABASE_URL:
        import psycopg
        from psycopg.rows import dict_row
        with psycopg.connect(DATABASE_URL,row_factory=dict_row,connect_timeout=15,prepare_threshold=None) as conn:
            yield Postgres(conn)
        return
    c=sqlite3.connect(DB,timeout=10)
    c.row_factory=sqlite3.Row
    c.execute('pragma foreign_keys=on')
    try:
        with c: yield c
    finally: c.close()

class Item(BaseModel):
    model_config=ConfigDict(str_strip_whitespace=True,extra='forbid')
    sku:str=Field(pattern=r'^[A-Z0-9][A-Z0-9_-]{0,31}$')
    name:str=Field(min_length=1,max_length=100,pattern=r'^[\w]')
    category:str=Field(min_length=1,max_length=40,pattern=r'^[\w]')
    price:int=Field(gt=0,le=10000000)
    stock:int=Field(ge=0,le=1000000)

def parse(data,filename):
    check(len(data)<=2000000,'2 MB file limit')
    if filename.lower().endswith('.xlsx'):
        with zipfile.ZipFile(io.BytesIO(data)) as z:
            check(sum(i.file_size for i in z.infolist())<12000000,'Workbook too large')
        sheet=load_workbook(io.BytesIO(data),read_only=True).active
        check((sheet.max_column or 0)<=20 and (sheet.max_row or 0)<=5001)
        rows=iter(sheet.values)
    else:
        check(filename.lower().endswith('.csv'),'Choose CSV or XLSX')
        rows=csv.reader(io.StringIO(data.decode('utf-8-sig')))
    keys=[str(k).strip().lower() for k in next(rows)]
    check(len(set(keys))==len(keys))
    result=[dict(zip(keys,row,strict=True)) for row in rows if any(row)]
    check(0<len(result)<=5000,'Expected 1–5000 rows')
    return result

def import_rows(c,kind,rows):
    seen=set()
    for r in rows:
        sku=r['sku']
        if kind=='sales':
            check(set(r)=={'sku','date','price','units'})
            day=date.fromisoformat(str(r['date']).split()[0])
            units,price=int(str(r['units'])),int(str(r['price']))
            check(0<units<=100000 and 0<price<=10000000)
            c.execute('insert into sales(sku,date,units,price) values(?,?,?,?)',(sku,day.isoformat(),units,price))
        else:
            check(sku not in seen,'Duplicate SKU')
            seen.add(sku)
            if set(r)=={'sku','stock'}:
                stock=int(str(r['stock']))
                check(0<=stock<=1000000)
                check(c.execute('update products set stock=? where sku=? and active=1',(stock,sku)).rowcount,'Unknown SKU')
            else:
                p=Item(**r)
                c.execute('''insert into products(sku,name,category,price,stock) values(?,?,?,?,?)
                on conflict(sku) do update set name=excluded.name,category=excluded.category,
                price=excluded.price,stock=excluded.stock,active=1''',tuple(p.model_dump().values()))

def setup(url,catalog,sales=None,demo=False):
    from urllib.parse import urlparse
    check(urlparse(url).scheme=='https' and urlparse(url).hostname,'Use HTTPS brand URL')
    with db() as c:
        if DATABASE_URL:
            c.execute('SELECT pg_advisory_xact_lock(7319082)')
            if c.execute("SELECT to_regclass('brand') AS existing").fetchone()['existing']:
                if demo: return
                raise RuntimeError('Choose an empty database for brand setup')
            for sql in (ROOT/'backend/postgres.sql').read_text().split(';'):
                if sql.strip(): c.execute(sql)
        else:
            c.executescript('BEGIN;\n'+(ROOT/'backend/schema.sql').read_text())
        c.execute('insert into brand values(?)',(url,))
        import_rows(c,'inventory',parse(catalog.read_bytes(),catalog.name))
        check(c.execute('select count(*) AS total from products').fetchone()['total'])
        if sales: import_rows(c,'sales',parse(sales.read_bytes(),sales.name))
        if demo:
            demo_rows=[]
            rng=random.Random(7)
            for i in range(180):
                for p in c.execute('select * from products'):
                    if rng.random()<.54:
                        demo_rows.append((p['sku'],(date.today()-timedelta(days=i)).isoformat(),rng.randint(1,5),p['price']))

            conn=c.connection if DATABASE_URL else c
            with_cursor=conn.cursor()
            try:
                placeholders='%s,%s,%s,%s' if DATABASE_URL else '?,?,?,?'
                with_cursor.executemany(f'insert into sales(sku,date,units,price) values({placeholders})',demo_rows)
            finally:
                with_cursor.close()

def auth_agent(token):
    for role in ('reader','operator'):
        key=os.getenv(role.upper()+'_KEY')
        if key and secrets.compare_digest(key.encode(),token.encode()):return role
    raise HTTPException(401,'Invalid agent key')

def permit(actor,op):
    check(actor=='admin' or (actor in ('manager','operator') and op in ('stock','create','edit','adjust')),'Permission denied',403)

def change(actor,op,sku,item=None,value=None):
    permit(actor,op)
    with db() as c:
        if not DATABASE_URL: c.execute('begin immediate')
        if op=='create':
            check(not c.execute('select 1 from products where sku=?',(sku,)).fetchone(),'SKU already used',409)
            c.execute('insert into products(sku,name,category,price,stock) values(?,?,?,?,?)',tuple(item.model_dump().values()))
        else:
            p=c.execute('select * from products where sku=? and active=1'+(' FOR UPDATE' if DATABASE_URL else ''),(sku,)).fetchone()
            check(p,'Unknown SKU',404)
            if op=='delete': c.execute('update products set active=0 where sku=?',(sku,))
            elif op=='edit':
                c.execute('update products set name=?,category=?,price=?,stock=? where sku=?',(item.name,item.category,item.price,item.stock,sku))
            else:
                n=value+p['stock'] if op=='adjust' else value
                check(type(n)==int and 0<=n<=1000000,'Invalid stock')
                c.execute('update products set stock=? where sku=?',(n,sku))
        c.execute('insert into audit(actor,action) values(?,?)',(actor,f'{op} {sku}'))
        return dict(c.execute('select * from products where sku=?',(sku,)).fetchone())

def read(kind='inventory',days=180,below=None):
    with db() as c:
        if kind in ('inventory','products'):
            q=c.execute('select sku,name,category,price,stock from products where active=1 and stock<? order by sku',(below if below is not None else 1000001,))
        elif kind=='sales':
            q=c.execute('select sku,date,units,price from sales order by date desc,id desc')
        elif kind=='analytics':
            check(1<=days<=3650)
            start=date.today()-timedelta(days=days-1)
            args=(start.isoformat(),date.today().isoformat())
            result={}
            for key,col in [('monthly','substr(date,1,7)'),('category','category'),('top','s.sku')]:
                result[key]=[dict(r) for r in c.execute(f'''select {col} label,sum(units*s.price) revenue,sum(units) units
                from sales s join products p on p.sku=s.sku where date between ? and ? group by 1 order by {'1' if key=='monthly' else 'revenue desc'}''',args)]
            return result
        elif kind=='audit':q=c.execute('select * from audit order by id desc limit 100')
        else: raise HTTPException(404,'Unknown resource')
        return [dict(r) for r in q]

