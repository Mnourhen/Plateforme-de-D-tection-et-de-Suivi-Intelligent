from django.db import models

class RobotStatus(models.Model):
    battery = models.IntegerField()
    speed = models.FloatField()
    mode = models.CharField(max_length=20)
    created_at = models.DateTimeField(auto_now_add=True)


import hashlib
class Detection(models.Model):
    name = models.CharField(max_length=100)
    serial_number = models.CharField(max_length=100, blank=True, null=True)
    image = models.ImageField(upload_to='detections/')
    image_hash = models.CharField(max_length=32, unique=True, blank=True, null=True) # Stocke le MD5
    confidence = models.FloatField()
    position = models.CharField(max_length=100)
    created_at = models.DateTimeField(auto_now_add=True)
    updated_at = models.DateTimeField(auto_now=True)

from django.contrib.auth.models import User

class UserProfile(models.Model):
    user = models.OneToOneField(User, on_delete=models.CASCADE)
    role = models.CharField(max_length=50)
    created_at = models.DateTimeField(auto_now_add=True)

    def __str__(self):
        return self.user.username
