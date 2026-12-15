from backend.core import *
import argparse
if os.getenv('RENDER') and not DATABASE_URL:
    raise RuntimeError('Set DATABASE_URL to a Neon PostgreSQL connection string')
a=argparse.ArgumentParser()
a.add_argument('--brand',default='https://www.nike.com/in/men')
a.add_argument('--catalog',type=Path)
a.add_argument('--sales',type=Path)
args=a.parse_args()
if not (ROOT/'.env').exists() and not os.getenv('RENDER'):
    with open(ROOT/'.env','x') as f:
        for key in ['ADMIN_PASSWORD','MANAGER_PASSWORD','ANALYST_PASSWORD','READER_KEY','OPERATOR_KEY']:
            print(key+'='+secrets.token_urlsafe(24),file=f)
if not args.catalog and args.brand!='https://www.nike.com/in/men': a.error('Provide --catalog for this brand')
setup(args.brand,args.catalog or ROOT/'sample-data/catalog.csv',args.sales,not args.catalog and not args.sales)
print('Store ready. Use the configured credentials.')
