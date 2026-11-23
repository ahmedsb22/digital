import requests, time

BASE_URL = "http://localhost:8088"
AI_URL = "http://localhost:8001"

print("🧠 TEST RAG PROFOND (Pipeline Complet)")
print("=" * 50)

# 1. Auth
r = requests.post(f"{BASE_URL}/api/auth/login", json={"email": "admin@smartdesk.io", "password": "Admin@12345"})
token = r.json().get("token")
headers = {"Authorization": f"Bearer {token}"}
print("1. ✅ Authentifié")

# 2. Upload d'un document très spécifique
doc_content = """PROTOCOLE D'URGENCE INCENDIE (CODE ROUGE-7) :
En cas de déclenchement de l'alarme, tous les employés doivent évacuer immédiatement par l'escalier B.
Il est strictement interdit d'utiliser les ascenseurs. 
Le point de rassemblement est situé sur le parking nord, près de la statue du fondateur.
Ne revenez dans le bâtiment que sur ordre du chef de sécurité."""

with open("test_incendie.txt", "w", encoding="utf-8") as f:
    f.write(doc_content)

files = {"file": open("test_incendie.txt", "rb")}
data = {"title": "Protocole Incendie Code Rouge-7", "category": "SECURITE"}
requests.post(f"{BASE_URL}/api/kb/documents", headers=headers, files=files, data=data)
print("2. ✅ Document unique uploadé")

# 3. Attendre l'indexation vectorielle (chunking + embedding)
print("3. ⏳ Indexation vectorielle en cours (3s)...")
time.sleep(3)

# 4. Test de Recherche Sémantique (Question piège SANS les mots "escalier B" ou "parking nord")
query = "Où dois-je aller pour me mettre en sécurité si l'alarme sonne, et quel chemin prendre ?"
r_search = requests.post(f"{AI_URL}/api/ai/search", json={"query": query})
search_data = r_search.json()

print(f"4. 🔍 Requête réécrite par l'IA : '{search_data.get('rewritten_query', query)}'")
print(f"   📊 Score de similarité sémantique : {search_data['hits'][0]['score']:.4f}")

# 5. Test de Génération RAG avec Vérification de Citation
r_chat = requests.post(f"{AI_URL}/api/ai/chat", json={"message": query})
chat_data = r_chat.json()
answer = chat_data.get("answer", "")

print(f"\n5. 💬 Réponse de l'IA :\n{answer}")

# Vérification finale
if "[S1]" in answer and ("escalier" in answer.lower() or "parking" in answer.lower()):
    print("\n🏆 SUCCÈS TOTAL : L'IA a compris le sens (pas de mot-clé exact) ET a cité sa source [S1] !")
else:
    print("\n⚠️ ÉCHEC : L'IA n'a pas cité la source ou a halluciné.")

print("=" * 50)
