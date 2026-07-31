from django.http import HttpResponse, JsonResponse
from .models import Detection
import json
from django.contrib.auth.decorators import login_required
import requests
from django.shortcuts import render
from django.views.decorators.csrf import csrf_exempt
from django.core.files.storage import FileSystemStorage
from django.db.models import Count
from django.db.models.functions import TruncDate
from datetime import timedelta
from django.utils.timezone import now
from django.db import models
from django.shortcuts import render, redirect
from django.contrib.auth import authenticate, login, logout
from django.contrib import messages
from django.contrib.auth.decorators import login_required
from .models import UserProfile
from django.contrib.auth.models import User
import secrets
from validate_email_address import validate_email
from django.utils.http import urlsafe_base64_encode
from django.utils.encoding import force_bytes
from .token import email_verification_token
from django.core.mail import send_mail
from django.utils.http import urlsafe_base64_decode
from django.utils.encoding import force_str
from django.contrib.auth.models import User
from django.shortcuts import render

def users_list(request):
    users = User.objects.all()
    return render(request, "users.html", {"users": users})
# views.py
import json
from django.http import JsonResponse
from django.views.decorators.csrf import csrf_exempt
from channels.layers import get_channel_layer
from asgiref.sync import async_to_sync

@csrf_exempt
def set_mode(request):
    """Reçoit le mode depuis le dashboard et l'envoie au RPi"""
    if request.method == "POST":
        data = json.loads(request.body)
        mode = data.get("mode")  # "rpi" ou "api"

        if mode not in ["rpi", "api"]:
            return JsonResponse({"error": "Mode invalide"}, status=400)

        # Envoyer la commande au RPi via le canal de contrôle
        channel_layer = get_channel_layer()
        async_to_sync(channel_layer.group_send)(
            "control",
            {
                "type": "control.command",
                "mode": mode
            }
        )
        return JsonResponse({"status": "ok", "mode": mode})

    return JsonResponse({"error": "POST requis"}, status=405)
#page principale home 
def home(request):
    detections = Detection.objects.all().order_by('-created_at')

    # REGROUPEMENT PAR TRANCHES DE 30 MINUTES
    grouped_by_time = defaultdict(list)
    
    for d in detections:
        # On arrondit la minute à la tranche de 30 min inférieure (ex: 14h25 -> 14h00, 14h42 -> 14h30)
        minute_arrondie = (d.created_at.minute // 30) * 30
        temps_cle = d.created_at.replace(minute=minute_arrondie, second=0, microsecond=0)
        label_temps = temps_cle.strftime('%H:%M')
        
        grouped_by_time[label_temps].append(d.confidence)
    total = detections.count()
    
    chart_labels = []
    chart_data = [] 
    derniere_periodes = list(grouped_by_time.keys())[-8:]

    for periode in derniere_periodes:
        confiances = grouped_by_time[periode]
        confiance_moyenne = sum(confiances) / len(confiances) # Moyenne entre 0.0 et 1.0
        
        # 🎯 Conversion de la valeur brute en 5 Niveaux distincts (0 à 4)
        if confiance_moyenne >= 0.85:
            niveau = 4  # Excellent (Vert éclatant)
        elif confiance_moyenne >= 0.70:
            niveau = 3  # Bon (Vert/Cyan)
        elif confiance_moyenne >= 0.50:
            niveau = 2  # Moyen (Jaune)
        elif confiance_moyenne >= 0.35:
            niveau = 1  # Faible (Orange)
        else:
            niveau = 0  # Critique (Rouge)
            
        chart_labels.append(periode)
        chart_data.append(niveau)
   

    context = {
        "battery": 87,
        "speed": 0.6,
        "total_detections": Detection.objects.count(),
        'detections': detections[:10],  
        'total': total,
        "chart_labels": chart_labels,
        "chart_data": chart_data,

    }
 
    return render(request, "home.html", context)

import uuid
@csrf_exempt
def receive(request):

    
    # Récupération image
    
    '''fs = FileSystemStorage(location="media2/")
     filename = fs.save(image.name, image)'''
    if request.method != "POST":
        return JsonResponse({"error": "Méthode non autorisée"}, status=405)

    image = request.FILES.get("image")

    if image is None:
        return JsonResponse({"error": "Aucune image reçue"}, status=400)

    raw_data = request.POST.get("detections")

    try:
        detections = json.loads(raw_data) if raw_data else []

    except json.JSONDecodeError:
        return JsonResponse({"error": "JSON invalide"}, status=400)

    # Sauvegarder chaque détection
    for d in detections:

        label = d.get("objet", "unknown")
        conf = d.get("confiance", 0)
        #  Extraction des coordonnées cartésiennes de la carte renvoyées par le robot
        x_carte = d.get("x_carte", 0.0)
        y_carte = d.get("y_carte", 0.0)
        
        # Conversion des mètres en centimètres 
        cm_devant = abs(round(x_carte * 100, 1))
        cm_lateral = abs(round(y_carte * 100, 1))
        
        # Détermination de la direction latérale (ROS2 : Y positif = Gauche, Y négatif = Droite)
        direction_y = "gauche" if y_carte >= 0 else "droite"
        
        # Construction de votre phrase d'exemple personnalisée
        phrase_position = f"devant {cm_devant}cm et {direction_y} {cm_lateral}cm"

        detection = Detection(
            serial_number=str(uuid.uuid4())[:8],
            name=label,
            confidence=conf,
            position=phrase_position
        )

        # sauvegarde image
        detection.image.save(
            f"result_{uuid.uuid4()}.jpg",
            image,
            save=True
        )

    return JsonResponse({
        "status": "success",
        
        "detections_count": len(detections)
    })

#create chart de Statistiques d'Inspection
def chart_data(request):
    last_7_days = now() - timedelta(days=6)

    detections = Detection.objects.filter(created_at__date__gte=last_7_days)

    # Regrouper par jour
    data = (
        detections
        .annotate(day=TruncDate('created_at'))
        .values('day')
        .annotate(
            total=Count('id'),
        )
        .order_by('day')
    )

    jours = []
    total = []

    for item in data:
        jours.append(item['day'].strftime("%d/%m"))
        total.append(item['total'])

    return JsonResponse({
        "jours": jours,
        "total": total,
    })


 #liste de image par classe   
from django.shortcuts import render
from django.utils import timezone
from django.contrib import messages
from datetime import datetime
from collections import defaultdict
from .models import Detection

def detections_list(request):
    detections = Detection.objects.all().order_by('-created_at')
    today = timezone.now().date()

    # Récupération des paramètres
    q = request.GET.get('q')
    date_from = request.GET.get('date_from')
    date_to = request.GET.get('date_to')

    # LOGIQUE DE VALIDATION DES DATES 
    error_found = False
    ALL_CLASSES = ['Ac', 'Chair', 'Cpu', 'Digital board', 'Fire Extinguisher', 'Keyboard', 'Light', 'Monitor', 'Mouse', 'Projector']
    if date_from or date_to:
        try:
            # Conversion des chaînes en objets date pour comparaison
            df_obj = datetime.strptime(date_from, '%Y-%m-%d').date() if date_from else None
            dt_obj = datetime.strptime(date_to, '%Y-%m-%d').date() if date_to else None

            # 1. Date début ne peut pas être dans le futur
            if df_obj and df_obj > today:
                messages.error(request, "La date de début ne peut pas être supérieure à aujourd'hui.")
                error_found = True

            # 2. Date fin ne peut pas être dans le futur
            if dt_obj and dt_obj > today:
                messages.error(request, "La date de fin ne peut pas dépasser la date d'aujourd'hui.")
                error_found = True

            # 3. Date début doit être inférieure à Date fin
            if df_obj and dt_obj and df_obj > dt_obj:
                messages.error(request, "La date de début doit être antérieure à la date de fin.")
                error_found = True

            # Si aucune erreur, on applique les filtres
            if not error_found:
                if df_obj:
                    detections = detections.filter(created_at__date__gte=df_obj)
                if dt_obj:
                    detections = detections.filter(created_at__date__lte=dt_obj)
            else:
                # En cas d'erreur, on peut décider de vider la liste ou garder tout
                detections = detections.none() 

        except ValueError:
            messages.error(request, "Format de date invalide.")
    
    # filtre par nom (indépendant des dates)
    # filtre par nom (indépendant des dates)
    if q:
        detections = detections.filter(name__icontains=q)

    # 1. Liste exhaustive de TOUTES tes classes possibles
    ALL_CLASSES = ['Ac', 'Chair', 'Cpu', 'Digital board', 'Fire Extinguisher', 'Keyboard', 'Light', 'Monitor', 'Mouse', 'Projector'] # Ajoute ou modifie tes classes ici (en minuscules pour correspondre à ton modèle)

    # 2. Initialisation du dictionnaire avec toutes les classes vides
    # On utilise .title() ou .upper() pour l'affichage propre dans le template
    grouped = {class_name.title(): [] for class_name in ALL_CLASSES}

    # 3. Remplissage du dictionnaire avec les détections existantes
    for d in detections:
        d.conf_percent = d.confidence * 100
        
        # On récupère le nom de la classe au propre pour faire la correspondance
        key_name = d.name.title()
        
        # Si la classe existe dans notre dictionnaire, on ajoute la détection
        if key_name in grouped:
            grouped[key_name].append(d)
        else:
            # Sécurité au cas où une nouvelle classe non listée dans ALL_CLASSES apparaîtrait
            grouped[key_name] = [d]

    #  Calcul du total des détections
    total_detections = detections.count()

    context = {
        "grouped_detections": grouped, # Plus besoin de dict(grouped), c'est déjà un vrai dict
        "total_detections": total_detections,
        "today": today.strftime('%Y-%m-%d'), 
    }

    return render(request, "detections_list.html", context)   
#page creation de compte 
def register_view(request):

    if request.method == 'POST':

        username = request.POST['username']
        email = request.POST['email']
        role = request.POST['role']

        if User.objects.filter(email=email).exists():
            messages.error(request, "email already exists")
            return redirect('register')

        if  validate_email(email):
           
            password = secrets.token_urlsafe(8)

            user = User.objects.create_user(
                username=username,
                email=email,
                password=password
            )
            user.is_active = False
            user.save() 
            # create profile
            UserProfile.objects.create(
                user=user,
                role=role
            )
        else :
            messages.error(request, "Invalid email address")
            return redirect('register')    
        
        uid = urlsafe_base64_encode(force_bytes(user.pk))

        token = email_verification_token.make_token(user)  
        # Dans views.py
        base_url = "http://gladis-unenvious-seymour.ngrok-free.dev"
        verification_link = f"{base_url}/activate/{uid}/{token}/"      
        send_mail(
            "Activate your Robot System account",
            f"""
        Hello {username}

        Your password is: {password}

        Click the link below to activate your account:

        {verification_link}
        """,
            "robot-system@gmail.com",
            [email],
        )
        return redirect('home')

    return render(request, 'register.html')

# activation de compte 
def activate_account(request, uidb64, token):

    try:
        uid = force_str(urlsafe_base64_decode(uidb64))
        user = User.objects.get(pk=uid)

    except:
        user = None

    if user and email_verification_token.check_token(user, token):

        user.is_active = True
        user.save()

        return HttpResponse("Account activated successfully")

    else:
        return HttpResponse("Activation link invalid")
#page d'authentification 
def login_view(request):
    if request.method == 'POST':
        username = request.POST['username']
        password = request.POST['password']

        user = authenticate(request, username=username, password=password)

        if user is not None:
            login(request, user)
            return redirect('home')
        else:
            messages.error(request, "Invalid credentials")
            return redirect('login')

    return render(request, 'login.html')
def logout_view(request):
    logout(request)
    return redirect('home')
from django.http import JsonResponse
from django.utils import timezone
from datetime import timedelta
from .models import Detection
import subprocess

def api_stats(request):
    """Compte les détections et calcule le % cette semaine vs semaine dernière."""
    now = timezone.now()
    
    # Cette semaine (lundi → aujourd'hui)
    start_this_week = now - timedelta(days=now.weekday())
    start_this_week = start_this_week.replace(hour=0, minute=0, second=0)
    
    # Semaine dernière
    start_last_week = start_this_week - timedelta(days=7)
    
    total = Detection.objects.count()
    this_week = Detection.objects.filter(created_at__gte=start_this_week).count()
    last_week = Detection.objects.filter(
        created_at__gte=start_last_week,
        created_at__lt=start_this_week
    ).count()
    
    # Calcul du pourcentage
    if last_week > 0:
        percent = round(((this_week - last_week) / last_week) * 100)
    elif this_week > 0:
        percent = 100
    else:
        percent = 0

    return JsonResponse({
        "total": total,
        "this_week": this_week,
        "last_week": last_week,
        "percent": percent,
    })


def api_alerts(request):
    """Retourne les alertes système : batterie RPi + dernières erreurs."""
    alerts = []

    # --- Batterie RPi via SSH ou fichier système ---
    try:
        result = subprocess.run(
            ["cat", "/sys/class/power_supply/BAT0/capacity"],
            capture_output=True, text=True, timeout=2
        )
        battery = int(result.stdout.strip())
        if battery < 30:
            alerts.append({
                "type": "warning",
                "title": "Batterie faible",
                "message": f"Niveau : {battery}%. Vérifiez la station de charge.",
                "time": "maintenant"
            })
    except:
        # RPi pas de batterie → alerte connexion
        alerts.append({
            "type": "info",
            "title": "Alimentation secteur",
            "message": "RPi alimenté via secteur.",
            "time": "–"
        })

    # --- Dernières détections avec faible confiance = alertes OCR ---
    low_conf = Detection.objects.filter(
        confidence__lt=0.6
    ).order_by("-created_at")[:3]
    
    for det in low_conf:
        delta = timezone.now() - det.created_at
        minutes = int(delta.total_seconds() / 60)
        time_str = f"{minutes} min" if minutes < 60 else f"{minutes // 60}h"
        alerts.append({
            "type": "error",
            "title": f"Confiance faible : {det.name}",
            "message": f"Score : {round(det.confidence * 100)}% — vérification requise.",
            "time": time_str
        })

    return JsonResponse({"alerts": alerts})
