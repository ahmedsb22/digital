import os
import psycopg

# Lecture du fichier .run/db.env en nettoyant les caractères Windows (\r)
env_vars = {}
with open('.run/db.env', 'r', encoding='utf-8') as f:
    for line in f:
        line = line.strip()
        if '=' in line and not line.startswith('#'):
            k, v = line.split('=', 1)
            env_vars[k.strip()] = v.strip().replace('"', '').replace("'", "").replace('\r', '')

DB_USER = env_vars.get('DB_USER', 'postgres')
DB_HOST = env_vars.get('DB_HOST', '127.0.0.1')
DB_PORT = env_vars.get('DB_PORT')
DB_PASSWORD = env_vars.get('DB_PASSWORD', '')

DATABASES = ['auth_db', 'ticket_db', 'kb_db', 'notification_db', 'ai_db']

for db in DATABASES:
    print(f"\n--- BASE : {db} ---")
    try:
        # Connexion à chaque base
        with psycopg.connect(f"postgresql://{DB_USER}:{DB_PASSWORD}@{DB_HOST}:{DB_PORT}/{db}") as conn:
            with conn.cursor() as cur:
                # Lister les tables
                cur.execute("SELECT tablename FROM pg_tables WHERE schemaname='public' ORDER BY tablename")
                tables = [r[0] for r in cur.fetchall()]
                print(f"Tables trouvées ({len(tables)}) : {tables}")
                
                # Bonus : vérifier pgvector sur ai_db
                if db == 'ai_db':
                    cur.execute("SELECT extname FROM pg_extension WHERE extname='vector'")
                    if cur.fetchone():
                        print("✅ Extension pgvector est bien active.")
                        
    except Exception as e:
        print("❌ Erreur:", e)
