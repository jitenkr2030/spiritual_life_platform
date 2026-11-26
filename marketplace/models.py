from django.db import models
from django.conf import settings
from core.models import TimestampedModel


class Seller(TimestampedModel):
    user = models.OneToOneField(settings.AUTH_USER_MODEL, on_delete=models.PROTECT, related_name="seller_account")
    store_name = models.CharField(max_length=160)
    gst_number = models.CharField(max_length=30, blank=True)
    commission_percent = models.DecimalField(max_digits=5, decimal_places=2, default=12)
    verified = models.BooleanField(default=False)

    def __str__(self):
        return self.store_name


class Product(TimestampedModel):
    seller = models.ForeignKey(Seller, on_delete=models.PROTECT, related_name="products")
    name = models.CharField(max_length=180)
    category = models.CharField(max_length=100)
    description = models.TextField(blank=True)
    price = models.DecimalField(max_digits=10, decimal_places=2)
    discount_percent = models.DecimalField(max_digits=5, decimal_places=2, default=0)
    stock = models.PositiveIntegerField(default=0)
    image_url = models.URLField(blank=True)
    is_prasad = models.BooleanField(default=False)
    temple = models.ForeignKey("temples.Temple", null=True, blank=True, on_delete=models.SET_NULL)
    festival_tag = models.CharField(max_length=80, blank=True)
    active = models.BooleanField(default=True)

    def __str__(self):
        return self.name


class CartItem(TimestampedModel):
    user = models.ForeignKey(settings.AUTH_USER_MODEL, on_delete=models.CASCADE, related_name="cart_items")
    product = models.ForeignKey(Product, on_delete=models.CASCADE)
    quantity = models.PositiveIntegerField(default=1)

    class Meta:
        unique_together = ("user", "product")


class WishlistItem(TimestampedModel):
    user = models.ForeignKey(settings.AUTH_USER_MODEL, on_delete=models.CASCADE, related_name="wishlist_items")
    product = models.ForeignKey(Product, on_delete=models.CASCADE)

    class Meta:
        unique_together = ("user", "product")


class Order(TimestampedModel):
    STATUS = [(x, x.replace("_", " ").title()) for x in ["pending", "paid", "shipped", "delivered", "cancelled", "returned", "refunded"]]
    user = models.ForeignKey(settings.AUTH_USER_MODEL, on_delete=models.PROTECT, related_name="marketplace_orders")
    order_number = models.CharField(max_length=30, unique=True, blank=True)
    status = models.CharField(max_length=30, choices=STATUS, default="pending")
    coupon_code = models.CharField(max_length=40, blank=True)
    discount_amount = models.DecimalField(max_digits=10, decimal_places=2, default=0)
    total = models.DecimalField(max_digits=12, decimal_places=2, default=0)
    shipping_address = models.TextField()
    tracking_number = models.CharField(max_length=80, blank=True)
    carrier = models.CharField(max_length=80, blank=True)
    return_requested = models.BooleanField(default=False)
    return_reason = models.TextField(blank=True)


class OrderItem(TimestampedModel):
    order = models.ForeignKey(Order, on_delete=models.CASCADE, related_name="items")
    product = models.ForeignKey(Product, on_delete=models.PROTECT)
    quantity = models.PositiveIntegerField(default=1)
    unit_price = models.DecimalField(max_digits=10, decimal_places=2)


class ProductReview(TimestampedModel):
    product = models.ForeignKey(Product, on_delete=models.CASCADE, related_name="reviews")
    user = models.ForeignKey(settings.AUTH_USER_MODEL, on_delete=models.CASCADE)
    rating = models.PositiveSmallIntegerField(default=5)
    comments = models.TextField(blank=True)

    class Meta:
        unique_together = ("product", "user")


class DonationCampaign(TimestampedModel):
    CATEGORY = [(x, x.replace("_", " ").title()) for x in ["temple", "gau_seva", "annadan", "charity", "community"]]
    title = models.CharField(max_length=180)
    organization = models.CharField(max_length=180)
    category = models.CharField(max_length=30, choices=CATEGORY, default="temple")
    temple = models.ForeignKey("temples.Temple", null=True, blank=True, on_delete=models.SET_NULL)
    description = models.TextField(blank=True)
    target_amount = models.DecimalField(max_digits=14, decimal_places=2, default=0)
    raised_amount = models.DecimalField(max_digits=14, decimal_places=2, default=0)
    verified = models.BooleanField(default=False)
    active = models.BooleanField(default=True)

    def __str__(self):
        return self.title


class Donation(TimestampedModel):
    FREQUENCY = [(x, x.title()) for x in ["one_time", "monthly", "yearly"]]
    campaign = models.ForeignKey(DonationCampaign, on_delete=models.PROTECT, related_name="donations")
    donor = models.ForeignKey(settings.AUTH_USER_MODEL, on_delete=models.PROTECT, related_name="donations")
    amount = models.DecimalField(max_digits=12, decimal_places=2)
    is_recurring = models.BooleanField(default=False)
    frequency = models.CharField(max_length=20, choices=FREQUENCY, default="one_time")
    tax_80g_eligible = models.BooleanField(default=True)
    receipt_number = models.CharField(max_length=40, unique=True)
    status = models.CharField(max_length=20, default="completed")
