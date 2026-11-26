from django.db import models
from django.conf import settings
from core.models import TimestampedModel
class Seller(TimestampedModel):
    user = models.OneToOneField(settings.AUTH_USER_MODEL, on_delete=models.PROTECT)
    store_name = models.CharField(max_length=160)
    verified = models.BooleanField(default=False)
class Product(TimestampedModel):
    seller = models.ForeignKey(Seller, on_delete=models.PROTECT)
    name = models.CharField(max_length=180)
    category = models.CharField(max_length=100)
    description = models.TextField(blank=True)
    price = models.DecimalField(max_digits=10, decimal_places=2)
    stock = models.PositiveIntegerField(default=0)
    active = models.BooleanField(default=True)
    def __str__(self): return self.name
class Order(TimestampedModel):
    user = models.ForeignKey(settings.AUTH_USER_MODEL, on_delete=models.PROTECT)
    status = models.CharField(max_length=30, default="pending")
    total = models.DecimalField(max_digits=12, decimal_places=2, default=0)
    shipping_address = models.TextField()
class OrderItem(TimestampedModel):
    order = models.ForeignKey(Order, on_delete=models.CASCADE, related_name="items")
    product = models.ForeignKey(Product, on_delete=models.PROTECT)
    quantity = models.PositiveIntegerField(default=1)
    unit_price = models.DecimalField(max_digits=10, decimal_places=2)
class DonationCampaign(TimestampedModel):
    title = models.CharField(max_length=180)
    organization = models.CharField(max_length=180)
    description = models.TextField(blank=True)
    verified = models.BooleanField(default=False)
    active = models.BooleanField(default=True)
class Donation(TimestampedModel):
    campaign = models.ForeignKey(DonationCampaign, on_delete=models.PROTECT)
    donor = models.ForeignKey(settings.AUTH_USER_MODEL, on_delete=models.PROTECT)
    amount = models.DecimalField(max_digits=12, decimal_places=2)
    receipt_number = models.CharField(max_length=40, unique=True)
