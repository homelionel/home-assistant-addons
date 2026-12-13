
# Ma cave à vin

Bienvenue dans **Ma cave à vin**, une application destinée à gérer et suivre facilement votre collection de vins directement depuis Home Assistant.

Cette documentation présente l'application, son accès, ses principales fonctionnalités, la gestion des données, les sauvegardes et l'intégration des capteurs MQTT dans Home Assistant.

---

## Présentation

Ma cave à vin permet de centraliser la gestion de votre collection de bouteilles et de suivre précisément le contenu de votre cave.

L'application est conçue pour être accessible directement depuis Home Assistant, grâce à son panneau latéral et à l'interface intégrée (Ingress).

Elle permet notamment de :

- Enregistrer les vins de votre cave.
- Gérer les quantités de bouteilles.
- Organiser les vins selon leur couleur, leur pays et leur région.
- Consulter les informations relatives à chaque vin.
- Suivre les périodes de dégustation conseillées.
- Associer des photographies aux bouteilles.
- Consulter l'historique des mouvements de votre cave.
- Sauvegarder et restaurer les données.

---

## Accéder à Ma cave à vin

1. Dans Home Assistant, ouvrez le panneau latéral.
2. Sélectionnez **Ma cave à vin** (icône verre de vin).
3. L'application s'ouvre directement dans Home Assistant.

L'accès utilise le système Ingress de Home Assistant. Il n'est donc pas nécessaire d'ouvrir une adresse externe.

---

## Gestion des vins

Ma cave à vin permet d'enregistrer et de gérer les différentes références présentes dans votre cave.

Chaque fiche de vin peut contenir les informations suivantes :

- Nom du vin.
- Pays d'origine.
- Région viticole.
- Couleur du vin.
- Informations complémentaires.
- Accords mets et vins.
- Millésime.
- Quantité de bouteilles.
- Emplacement dans la cave.
- Année de début de dégustation.
- Année limite de dégustation.
- Photographie de l'étiquette.

Les informations permettent de retrouver facilement un vin et de connaître les caractéristiques de chaque référence.

---

## Gestion de l'inventaire

L'inventaire permet de consulter les vins actuellement présents dans votre cave.

Les bouteilles sont organisées à partir des informations enregistrées dans leurs fiches.

La gestion des quantités permet notamment de :

- Connaître le nombre de bouteilles disponibles.
- Suivre les quantités restantes pour chaque vin.
- Identifier les références dont le stock est épuisé.
- Retrouver les vins selon leurs caractéristiques.

Les vins dont la quantité est nulle ne sont plus affichés dans l'inventaire courant.

---

## Historique

Ma cave à vin dispose d'un historique permettant de conserver une trace des opérations réalisées sur votre collection.

Il permet de retrouver les événements enregistrés au cours de l'utilisation de l'application et de suivre l'évolution de votre cave.

---

## Photographies

L'application permet d'associer des photographies aux vins enregistrés.

Les images sont stockées localement dans l'espace de données de l'add-on.

Cela permet de conserver les photographies indépendamment de l'interface de l'application et de les retrouver après un redémarrage.

---

## Interface de l'application

Ma cave à vin dispose d'une interface intégrée à Home Assistant.

Elle comprend les principales sections suivantes :

- **Ajouter un vin** : création et modification des fiches de vins.
- **Inventaire** : consultation des bouteilles disponibles.
- **Historique** : consultation des opérations enregistrées.
- **Sauvegardes** : création, restauration, téléchargement et suppression des sauvegardes.

L'interface est conçue pour permettre une utilisation simple depuis un ordinateur, une tablette ou un smartphone.

---

## Sauvegardes

Ma cave à vin dispose d'un système de sauvegarde permettant de protéger les données enregistrées dans l'application.

Les sauvegardes comprennent les données de la cave et les photographies associées.

### Sauvegardes activées

Le paramètre `backup_enabled` permet d'activer ou de désactiver le système de sauvegarde.

- `true` : active le système de sauvegarde.
- `false` : désactive le système de sauvegarde.

### Sauvegardes automatiques

Le paramètre `automatic_backup` permet d'activer ou de désactiver les sauvegardes automatiques.

Lorsqu'elles sont activées, leur fréquence est définie par `backup_frequency`.

Fréquences disponibles :

- `daily` : sauvegarde quotidienne.
- `weekly` : sauvegarde hebdomadaire.
- `monthly` : sauvegarde mensuelle.

### Conservation des sauvegardes

Le paramètre `backup_retention` définit la durée de conservation des sauvegardes en jours.

La valeur est configurable dans les options de l'add-on.

### Gestion manuelle des sauvegardes

Depuis la section **Sauvegardes** de l'application, il est possible de :

- Créer une sauvegarde manuellement.
- Consulter les sauvegardes disponibles.
- Télécharger une sauvegarde.
- Restaurer une sauvegarde existante.
- Supprimer une sauvegarde.

### Recommandations

Il est recommandé de :

- Conserver les sauvegardes automatiques activées.
- Choisir une fréquence adaptée à l'utilisation de l'application.
- Vérifier régulièrement que les sauvegardes sont bien créées.
- Télécharger une sauvegarde externe avant une restauration ou une opération importante.

---

## Capteurs Home Assistant (MQTT)

Ma cave à vin peut publier automatiquement plusieurs informations sous forme de capteurs dans Home Assistant grâce au protocole MQTT.

Cette fonctionnalité permet de réutiliser les statistiques de votre cave dans les tableaux de bord, les automatisations et les autres fonctionnalités de Home Assistant.

### Activation des capteurs

La publication des capteurs est contrôlée par le paramètre :

`mqtt_sensors_enabled`

- `true` : active la publication des capteurs.
- `false` : désactive la publication des capteurs.

Un broker MQTT fonctionnel doit être disponible et configuré dans Home Assistant.

### Capteurs disponibles

Huit capteurs sont prévus :

| Entité Home Assistant | Information |
|---|---|
| `sensor.cave_a_vin_bouteilles` | Nombre total de bouteilles |
| `sensor.cave_a_vin_vins` | Nombre de références de vins différentes |
| `sensor.cave_a_vin_rouges` | Nombre de bouteilles de vin rouge |
| `sensor.cave_a_vin_blancs` | Nombre de bouteilles de vin blanc |
| `sensor.cave_a_vin_roses` | Nombre de bouteilles de rosé |
| `sensor.cave_a_vin_petillants` | Nombre de bouteilles de vin pétillant |
| `sensor.cave_a_vin_liquoreux` | Nombre de bouteilles de vin liquoreux |
| `sensor.cave_a_vin_autres` | Nombre de bouteilles d'autres vins |

Le nombre de références correspond au nombre de fiches de vins ayant une quantité supérieure à zéro.

Les quantités de bouteilles de vin rouge et de vin blanc sont calculées à partir des stocks enregistrés.

### Découverte automatique Home Assistant

Les capteurs utilisent le mécanisme MQTT Discovery de Home Assistant.

Lors de l'activation, les entités sont créées automatiquement dans Home Assistant.

Les quatre capteurs sont regroupés sous un même appareil :

**Ma cave à vin**

Les informations sont actualisées périodiquement, selon une fréquence de 10 secondes.

### Désactivation des capteurs

Lorsque la publication est désactivée, l'application demande la suppression des configurations MQTT Discovery et des valeurs conservées pour les capteurs précédemment publiés.

La désactivation de cette fonctionnalité ne supprime aucune donnée de votre cave.

---

## Données et fonctionnement local

Ma cave à vin fonctionne directement dans son application complémentaire Home Assistant.

Les données sont stockées localement dans une base de données SQLite.

Le fichier principal de données est :

`/data/caveavin.db`

Les photographies sont conservées dans le dossier :

`/data/photos/`

Les sauvegardes sont stockées dans l'espace de données de l'application.

L'ensemble de ces données est conservé dans le répertoire persistant `/data`, ce qui permet de retrouver les informations après un redémarrage de l'add-on.

L'application ne nécessite pas de service externe pour le stockage courant de ses données.

MQTT constitue une fonctionnalité complémentaire permettant de transmettre les statistiques de la cave à Home Assistant.

---

## Sécurité et protection des données

Les données de Ma cave à vin sont stockées localement dans l'espace de stockage de l'add-on.

L'accès à l'application s'effectue depuis Home Assistant via Ingress.

Il est recommandé de conserver des sauvegardes régulières afin de limiter les risques de perte de données.

---

## Assistance et dépannage

En cas de problème :

1. Vérifiez que l'add-on **Ma cave à vin** est démarré dans Home Assistant.
2. Consultez les journaux de l'application complémentaire.
3. Vérifiez que les options de configuration sont correctement renseignées.
4. Si les photographies ne s'affichent pas, vérifiez leur présence dans le dossier de stockage.
5. Si les sauvegardes ne fonctionnent pas, vérifiez les options de sauvegarde.
6. Si les capteurs MQTT ne fonctionnent pas, vérifiez que le broker MQTT est opérationnel et que l'option `mqtt_sensors_enabled` est activée.

---

## Évolutions

Ma cave à vin est conçue pour évoluer progressivement afin d'enrichir les fonctionnalités de gestion et de suivi de votre collection.

Les fonctionnalités disponibles peuvent évoluer au fil des versions de l'application.
