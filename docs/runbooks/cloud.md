# Déploiement GitOps — procédure vérifiable

## 1. Prérequis (actions humaines, non automatisables)
- Compte Oracle Cloud (carte de vérification, non débitée) + clés API OCI.
- Exporter `TF_VAR_tenancy_ocid`, `TF_VAR_user_ocid`, `TF_VAR_fingerprint`,
  `TF_VAR_private_key_path`, `TF_VAR_compartment_ocid`.

## 2. Provisionner
    cd infra/terraform && terraform init && terraform plan && terraform apply

## 3. k3s + ArgoCD sur la VM
    curl -sfL https://get.k3s.io | sh -
    kubectl create ns argocd
    kubectl apply -n argocd -f https://raw.githubusercontent.com/argoproj/argo-cd/stable/manifests/install.yaml
    kubectl apply -f deploy/argocd/application.yaml

## 4. Secrets (jamais en clair dans Git)
    kubectl -n smartdesk create secret generic smartdesk-secrets \
      --from-literal=JWT_SECRET="$(openssl rand -hex 32)" \
      --from-literal=INTERNAL_TOKEN="$(openssl rand -hex 32)" \
      --from-literal=LLM_API_KEY="$LLM_API_KEY"

## 5. Preuve de boucle GitOps
Un `git push` → CI → images GHCR → ArgoCD synchronise → test de fumée :
    curl -sf http://<ip>:3000 && curl -sf http://<ip>:8080/actuator/health
