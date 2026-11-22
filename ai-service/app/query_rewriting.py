"""Réécriture de requête (pre-retrieval) pour le RAG avancé.

La question d'un collaborateur est rarement une bonne requête de recherche :
elle contient de la politesse, des références implicites (« mon code à six
chiffres ») ou un vocabulaire métier absent des procédures. Ce module produit
une requête reformulée et des mots-clés, avec un repli heuristique déterministe
si le LLM est indisponible.
"""
from __future__ import annotations

import json
import logging
import re
from dataclasses import dataclass, field

import httpx

from .config import settings
from .embeddings import tokenize

log = logging.getLogger(__name__)

REWRITE_PROMPT = """Tu prépares la recherche documentaire d'un support informatique.
Réécris la question du collaborateur en une requête courte (8 à 20 mots), en
français, qui maximise le rappel : développe les sigles, remplace les tournures
familières par le vocabulaire des procédures IT, garde les noms de produits.
Ne recopie JAMAIS la question telle quelle : ajoute au minimum deux synonymes
ou termes métier absents de la question.
Ajoute 3 à 6 mots-clés utiles.
Réponds STRICTEMENT en JSON : {"query": "...", "keywords": ["...", "..."]}.
N'ajoute aucune explication.

Exemples :
Question : Je bosse de la maison, rien ne marche.
Réponse : {"query": "connexion VPN accès distant télétravail dossiers partagés", "keywords": ["VPN", "télétravail", "accès distant"]}
Question : Ma boîte mail ne synchronise plus.
Réponse : {"query": "messagerie Outlook synchronisation emails erreur connexion serveur", "keywords": ["Outlook", "synchronisation", "email"]}
Question : La machine réclame un code pour imprimer en couleur.
Réponse : {"query": "imprimante impression couleur code service quatre chiffres", "keywords": ["imprimante", "couleur", "code service"]}"""

# Reformulations déterministes : vocabulaire courant -> vocabulaire des procédures.
EXPANSIONS: dict[str, str] = {
    "télétravail": "VPN accès distant",
    "teletravail": "VPN accès distant",
    "à distance": "VPN accès distant",
    "domicile": "VPN accès distant",
    "chez moi": "VPN accès distant",
    "code à six chiffres": "authentification à deux facteurs MFA",
    "code a six chiffres": "authentification à deux facteurs MFA",
    "six chiffres": "authentification à deux facteurs MFA",
    "second facteur": "authentification à deux facteurs MFA",
    "2fa": "authentification à deux facteurs MFA",
    "mfa": "authentification à deux facteurs MFA",
    "triangle rouge": "messagerie Outlook erreur synchronisation",
    "mails": "messagerie Outlook",
    "emails": "messagerie Outlook",
    "courriels": "messagerie Outlook",
    "courrier": "messagerie Outlook",
    "bac à papier": "imprimante bourrage papier",
    "bourrage": "imprimante bourrage papier",
    "facture papier": "scanner numérisation vers email",
    "scanner": "scanner imprimante numérisation",
    "scanne": "scanner imprimante numérisation",
    "logiciels": "logiciel installation portail",
    "logiciel": "logiciel installation portail",
    "oublié": "mot de passe oublié réinitialisation",
    "serveur sortant": "SMTP paramètres messagerie Outlook",
    "port sécurisé": "SMTP port 587 STARTTLS",
    "smtp": "SMTP paramètres messagerie Outlook",
    "imap": "IMAP paramètres messagerie Outlook",
}

FILLERS = (
    "bonjour", "salut", "svp", "s'il vous plaît", "s'il te plaît", "merci",
    "pourriez-vous", "pouvez-vous", "j'aimerais", "je voudrais", "je souhaite",
    "comment faire pour", "comment puis-je", "est-ce que", "quelqu'un",
)


@dataclass
class RewriteResult:
    original: str
    query: str
    keywords: list[str] = field(default_factory=list)
    expansions: list[str] = field(default_factory=list)
    method: str = "heuristic"
    latency_ms: int = 0

    def as_dict(self) -> dict:
        return {
            "original": self.original,
            "query": self.query,
            "keywords": self.keywords,
            "expansions": self.expansions,
            "method": self.method,
            "latency_ms": self.latency_ms,
        }


def heuristic_rewrite(message: str) -> RewriteResult:
    lowered = message.lower()
    additions: list[str] = []
    for trigger, expansion in EXPANSIONS.items():
        if trigger in lowered and expansion not in additions:
            additions.append(expansion)

    # Expansions conditionnelles : « bloqué » ne doit pas dériver vers le mot de
    # passe quand il s'agit d'Outlook, et « application » ne signifie pas
    # forcément une demande d'installation.
    if any(word in lowered for word in ("compte", "mot de passe", "tentative", "essai")) \
            and any(word in lowered for word in ("bloqu", "verrouill")):
        additions.append("compte verrouillé réinitialisation mot de passe")
    if ("installer" in lowered or "télécharger" in lowered) \
            and any(word in lowered for word in ("logiciel", "appli", "teams")):
        additions.append("logiciel installation portail libre-service")

    cleaned = message
    for filler in FILLERS:
        cleaned = re.sub(re.escape(filler), " ", cleaned, flags=re.IGNORECASE)
    cleaned = re.sub(r"\s+", " ", cleaned).strip(" ?.!,;:")

    keywords: list[str] = []
    for token in tokenize(cleaned):
        if token not in keywords:
            keywords.append(token)
    keywords = keywords[:6]

    query = cleaned or message
    if additions:
        query = f"{query} {' '.join(additions)}"
    return RewriteResult(
        original=message,
        query=query.strip(),
        keywords=keywords,
        expansions=additions,
        method="heuristic",
    )


class QueryRewriter:
    """Réécrit la question via Ollama, avec repli heuristique."""

    def __init__(self) -> None:
        self.base_url = settings.ollama_url.rstrip("/")

    def rewrite(self, message: str) -> RewriteResult:
        import time

        started = time.perf_counter()
        if not settings.query_rewrite_enabled:
            result = heuristic_rewrite(message)
            result.method = "disabled"
            result.latency_ms = int((time.perf_counter() - started) * 1000)
            return result

        heuristic = heuristic_rewrite(message)
        try:
            result = self._llm_rewrite(message)
            if result.query.lower().strip() == message.lower().strip():
                raise ValueError("le modèle a recopié la question")
            # Le LLM ne connaît pas toujours nos synonymes métier : on garantit
            # l'expansion déterministe même quand sa reformulation est valide.
            missing = [item for item in heuristic.expansions if item not in result.query]
            if missing:
                result.query = f"{result.query} {' '.join(missing)}".strip()
            result.expansions = heuristic.expansions
            for keyword in heuristic.keywords:
                if keyword not in result.keywords and len(result.keywords) < 6:
                    result.keywords.append(keyword)
        except Exception as exc:
            log.info("Réécriture LLM inutilisable (%s), repli heuristique", exc)
            result = heuristic

        result.latency_ms = int((time.perf_counter() - started) * 1000)
        return result

    def _llm_rewrite(self, message: str) -> RewriteResult:
        payload = {
            "model": settings.rewrite_model,
            "stream": False,
            "format": "json",
            "messages": [
                {"role": "system", "content": REWRITE_PROMPT},
                {"role": "user", "content": f"Question : {message}"},
            ],
            "options": {"temperature": 0.0, "num_predict": 160, "top_p": 0.8},
        }
        with httpx.Client(timeout=settings.rewrite_timeout_seconds) as client:
            response = client.post(f"{self.base_url}/api/chat", json=payload)
            response.raise_for_status()
            content = (response.json().get("message") or {}).get("content", "").strip()

        data = _load_json(content)
        query = str(data.get("query", "")).strip()
        if not query:
            raise ValueError("requête réécrite vide")

        keywords = [
            str(item).strip() for item in data.get("keywords", [])
            if str(item).strip()
        ][:6]
        return RewriteResult(
            original=message,
            query=query,
            keywords=keywords,
            method="llm",
        )


def _load_json(content: str) -> dict:
    """Tolère un bloc Markdown autour du JSON renvoyé par le modèle."""
    content = content.strip()
    if content.startswith("```"):
        content = re.sub(r"^```(?:json)?\s*|\s*```$", "", content, flags=re.IGNORECASE)
    start, end = content.find("{"), content.rfind("}")
    if start == -1 or end == -1:
        raise ValueError(f"réponse non JSON : {content[:120]}")
    return json.loads(content[start:end + 1])


rewriter = QueryRewriter()
