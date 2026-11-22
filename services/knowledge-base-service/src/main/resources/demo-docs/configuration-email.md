# Configuration de la messagerie Outlook

## Configuration automatique
La méthode recommandée consiste à ouvrir Outlook et à saisir uniquement votre adresse email professionnelle. La configuration Autodiscover s'applique automatiquement lorsque vous êtes connecté au réseau de l'entreprise ou au VPN.

## Paramètres manuels (IMAP / SMTP)
- Serveur entrant IMAP : mail.smartdesk.io
- Port IMAP : 993, chiffrement SSL/TLS activé
- Serveur sortant SMTP : mail.smartdesk.io
- Port SMTP : 587, chiffrement STARTTLS activé
- Nom d'utilisateur : adresse email complète (prenom.nom@smartdesk.io)
- Authentification : mot de passe du compte annuaire ou mot de passe d'application si la MFA est activée

## Quotas et limites
- Boîte aux lettres : 50 Go par utilisateur.
- Pièces jointes : 25 Mo maximum par message.
- Les archives de plus de 24 mois sont déplacées automatiquement vers la boîte d'archivage en ligne.

## Problèmes fréquents
- « Impossible de se connecter au serveur » : vérifiez le port 993 et l'activation SSL.
- Les emails partent mais ne sont pas reçus : contrôlez le quota de la boîte.
- Les messages sont classés en indésirables : ajoutez l'expéditeur à la liste des expéditeurs approuvés.
- En cas de doute, ouvrez un ticket catégorie EMAIL.
