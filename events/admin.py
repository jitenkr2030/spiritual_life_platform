from django.contrib import admin
from . import models
for name in dir(models):
    obj = getattr(models, name)
    try:
        if isinstance(obj, type) and issubclass(obj, __import__("django.db.models").db.models.Model) and obj.__module__ == models.__name__:
            admin.site.register(obj)
    except (TypeError, admin.sites.AlreadyRegistered):
        pass
