from django.contrib import admin
from .models import PlatformSetting, SupportTicket, Notification

admin.site.register(PlatformSetting)
admin.site.register(SupportTicket)
admin.site.register(Notification)
