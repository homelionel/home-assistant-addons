
# Mon Épargne

Bienvenue dans **Mon Épargne**, une application destinée à gérer localement des portefeuilles, leurs membres et leurs comptes d'épargne, depuis Home Assistant.

Cette documentation présente l'application, son accès, ses paramètres de sécurité, ses sauvegardes et ses principales fonctionnalités.

---

## Présentation

Mon Épargne permet de centraliser la gestion de portefeuilles d'épargne, des membres qui les composent et de leurs comptes.

L'application est conçue pour être accessible depuis Home Assistant, via son panneau latéral, grâce à l'interface intégrée (Ingress).

Les fonctionnalités présentées ci-dessous peuvent évoluer au fil des versions.

## Accéder à Mon Épargne

1. Dans Home Assistant, ouvrez le panneau latéral.
2. Sélectionnez **Mon Épargne** (icône tirelire).
3. L'application s'ouvre directement dans Home Assistant.

## Gestion des portefeuilles

Les portefeuilles permettent d'organiser les membres et leurs comptes d'épargne.

Créez ou sélectionnez un portefeuille pour accéder aux informations qui lui sont associées.

## Gestion des membres

La gestion des membres permet de retrouver et d'organiser les personnes rattachées à un portefeuille.

Chaque membre peut être associé aux comptes qui lui appartiennent.

## Comptes d'épargne

Les comptes d'épargne sont organisés dans le contexte des portefeuilles et des membres, selon les fonctions disponibles dans l'application.

Les informations peuvent notamment comprendre :

- Le nom du compte.
- La banque associée.
- Le numéro de compte.
- Le type de compte.
- Le solde disponible.
- Les opérations et mouvements enregistrés.

Les soldes sont enregistrés en euros (EUR).

## Interface de l'application

Mon Épargne est accessible au sein de Home Assistant.

Il n'est donc pas nécessaire d'ouvrir une adresse externe lorsque l'accès Ingress est utilisé.

---

## Sécurité et protection des accès

### Code PIN

Mon Épargne peut être protégée par un code PIN afin de limiter l'accès à l'application.

Le code PIN est défini dans les paramètres de l'application complémentaire Home Assistant.

Il est possible de modifier ce code depuis la configuration de l'add-on.

Il est recommandé de choisir un code suffisamment difficile à deviner et de ne pas le communiquer.

### Durée de session

Le paramètre `session_timeout` définit la durée maximale d'une session en minutes.

Lorsque cette durée est atteinte, la session expire et une nouvelle authentification peut être demandée.

La durée est configurable dans les paramètres de l'add-on.

Valeurs autorisées :

- Minimum : 5 minutes.
- Maximum : 1440 minutes (24 heures).

Une durée plus courte renforce la protection lorsque l'application reste ouverte sans surveillance.

---

## Sauvegardes

Mon Épargne dispose d'un système de sauvegarde permettant de protéger les données enregistrées dans l'application.

### Sauvegarde activée

Le paramètre `backup_enabled` permet d'activer ou de désactiver le système de sauvegarde.

### Sauvegardes automatiques

Le paramètre `automatic_backup` permet d'activer ou de désactiver les sauvegardes automatiques.

Lorsqu'elles sont activées, leur fréquence est définie par `backup_frequency`.

Fréquences disponibles :

- `daily` : sauvegarde quotidienne.
- `weekly` : sauvegarde hebdomadaire.
- `monthly` : sauvegarde mensuelle.

### Conservation des sauvegardes

Le paramètre `backup_retention` définit le nombre de jours pendant lesquels les sauvegardes sont conservées.

Les anciennes sauvegardes peuvent être supprimées automatiquement selon cette durée de conservation.

La valeur est configurable entre 1 et 365 jours.

### Recommandations

Il est recommandé de :

- Conserver les sauvegardes automatiques activées.
- Choisir une fréquence adaptée à l'utilisation de l'application.
- Vérifier régulièrement que les sauvegardes sont bien créées.
- Conserver également une sauvegarde externe avant une opération importante ou une mise à jour.

---

## Capteurs Home Assistant (MQTT)

Mon Épargne peut publier les soldes des comptes sous forme de capteurs dans Home Assistant grâce au protocole MQTT.

Cette fonctionnalité permet de réutiliser les informations de l'application dans les tableaux de bord, les automatisations et les autres fonctionnalités de Home Assistant.

### Activation des capteurs

La publication des capteurs est contrôlée par le paramètre :

`ha_sensors_enabled`

- `true` : active la publication des capteurs.
- `false` : désactive la publication des capteurs.

Un broker MQTT fonctionnel doit être disponible et configuré dans Home Assistant.

### Informations publiées

Chaque compte peut être représenté par un capteur contenant notamment :

- Le solde du compte.
- Le nom du compte.
- La banque associée.
- Le membre concerné.
- Le portefeuille associé.
- Le numéro de compte (masqué par défaut).

Les soldes sont publiés en euros (EUR).

### Protection des numéros de compte

Le paramètre `mask_account_number` permet de masquer les numéros de compte dans les attributs des capteurs.

Par défaut, cette option est activée.

Lorsque le masquage est actif, seuls les quatre derniers caractères du numéro sont affichés.

### Préfixe MQTT

Le paramètre `mqtt_topic_prefix` définit le préfixe utilisé pour les sujets MQTT de Mon Épargne.

La valeur par défaut est :

`mon_epargne`

### Découverte automatique Home Assistant

Les capteurs utilisent le mécanisme MQTT Discovery de Home Assistant.

Lorsqu'un compte est détecté, son capteur est créé automatiquement dans Home Assistant.

Les informations sont actualisées périodiquement.

Les identifiants des entités sont basés sur l'identifiant interne du compte afin de conserver leur stabilité.

### Désactivation des capteurs

Lorsque la publication est désactivée, Mon Épargne demande la suppression des capteurs précédemment créés.

Si le broker MQTT est indisponible au moment de la désactivation, les suppressions restent en attente et sont retentées lorsque la connexion MQTT est rétablie.

La désactivation de cette fonctionnalité ne supprime aucune donnée ni aucun compte dans Mon Épargne.

---

## Données et fonctionnement local

Mon Épargne est exécutée par son application complémentaire Home Assistant.

Les données de l'application sont stockées localement dans son espace de stockage, notamment dans la base de données SQLite.

Le fichier principal de données est :

`/data/mon_epargne.db`

Les informations de l'application ne nécessitent pas de service externe pour leur stockage courant.

La fonctionnalité MQTT constitue une possibilité supplémentaire de publication des informations vers Home Assistant.

Avant toute opération de maintenance ou de mise à jour, il est recommandé de vérifier la disponibilité d'une sauvegarde récente.

---

## Assistance et évolutions

En cas de problème :

1. Vérifiez que l'application complémentaire **Mon Épargne** est démarrée dans Home Assistant.
2. Consultez les journaux de l'application complémentaire.
3. Vérifiez la configuration des paramètres de l'add-on.
4. Si les capteurs MQTT ne fonctionnent pas, vérifiez que le broker MQTT est opérationnel.

Les fonctionnalités de Mon Épargne sont susceptibles d'évoluer au fil des versions.

---
