from django.contrib.auth.models import User
from django.db.models.signals import post_save
from django.dispatch import receiver

from .models import Profile


@receiver(post_save, sender=User)
def ensure_profile(sender, instance, created, **kwargs):
    profile, _ = Profile.objects.get_or_create(user=instance)
    desired_role = 'admin' if instance.is_superuser else profile.role
    if desired_role != profile.role:
        Profile.objects.filter(pk=profile.pk).update(role=desired_role)
