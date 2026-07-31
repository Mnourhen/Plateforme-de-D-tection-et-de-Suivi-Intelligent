
import json
import base64
import cv2
import numpy as np
import asyncio
import hashlib
import secrets
import time
from channels.generic.websocket import AsyncWebsocketConsumer
from channels.db import database_sync_to_async
from ultralytics import YOLO
from django.core.files.base import ContentFile
from .models import Detection
import time

# Historique : { "NomObjet": {"x": 0, "y": 0, "ts": 0} }
_last_positions = {}

def is_worthy_of_saving(name, x, y):
    now = time.monotonic()
    last = _last_positions.get(name)

    # Si on n'a jamais vu cet objet, on enregistre
    if not last:
        _last_positions[name] = {"x": x, "y": y, "ts": now}
        return True

    # Calcul de la distance (pixels) et du temps (secondes)
    dist = ((x - last["x"])**2 + (y - last["y"])**2)**0.5
    time_delta = now - last["ts"]

    # SEUILS : 50px de déplacement OU 5 secondes d'attente
    if dist > 50 or time_delta > 5:
        _last_positions[name] = {"x": x, "y": y, "ts": now}
        return True
    
    return False
# ─────────────────────────────────────────────────────────────────────────────
# THROTTLING CONFIGURATION
# ─────────────────────────────────────────────────────────────────────────────
# Délai minimum (en secondes) entre deux enregistrements du même objet.
# Ex: 10 → un même objet ne sera sauvegardé qu'une fois toutes les 10 secondes.
SAVE_COOLDOWN_SECONDS = 10

# Dictionnaire global : { nom_objet -> timestamp_dernier_enregistrement }
_last_saved: dict[str, float] = {}

# ─────────────────────────────────────────────────────────────────────────────
# CHARGEMENT DU MODÈLE YOLO
# ─────────────────────────────────────────────────────────────────────────────
yolo_model = None

def get_yolo_model():
    """Charge le modèle uniquement à la première demande et le garde en mémoire."""
    global yolo_model
    if yolo_model is None:
        print("⏳ Premier flux vidéo détecté : Chargement du modèle YOLOv8n en mémoire...")
        try:
            yolo_model = YOLO("best2.pt")
            print("🚀 Modèle YOLOv8n chargé avec succès !")
        except Exception as e:
            print(f"❌ Erreur lors du chargement de YOLOv8: {e}")
    return yolo_model


# ─────────────────────────────────────────────────────────────────────────────
# TRAITEMENT DE LA FRAME
# ─────────────────────────────────────────────────────────────────────────────
def process_yolo_frame(frame):
    """
    - Hash calculé sur l'image brute (stable).
    - Retourne l'image annotée pour le dashboard et la BDD.
    """
    # 1. Hash stable sur l'image brute
    _, raw_out = cv2.imencode(".jpg", frame)
    img_hash = hashlib.md5(raw_out.tobytes()).hexdigest()

    # 2. Inférence YOLO + annotation
    model = get_yolo_model()
    results = model(frame, verbose=False)
    annotated = results[0].plot()

    # 3. Encodage de l'image annotée
    _, annotated_out = cv2.imencode(".jpg", annotated)
    annotated_bytes = annotated_out.tobytes()
    b64_out = base64.b64encode(annotated_bytes).decode()

    # 4. Extraction de la meilleure détection
    detection_data = None
    boxes = results[0].boxes
    if boxes is not None and len(boxes) > 0:
        best_box = sorted(boxes, key=lambda x: float(x.conf), reverse=True)[0]

        class_id  = int(best_box.cls[0])
        name      = results[0].names[class_id]
        confidence = float(best_box.conf[0])
        coords    = best_box.xyxy[0].tolist()
        position  = f"[{','.join(f'{c:.1f}' for c in coords)}]"

        detection_data = {
            "name":       name,
            "confidence": confidence,
            "position":   position,
            "img_hash":   img_hash,
        }

    return b64_out, detection_data, annotated_bytes


# ─────────────────────────────────────────────────────────────────────────────
# VÉRIFICATION DU THROTTLING (en mémoire, côté Python, pas de requête BDD)
# ─────────────────────────────────────────────────────────────────────────────
def should_save(name: str) -> bool:
    """
    Retourne True si l'objet 'name' n'a pas été sauvegardé
    depuis SAVE_COOLDOWN_SECONDS secondes.
    """
    now = time.monotonic()
    last = _last_saved.get(name, 0.0)

    if now - last >= SAVE_COOLDOWN_SECONDS:
        _last_saved[name] = now   # On met à jour le timestamp
        return True

    remaining = SAVE_COOLDOWN_SECONDS - (now - last)
    print(f"⏱️  Throttle actif pour '{name}' — attendre encore {remaining:.1f}s")
    return False


# ─────────────────────────────────────────────────────────────────────────────
# CONSUMERS WEBSOCKET
# ─────────────────────────────────────────────────────────────────────────────

class ControlConsumer(AsyncWebsocketConsumer):
    async def connect(self):
        await self.channel_layer.group_add("control", self.channel_name)
        await self.accept()

    async def disconnect(self, code):
        await self.channel_layer.group_discard("control", self.channel_name)

    async def control_command(self, event):
        await self.send(json.dumps({"mode": event["mode"]}))


class VideoConsumer(AsyncWebsocketConsumer):
    """
    Reçoit les frames brutes depuis le RPi,
    fait l'inférence YOLOv8 côté Django,
    renvoie l'image annotée au dashboard.
    """

    async def connect(self):
        await self.channel_layer.group_add("dashboard", self.channel_name)
        await self.accept()
        print("🔌 Connexion établie sur la WebSocket Vidéo Serveur (API)")

    async def disconnect(self, code):
        await self.channel_layer.group_discard("dashboard", self.channel_name)
    async def receive(self, text_data):
        try:
            data = json.loads(text_data)
            b64 = data.get("image", "")
            if not b64:
                return

            # Décodage
            buf = base64.b64decode(b64)
            arr = np.frombuffer(buf, np.uint8)
            frame = cv2.imdecode(arr, cv2.IMREAD_COLOR)
            if frame is None:
                return

            # Inférence (Non-bloquant)
            b64_out, det_data, annotated_bytes = await asyncio.to_thread(
                process_yolo_frame, frame
            )

            # --- LOGIQUE DE FILTRAGE UNIQUE (spatial + temporel en DB) ---
            if det_data and det_data["confidence"] > 0.5:
                await sync_handle_incoming_detection(
                    image_bytes=annotated_bytes,
                    img_hash=det_data["img_hash"],
                    name=det_data["name"],
                    confidence=det_data["confidence"],
                    position=det_data["position"],
                )

            # Diffusion de l'image annotée (Toujours envoyé au dashboard)
            await self.channel_layer.group_send("dashboard", {
                "type": "video.frame",
                "image": b64_out,
            })

        except Exception as e:
            print(f"❌ Erreur traitement VideoConsumer: {e}")
    async def video_frame(self, event):
        await self.send(json.dumps({"image": event["image"]}))


class VideoRpiConsumer(AsyncWebsocketConsumer):
    """
    Reçoit les frames déjà annotées depuis le RPi (inférence YOLOv8 côté RPi),
    les relaie directement au dashboard sans ré-inférence.
    """

    async def connect(self):
        await self.channel_layer.group_add("dashboard", self.channel_name)
        await self.accept()
        print("🔌 Connexion établie sur la WebSocket Vidéo RPi")

    async def disconnect(self, code):
        await self.channel_layer.group_discard("dashboard", self.channel_name)

    async def receive(self, text_data):
        try:
            data = json.loads(text_data)
            await self.channel_layer.group_send("dashboard", {
                "type":  "video.frame",
                "image": data.get("image", ""),
            })
        except Exception as e:
            print(f"❌ Erreur traitement VideoRpiConsumer: {e}")

    async def video_frame(self, event):
        await self.send(json.dumps({"image": event["image"]}))


# ─────────────────────────────────────────────────────────────────────────────
# GESTION DE LA BASE DE DONNÉES
# ─────────────────────────────────────────────────────────────────────────────

def parse_position(position_str: str) -> list:
    """Convertit '[x1,y1,x2,y2]' en liste de floats."""
    try:
        return [float(x) for x in position_str.strip("[]").split(",")]
    except:
        return []


def is_spatial_duplicate(name: str, new_position_str: str, threshold_px: int = 50) -> bool:
    """
    Vérifie si une détection avec le MÊME NOM et POSITION TRÈS PROCHE
    existe déjà dans les X dernières détections.

    Args:
        name: Nom de l'objet détecté
        new_position_str: Position au format '[x1,y1,x2,y2]'
        threshold_px: Distance max en pixels pour considérer comme doublon (défaut: 50px)

    Returns:
        True si doublon spatial trouvé, False sinon
    """
    new_coords = parse_position(new_position_str)
    if not new_coords or len(new_coords) != 4:
        return False

    x1_new, y1_new, x2_new, y2_new = new_coords
    center_x_new = (x1_new + x2_new) / 2
    center_y_new = (y1_new + y2_new) / 2

    # Cherche dans les 5 dernières détections du même objet
    recent = Detection.objects.filter(name=name).order_by("-created_at")[:5]

    for det in recent:
        old_coords = parse_position(det.position)
        if not old_coords or len(old_coords) != 4:
            continue

        x1_old, y1_old, x2_old, y2_old = old_coords
        center_x_old = (x1_old + x2_old) / 2
        center_y_old = (y1_old + y2_old) / 2

        # Distance euclidienne entre les deux centres
        distance = ((center_x_new - center_x_old) ** 2 + (center_y_new - center_y_old) ** 2) ** 0.5

        if distance < threshold_px:
            print(f"ℹ️  Doublon spatial bloqué : '{name}' à distance {distance:.1f}px "
                  f"(threshold={threshold_px}px)")
            return True

    return False


def handle_incoming_detection(
    image_bytes: bytes,
    img_hash: str,
    name: str,
    confidence: float,
    position: str,
    custom_serial_number: str = None,
):
    """
    Vérifie l'unicité via la POSITION SPATIALE (même nom + position proche = doublon).
    Le throttling temporel a déjà été appliqué en amont (should_save).
    """
    print(f"🔍 handle_incoming_detection appelé pour '{name}' conf={confidence:.2f}")
    
    if is_spatial_duplicate(name, position, threshold_px=50):
        print(f"🚫 Doublon spatial bloqué pour '{name}'")
        return None

    print(f"✅ Pas de doublon, sauvegarde en cours pour '{name}'")
    # Vérification doublon par position spatiale

    # Nouvelle détection → enregistrement
    serial = custom_serial_number or f"SN-{secrets.token_hex(4).upper()}"

    new_detection = Detection(
        name=name,
        confidence=confidence,
        position=position,
        image_hash=img_hash,
        serial_number=serial,
    )

    file_name = f"detection_{img_hash[:8]}.jpg"
    new_detection.image.save(file_name, ContentFile(image_bytes), save=False)
    new_detection.save()

    print(f"💾 Sauvegardé : '{name}' (conf={confidence:.2f}, SN={serial}, pos={position})")
    return new_detection


sync_handle_incoming_detection = database_sync_to_async(handle_incoming_detection)