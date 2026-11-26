from datetime import timedelta
from django.contrib.auth import authenticate, get_user_model, login, logout
from django.db import transaction
from django.utils import timezone
from rest_framework import permissions, serializers, status, viewsets
from rest_framework.decorators import action, api_view, permission_classes
from rest_framework.response import Response
from accounts.models import LoyaltyAccount, LoyaltyTransaction, Membership, ReferralReward, UserMembership, UserProfile
from accounts.services import (
    award_loyalty_points,
    ensure_user_account_records,
    redeem_loyalty_points,
    subscribe_user_membership,
)
from core.permissions import IsAdminRole, is_admin_user
from core.services import log_audit, notify_user

User = get_user_model()


class UserProfileSerializer(serializers.ModelSerializer):
    username = serializers.CharField(source="user.username", read_only=True)
    email = serializers.EmailField(source="user.email", required=False)
    first_name = serializers.CharField(source="user.first_name", required=False)
    last_name = serializers.CharField(source="user.last_name", required=False)

    class Meta:
        model = UserProfile
        fields = [
            "id",
            "username",
            "email",
            "first_name",
            "last_name",
            "role",
            "phone",
            "city",
            "preferred_language",
            "emergency_contact",
            "referral_code",
            "date_of_birth",
            "anniversary_date",
            "family_preferences",
            "verified",
        ]
        read_only_fields = ["referral_code", "verified"]

    def update(self, instance, validated_data):
        user_data = validated_data.pop("user", {})
        if user_data:
            for k, v in user_data.items():
                setattr(instance.user, k, v)
            instance.user.save()
        if not is_admin_user(self.context["request"].user):
            validated_data.pop("role", None)
        return super().update(instance, validated_data)


class MembershipSerializer(serializers.ModelSerializer):
    class Meta:
        model = Membership
        fields = "__all__"


class UserMembershipSerializer(serializers.ModelSerializer):
    membership_name = serializers.CharField(source="membership.name", read_only=True)

    class Meta:
        model = UserMembership
        fields = "__all__"
        read_only_fields = ["user", "starts_on", "ends_on", "status"]


class LoyaltyTransactionSerializer(serializers.ModelSerializer):
    class Meta:
        model = LoyaltyTransaction
        fields = "__all__"


class LoyaltyAccountSerializer(serializers.ModelSerializer):
    transactions = LoyaltyTransactionSerializer(many=True, read_only=True)

    class Meta:
        model = LoyaltyAccount
        fields = ["id", "user", "points", "transactions", "updated_at"]


class ReferralRewardSerializer(serializers.ModelSerializer):
    class Meta:
        model = ReferralReward
        fields = "__all__"


@api_view(["POST"])
@permission_classes([permissions.AllowAny])
def register_view(request):
    username = (request.data.get("username") or "").strip()
    password = request.data.get("password") or ""
    email = (request.data.get("email") or "").strip()
    role = request.data.get("role") or "customer"
    if role == "admin":
        role = "customer"
    referral_code = (request.data.get("referral_code") or "").strip()

    if not username or not password:
        return Response({"detail": "Username and password are required."}, status=status.HTTP_400_BAD_REQUEST)
    if User.objects.filter(username=username).exists():
        return Response({"detail": "Username already exists."}, status=status.HTTP_400_BAD_REQUEST)

    with transaction.atomic():
        user = User.objects.create_user(
            username=username,
            email=email,
            password=password,
            first_name=request.data.get("first_name", ""),
            last_name=request.data.get("last_name", ""),
        )
        referrer_profile = None
        if referral_code:
            referrer_profile = UserProfile.objects.filter(referral_code__iexact=referral_code).first()
        profile, _ = ensure_user_account_records(
            user, role=role, referred_by=referrer_profile.user if referrer_profile else None
        )
        profile.phone = request.data.get("phone", "")
        profile.city = request.data.get("city", "")
        profile.save()
        if referrer_profile:
            award_loyalty_points(referrer_profile.user, 150, f"Referral bonus for {user.username}", user.username)
            award_loyalty_points(user, 100, "Welcome referral bonus", referrer_profile.referral_code)
            ReferralReward.objects.create(
                referrer=referrer_profile.user, referred_user=user, points_awarded=150, status="credited"
            )
            notify_user(
                referrer_profile.user,
                "Referral Reward Credited",
                f"You earned 150 loyalty points for referring {user.username}!",
            )
        log_audit(user, "user_registered", "User", user.id, {"role": role}, request)
        login(request, user)
    return Response(
        {"id": user.id, "username": user.username, "role": profile.role, "referral_code": profile.referral_code},
        status=status.HTTP_201_CREATED,
    )


@api_view(["POST"])
@permission_classes([permissions.AllowAny])
def login_view(request):
    username = request.data.get("username", "")
    password = request.data.get("password", "")
    user = authenticate(request, username=username, password=password)
    if not user:
        return Response({"detail": "Invalid credentials."}, status=status.HTTP_401_UNAUTHORIZED)
    login(request, user)
    profile, loyalty = ensure_user_account_records(user)
    return Response(
        {
            "id": user.id,
            "username": user.username,
            "role": profile.role,
            "loyalty_points": loyalty.points,
        }
    )


@api_view(["POST"])
@permission_classes([permissions.IsAuthenticated])
def logout_view(request):
    logout(request)
    return Response({"detail": "Logged out."})


@api_view(["GET", "PATCH"])
@permission_classes([permissions.IsAuthenticated])
def profile_view(request):
    profile, _ = ensure_user_account_records(request.user)
    if request.method == "GET":
        return Response(UserProfileSerializer(profile, context={"request": request}).data)
    serializer = UserProfileSerializer(profile, data=request.data, partial=True, context={"request": request})
    serializer.is_valid(raise_exception=True)
    serializer.save()
    return Response(serializer.data)


class MembershipViewSet(viewsets.ModelViewSet):
    queryset = Membership.objects.filter(active=True)
    serializer_class = MembershipSerializer

    def get_permissions(self):
        if self.action in ("list", "retrieve"):
            return [permissions.AllowAny()]
        return [IsAdminRole()]


class UserMembershipViewSet(viewsets.ReadOnlyModelViewSet):
    serializer_class = UserMembershipSerializer
    permission_classes = [permissions.IsAuthenticated]

    def get_queryset(self):
        if is_admin_user(self.request.user):
            return UserMembership.objects.all()
        return UserMembership.objects.filter(user=self.request.user)

    @action(detail=False, methods=["post"])
    def subscribe(self, request):
        membership_id = request.data.get("membership_id")
        plan_code = request.data.get("plan_code")
        if membership_id:
            membership = Membership.objects.filter(id=membership_id, active=True).first()
        elif plan_code:
            membership = Membership.objects.filter(plan_code=plan_code, active=True).first()
        else:
            membership = None
        if not membership:
            return Response({"detail": "Membership plan not found."}, status=status.HTTP_404_NOT_FOUND)
        sub = subscribe_user_membership(request.user, membership, auto_renew=bool(request.data.get("auto_renew", False)))
        award_loyalty_points(request.user, 100, f"Subscribed to {membership.name}", str(sub.id))
        notify_user(request.user, "Membership Activated", f"Your {membership.name} membership is active until {sub.ends_on}.")
        return Response(UserMembershipSerializer(sub).data, status=status.HTTP_201_CREATED)

    @action(detail=True, methods=["post"])
    def renew(self, request, pk=None):
        sub = self.get_object()
        sub.ends_on = max(sub.ends_on, timezone.localdate()) + timedelta(days=sub.membership.duration_days)
        sub.status = "active"
        sub.save(update_fields=["ends_on", "status", "updated_at"])
        return Response(UserMembershipSerializer(sub).data)


class LoyaltyAccountViewSet(viewsets.ReadOnlyModelViewSet):
    serializer_class = LoyaltyAccountSerializer
    permission_classes = [permissions.IsAuthenticated]

    def get_queryset(self):
        ensure_user_account_records(self.request.user)
        if is_admin_user(self.request.user):
            return LoyaltyAccount.objects.all()
        return LoyaltyAccount.objects.filter(user=self.request.user)

    @action(detail=False, methods=["post"])
    def redeem(self, request):
        try:
            pts = int(request.data.get("points", 0))
        except (TypeError, ValueError):
            return Response({"detail": "Invalid points value."}, status=status.HTTP_400_BAD_REQUEST)
        reason = request.data.get("reason") or "Reward redemption"
        try:
            txn = redeem_loyalty_points(request.user, pts, reason)
        except ValueError as exc:
            return Response({"detail": str(exc)}, status=status.HTTP_400_BAD_REQUEST)
        return Response(LoyaltyTransactionSerializer(txn).data)


class ReferralRewardViewSet(viewsets.ReadOnlyModelViewSet):
    serializer_class = ReferralRewardSerializer
    permission_classes = [permissions.IsAuthenticated]

    def get_queryset(self):
        if is_admin_user(self.request.user):
            return ReferralReward.objects.all()
        return ReferralReward.objects.filter(referrer=self.request.user)
