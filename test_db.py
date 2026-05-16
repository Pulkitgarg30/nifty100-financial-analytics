import sys
sys.path.insert(0, '.')
from sqlalchemy import create_engine, text
from config.settings import DATABASE_URL

try:
    e = create_engine(DATABASE_URL)
    result = e.connect().execute(text('SELECT 1')).scalar()
    print(f'PostgreSQL connected OK — result: {result}')
except Exception as ex:
    print(f'Connection FAILED: {ex}')
