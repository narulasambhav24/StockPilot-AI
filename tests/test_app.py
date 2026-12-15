import os,tempfile,unittest
from pathlib import Path
from fastapi.testclient import TestClient
from backend import core
from backend.app import app

class TestStore(unittest.TestCase):
 def test_flow(self):
    with tempfile.TemporaryDirectory() as d:
        core.DATABASE_URL=os.getenv("TEST_DATABASE_URL")
        core.DB=str(Path(d)/'test.db')
        core.setup('https://example.org',core.ROOT/'sample-data/catalog.csv',demo=True)
        os.environ.update(ADMIN_PASSWORD='test',READER_KEY='read',OPERATOR_KEY='write',ANALYST_PASSWORD='demo')
        with TestClient(app,base_url='http://127.0.0.1:8050') as c:
            def headers(key):return {'Authorization':'Bearer '+key}
            def login(user,pw):return headers(c.post('/api/login',json={'user':user,'password':pw}).json()['token'])
            h=login('admin','test')
            assert c.get('/api/inventory').status_code==401
            assert c.delete('/api/products/NK-101',headers=login('analyst','demo')).status_code==403
            assert c.patch('/api/agent/inventory/NK-101',headers=headers('read'),json={'stock':23}).status_code==403
            def rpc(key):
                return c.post('/mcp/',headers={**headers(key),'Accept':'application/json, text/event-stream'},json={'jsonrpc':'2.0','id':1,'method':'tools/call','params':{'name':'update_stock','arguments':{'sku':'NK-101','stock':24}}}).json()['result']
            assert rpc('read')['isError']
            result=rpc('write')
            assert not result['isError'],result
            assert c.get('/api/agent/inventory',headers=headers('read')).json()[0]['stock']==24
            def ask(t):return c.post('/api/prompt',headers=h,data={'text':t}).json()
            assert ask('Increase NK-101 by 6')[0]['stock']==30
            assert ask('sales dashboard last 30 days')['charts']['monthly']
            assert ask('delete NK-101')['confirm']
            data=c.get('/api/export/inventory',headers=h).content
            assert c.post('/api/import/inventory',headers=h,files={'file':('test.xlsx',data)}).status_code==200
            assert c.post('/api/import/inventory',headers=h,files={'file':('test.csv',b'sku,stock\nNK-101,1\nNO,2')}).status_code==400
            assert c.get('/api/inventory',headers=h).json()[0]['stock']==30
            assert c.post('/mcp/').status_code==401
