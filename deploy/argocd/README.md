# Déploiement GitOps avec ArgoCD

```
deploy/k8s/         manifestes Kubernetes (source de vérité, kustomize)
deploy/argocd/      AppProject + Application ArgoCD + script d'installation
```

## 1. Cluster local

```bash
minikube start --cpus=4 --memory=6144 --driver=docker   # Docker Desktop requis
# ou : kind create cluster --name smartdesk
# ou : microk8s enable dns ingress storage
```

## 2. Images

Les manifestes référencent `ghcr.io/ahmedsb22/digital/<service>:1.0.0`. Elles sont
construites et publiées par `.github/workflows/images.yml` à chaque push sur `main`.
Rendre les packages publics (GitHub → Packages → visibilité) ou créer un secret
`imagePullSecret` :

```bash
kubectl create secret docker-registry ghcr \
  --docker-server=ghcr.io \
  --docker-username=<utilisateur> \
  --docker-password=<token> \
  -n smartdesk
```

puis ajouter `imagePullSecrets: [{name: ghcr}]` au `podSpec` des déploiements.

## 3. ArgoCD

```bash
bash deploy/argocd/install.sh
kubectl get applications -n argocd          # smartdesk : Synced / Healthy
kubectl -n smartdesk get pods,svc,ingress
```

## 4. Accès

```bash
kubectl port-forward -n argocd svc/argocd-server 8080:443     # UI ArgoCD
kubectl -n smartdesk port-forward svc/frontend 8081:80        # application
```

Avec un Ingress nginx : ajouter `127.0.0.1 smartdesk.local` au fichier `hosts`,
puis ouvrir <http://smartdesk.local>.

## 5. Vérifier la boucle GitOps

```bash
# Modifier une réplique dans deploy/k8s/frontend.yaml, commit, push
# ArgoCD détecte l'écart (OutOfSync) puis applique automatiquement.
kubectl -n argocd get application smartdesk -o jsonpath='{.status.sync.status}'
```

`selfHeal: true` réapplique l'état Git si quelqu'un modifie le cluster à la main ;
`prune: true` supprime les ressources retirées du dépôt.
