import os
from sqlalchemy import create_engine, text

db_url = "postgresql://safesaathi:localdevpassword@127.0.0.1:5433/safesaathi"
engine = create_engine(db_url)

with engine.connect() as conn:
    # Check extensions
    extensions = conn.execute(text("SELECT extname FROM pg_extension;")).fetchall()
    print("Installed extensions:", [ext[0] for ext in extensions])
    
    # Check if pgvector is available in the system
    avail_extensions = conn.execute(text("SELECT name FROM pg_available_extensions WHERE name = 'vector';")).fetchall()
    print("Is pgvector available:", len(avail_extensions) > 0)
    
    # Check tables
    tables = conn.execute(text("SELECT table_name FROM information_schema.tables WHERE table_schema = 'public';")).fetchall()
    print("Tables:", [t[0] for t in tables])
