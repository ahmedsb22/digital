#!/usr/bin/env bash
# Installe ArgoCD dans le cluster courant, puis enregistre l'application SmartDesk.
# Prérequis : kubectl configuré (minikube, kind, MicroK8s, K3s…).
set -euo pipefail

ARGOCD_VERSION="${ARGOCD_VERSION:-v2.13.2}"
HERE="$(cd "$(dirname "${BASH_SOURCE[0]}")" && pwd)"

command -v kubectl >/dev/null || { echo "kubectl introuvable" >&2; exit 1; }

echo "1/4 — Namespace argocd"
kubectl create namespace argocd --dry-run=client -o yaml | kubectl apply -f -

echo "2/4 — Installation d'ArgoCD ${ARGOCD_VERSION} (peut prendre 2 à 3 min)"
kubectl apply -n argocd -f \
  "https://raw.githubusercontent.com/argoproj/argo-cd/${ARGOCD_VERSION}/manifests/install.yaml"

echo "3/4 — Attente du serveur ArgoCD"
kubectl -n argocd rollout status deployment/argocd-server --timeout=600s
kubectl -n argocd rollout status deployment/argocd-repo-server --timeout=600s
kubectl -n argocd rollout status statefulset/argocd-application-controller --timeout=600s

echo "4/4 — AppProject + Application GitOps"
kubectl apply -f "${HERE}/project.yaml"
kubectl apply -f "${HERE}/application.yaml"

cat <<'EOF'

ArgoCD est installé. Accès :

  kubectl port-forward -n argocd svc/argocd-server 8080:443
  # UI     : https://localhost:8080  (utilisateur : admin)
  # Mot de passe :
  kubectl -n argocd get secret argocd-initial-admin-secret \
    -o jsonpath='{.data.password}' | base64 -d; echo

L'application « smartdesk » suit deploy/k8s sur la branche main : tout commit
poussé est synchronisé automatiquement (prune + selfHeal).
Si le dépôt est privé, ajouter d'abord les identifiants :
  kubectl -n argocd create secret generic repo-digital \
    --from-literal=type=git \
    --from-literal=url=https://github.com/ahmedsb22/digital.git \
    --from-literal=username=<utilisateur> \
    --from-literal=password=<token>
  kubectl -n argocd label secret repo-digital \
    argocd.argoproj.io/secret-type=repository
EOF
