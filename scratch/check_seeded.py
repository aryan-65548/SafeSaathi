from sqlalchemy import create_engine, text

db_url = "postgresql://safesaathi:localdevpassword@127.0.0.1:5433/safesaathi"
engine = create_engine(db_url)

with engine.connect() as conn:
    res = conn.execute(text("SELECT COUNT(*) FROM legal_documents;")).fetchone()
    print("Legal documents count:", res[0])
    
    docs = conn.execute(text("SELECT section_code, title FROM legal_documents LIMIT 5;")).fetchall()
    for d in docs:
        print(f"- {d[0]}: {d[1]}")
