import os
import requests

# Configuration
API_URL = "http://127.0.0.1:8000/api/ai/chat" # Port interne ou externe selon votre config

def get_rag_response(query: str) -> tuple[str, list[str]]:
    """Appelle votre service IA et récupère la réponse + les sources"""
    response = requests.post(API_URL, json={"message": query})
    data = response.json()
    return data.get("answer", ""), [s.get("title", "") for s in data.get("sources", [])]

# Test 1 : Question facile (doit trouver la procédure VPN)
query_1 = "Comment me connecter au VPN d'entreprise ?"
answer_1, sources_1 = get_rag_response(query_1)

print(f"📝 Question : {query_1}")
print(f"🤖 Réponse IA : {answer_1[:150]}...")
print(f"📚 Sources citées : {sources_1}\n")

# Test 2 : Évaluation avec DeepEval (si installé)
try:
    from deepeval import evaluate
    from deepeval.metrics import FaithfulnessMetric, ContextualRelevancyMetric
    from deepeval.test_case import LLMTestCase

    # On simule un contexte récupéré (à remplacer par vos vrais chunks si besoin)
    mock_context = ["Pour vous connecter au VPN, utilisez le client Cisco AnyConnect avec vos identifiants Active Directory."]

    test_case = LLMTestCase(
        input=query_1,
        actual_output=answer_1,
        retrieval_context=mock_context
    )

    print("⚡ Lancement de l'évaluation DeepEval...")
    faithfulness = FaithfulnessMetric(threshold=0.7)
    relevancy = ContextualRelevancyMetric(threshold=0.7)
    
    evaluate([test_case], [faithfulness, relevancy])
    print("✅ Test DeepEval terminé avec succès !")
except ImportError:
    print("⚠️ DeepEval non installé. Installez-le avec : pip install deepeval")
except Exception as e:
    print(f"❌ Erreur lors de l'évaluation : {e}")
