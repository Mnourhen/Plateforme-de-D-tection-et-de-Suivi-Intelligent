# Interface de Supervision et d'Exécution IA pour Robot Mobile

## Fonctionnalités principales

### Flux vidéo en temps réel
- Affichage du flux caméra du robot.
- Visualisation des résultats de détection IA en temps réel.

### Gestion du modèle IA
- Exécution du modèle de détection des immobilisations.
- Choix du mode d'inférence :
  - Exécution locale sur Raspberry Pi.
  - Exécution distante sur PC.

### Gestion des immobilisations
- Enregistrement et suivi des immobilisations.
- Détection et prévention des doublons.
- Gestion des informations associées et calcul de l'amortissement.

### Authentification et gestion des accès
- Authentification des utilisateurs.
- Gestion des rôles et des permissions.
- Accès sécurisé aux fonctionnalités de la plateforme.

## Architecture du système

![Architecture du système](interface_robot/images/architecture.png)
## 🛠️ Technologies utilisées

- Python
- Django
- HTML / CSS / JavaScript
- OpenCV
- YOLOv8
- ONNX Runtime
- Prometheus
- WebSocket