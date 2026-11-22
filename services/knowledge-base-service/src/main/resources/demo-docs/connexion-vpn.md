# Connexion au VPN d'entreprise

## Prérequis
- Un poste fourni par l'entreprise avec le client VPN « GlobalConnect » installé.
- Une connexion Internet.
- Une authentification à deux facteurs (MFA) active sur votre compte.

## Paramètres de connexion
- Passerelle : vpn.smartdesk.io
- Port : 443 (mode SSL-VPN, aucun réglage de pare-feu nécessaire)
- Authentification : compte annuaire SmartDesk + code MFA généré par l'application Authenticator

## Étapes de connexion
1. Lancez GlobalConnect depuis le menu Démarrer.
2. Vérifiez que la passerelle vpn.smartdesk.io est bien renseignée.
3. Cliquez sur « Connecter ».
4. Saisissez votre identifiant professionnel et votre mot de passe.
5. Validez la demande MFA sur votre téléphone.
6. Une icône verte confirme la connexion. Le tunnel reste actif tant que la session n'est pas fermée.

## En cas d'échec
- Erreur « credentials invalides » : le mot de passe a peut-être expiré, réinitialisez-le.
- Erreur « certificat » : redémarrez le service « FortiClient VPN Service » dans les services Windows.
- Déconnexions répétées : vérifiez que vous n'êtes pas connecté depuis deux appareils simultanément (une seule session VPN est autorisée par utilisateur).
- Si le problème persiste, ouvrez un ticket catégorie RESEAU en joignant le message d'erreur exact.
