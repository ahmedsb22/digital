# Plan — Notifications claires (cloche + page dédiée) & frontend↔backend complet

## Contexte
- La cloche `NotificationsBell.jsx` existe et consomme `/notifications` + `/notifications/unread-count`, mais l'UX est minimale (icône + badge, pas de type/icone, pas de page dédiée) → l'utilisateur ne « voit pas clairement » ses notifications.
- Le frontend consomme déjà l'essentiel du backend (tickets, kb, auth, notifications, ai/roi). Le manque = clarté des notifications + page dédiée.
- Backend notifications (notification-service) : `GET /api/notifications?limit=`, `GET /unread-count`, `PATCH /{id}/read`, `PATCH /read-all`, `DELETE /{id}`, `DELETE /`. Types : `TICKET_CREATED`, `TICKET_ASSIGNED`, `TICKET_STATUS`.

## Décision
- **Cloche améliorée + page Notifications dédiée** (route `#/notifications`), filtres « Tout / Non lues ».

## Tâches
### 1. `frontend/src/utils.js`
- Ajouter `NOTIFICATION_META` : par type → `{ icon, tone, label }` (ex. TICKET_CREATED ✦, TICKET_ASSIGNED ◉, TICKET_STATUS ●).

### 2. `frontend/src/NotificationsBell.jsx` (améliorer)
- Chaque notification : icône colorée selon type, titre en gras si non-lue + pastille « nouveau », message, temps relatif (`timeAgo`).
- États : chargement (squelette), vide (« Aucune notification » + conseil), erreur (message + bouton Réessayer).
- Actions : « Tout lire », « Tout supprimer » (confirm), suppression unitaire (✕), clic → ouvre le ticket (`onOpenTicket`) + marque lue.
- Lien « Voir toutes les notifications » → `#/notifications`.
- Accessibilité : `role="menu"`, `aria-label`, fermeture au clic extérieur (déjà), focus.

### 3. `frontend/src/pages/NotificationsPage.jsx` (nouveau)
- Liste complète (limit 50) + filtres **Tout / Non lues** + compteur.
- Mêmes actions (lire, tout lire, supprimer, tout supprimer) ; clic → ticket.
- États vide/erreur/chargement ; responsive.

### 4. `frontend/src/App.jsx`
- Importer `NotificationsPage`, ajouter la route `notifications` (icône 🔔, accessible à tous les utilisateurs connectés), rendre la page.

### 5. `frontend/src/styles.css`
- Styles page notifications (liste, filtres, badges de type, non-lu), cohérents avec les tokens existants (`.card`, `.badge`, `.empty`).

### 6. Vérification consommation backend
- Confirmer que chaque page utilise bien ses endpoints (déjà le cas) ; la page notifications utilise `list`, `unread-count`, `read`, `read-all`, `delete`, `delete-all`.

## Fichiers impactés
- `frontend/src/utils.js`, `NotificationsBell.jsx`, `pages/NotificationsPage.jsx` (nouveau), `App.jsx`, `styles.css`.

## Risques
- Ne pas casser le build Vite (valider `npm run build`).
- Rester cohérent avec le thème (tokens CSS) ; pas de nouvelle dépendance.

## Validation
1. `cd frontend && npm run build` → OK.
2. Manuel : login → créer un ticket → la cloche affiche une notification non lue (icône + gras) ; page `#/notifications` liste + filtres ; « Tout lire » met à jour le badge.
3. Vérifier que les autres pages consomment toujours le backend (dashboard, tickets, kb, roi, chat).

## Hors scope
- Notifications push navigateur (web push), emails réels, pagination serveur.