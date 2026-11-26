from django.db.models import F, Q
from rest_framework import permissions, serializers, status, viewsets
from rest_framework.decorators import action
from rest_framework.response import Response
from community.models import (
    Comment,
    CommunityGroup,
    ContentReport,
    DirectMessage,
    Follow,
    LiveAudioRoom,
    Post,
    PostReaction,
    SpiritualChallenge,
    TravelGroup,
)
from core.permissions import IsAdminRole, is_admin_user


class CommunityGroupSerializer(serializers.ModelSerializer):
    member_count = serializers.SerializerMethodField()

    class Meta:
        model = CommunityGroup
        fields = "__all__"
        read_only_fields = ["created_by", "members"]

    def get_member_count(self, obj):
        return obj.members.count()


class CommentSerializer(serializers.ModelSerializer):
    author_username = serializers.CharField(source="author.username", read_only=True)

    class Meta:
        model = Comment
        fields = "__all__"
        read_only_fields = ["author"]


class PostSerializer(serializers.ModelSerializer):
    author_username = serializers.CharField(source="author.username", read_only=True)
    comments = CommentSerializer(many=True, read_only=True)

    class Meta:
        model = Post
        fields = "__all__"
        read_only_fields = ["author", "likes_count", "is_approved"]


class FollowSerializer(serializers.ModelSerializer):
    class Meta:
        model = Follow
        fields = "__all__"
        read_only_fields = ["follower"]


class TravelGroupSerializer(serializers.ModelSerializer):
    member_count = serializers.SerializerMethodField()
    coordinator_name = serializers.CharField(source="coordinator.username", read_only=True)

    class Meta:
        model = TravelGroup
        fields = "__all__"
        read_only_fields = ["created_by", "members"]

    def get_member_count(self, obj):
        return obj.members.count()


class DirectMessageSerializer(serializers.ModelSerializer):
    sender_username = serializers.CharField(source="sender.username", read_only=True)

    class Meta:
        model = DirectMessage
        fields = "__all__"
        read_only_fields = ["sender"]


class LiveAudioRoomSerializer(serializers.ModelSerializer):
    host_username = serializers.CharField(source="host.username", read_only=True)

    class Meta:
        model = LiveAudioRoom
        fields = "__all__"
        read_only_fields = ["host", "participants"]


class SpiritualChallengeSerializer(serializers.ModelSerializer):
    participant_count = serializers.SerializerMethodField()

    class Meta:
        model = SpiritualChallenge
        fields = "__all__"
        read_only_fields = ["participants"]

    def get_participant_count(self, obj):
        return obj.participants.count()


class ContentReportSerializer(serializers.ModelSerializer):
    class Meta:
        model = ContentReport
        fields = "__all__"
        read_only_fields = ["reporter", "status", "moderator_notes"]


class CommunityGroupViewSet(viewsets.ModelViewSet):
    queryset = CommunityGroup.objects.all()
    serializer_class = CommunityGroupSerializer
    permission_classes = [permissions.IsAuthenticatedOrReadOnly]
    search_fields = ["name", "city", "category"]
    filterset_fields = ["city", "category", "is_private"]

    def perform_create(self, serializer):
        group = serializer.save(created_by=self.request.user)
        group.members.add(self.request.user)

    @action(detail=True, methods=["post"], permission_classes=[permissions.IsAuthenticated])
    def join(self, request, pk=None):
        group = self.get_object()
        group.members.add(request.user)
        return Response({"joined": True, "member_count": group.members.count()})

    @action(detail=True, methods=["post"], permission_classes=[permissions.IsAuthenticated])
    def leave(self, request, pk=None):
        group = self.get_object()
        group.members.remove(request.user)
        return Response({"joined": False, "member_count": group.members.count()})


class PostViewSet(viewsets.ModelViewSet):
    queryset = Post.objects.filter(is_approved=True).select_related("author", "group", "temple").prefetch_related("comments")
    serializer_class = PostSerializer
    permission_classes = [permissions.IsAuthenticatedOrReadOnly]
    search_fields = ["text", "location", "post_type"]
    filterset_fields = ["post_type", "group", "temple"]

    def perform_create(self, serializer):
        serializer.save(author=self.request.user)

    @action(detail=True, methods=["post"], permission_classes=[permissions.IsAuthenticated])
    def react(self, request, pk=None):
        post = self.get_object()
        rtype = request.data.get("reaction_type", "pranam")
        reaction, created = PostReaction.objects.get_or_create(
            post=post, user=request.user, defaults={"reaction_type": rtype}
        )
        if not created:
            reaction.delete()
            Post.objects.filter(pk=post.pk, likes_count__gt=0).update(likes_count=F("likes_count") - 1)
            post.refresh_from_db()
            return Response({"reacted": False, "likes_count": post.likes_count})
        Post.objects.filter(pk=post.pk).update(likes_count=F("likes_count") + 1)
        post.refresh_from_db()
        return Response({"reacted": True, "reaction_type": rtype, "likes_count": post.likes_count})

    @action(detail=True, methods=["post"], permission_classes=[permissions.IsAuthenticated])
    def comment(self, request, pk=None):
        post = self.get_object()
        text = (request.data.get("text") or "").strip()
        if not text:
            return Response({"detail": "Comment text required."}, status=status.HTTP_400_BAD_REQUEST)
        c = Comment.objects.create(post=post, author=request.user, text=text)
        return Response(CommentSerializer(c).data, status=status.HTTP_201_CREATED)


class FollowViewSet(viewsets.ModelViewSet):
    serializer_class = FollowSerializer
    permission_classes = [permissions.IsAuthenticated]

    def get_queryset(self):
        return Follow.objects.filter(follower=self.request.user)

    @action(detail=False, methods=["post"])
    def toggle(self, request):
        target_id = request.data.get("followed_id")
        if str(target_id) == str(request.user.id):
            return Response({"detail": "Cannot follow yourself."}, status=status.HTTP_400_BAD_REQUEST)
        existing = Follow.objects.filter(follower=request.user, followed_id=target_id).first()
        if existing:
            existing.delete()
            return Response({"following": False})
        Follow.objects.create(follower=request.user, followed_id=target_id)
        return Response({"following": True}, status=status.HTTP_201_CREATED)


class TravelGroupViewSet(viewsets.ModelViewSet):
    queryset = TravelGroup.objects.all().select_related("created_by", "coordinator")
    serializer_class = TravelGroupSerializer
    permission_classes = [permissions.IsAuthenticatedOrReadOnly]
    search_fields = ["title", "origin_city", "destination"]
    filterset_fields = ["origin_city", "destination", "travel_date", "verified_trip"]

    def perform_create(self, serializer):
        tg = serializer.save(created_by=self.request.user)
        tg.members.add(self.request.user)

    @action(detail=True, methods=["post"], permission_classes=[permissions.IsAuthenticated])
    def join(self, request, pk=None):
        tg = self.get_object()
        if tg.members.count() >= tg.max_members and not tg.members.filter(pk=request.user.pk).exists():
            return Response({"detail": "Yatra group is full."}, status=status.HTTP_409_CONFLICT)
        tg.members.add(request.user)
        return Response({"joined": True, "member_count": tg.members.count()})

    @action(detail=True, methods=["post"], permission_classes=[permissions.IsAuthenticated])
    def leave(self, request, pk=None):
        tg = self.get_object()
        tg.members.remove(request.user)
        return Response({"joined": False, "member_count": tg.members.count()})

    @action(detail=True, methods=["get", "post"], permission_classes=[permissions.IsAuthenticated])
    def messages(self, request, pk=None):
        tg = self.get_object()
        if not tg.members.filter(pk=request.user.pk).exists() and not is_admin_user(request.user):
            return Response({"detail": "Join the yatra group to view or send messages."}, status=status.HTTP_403_FORBIDDEN)
        if request.method == "GET":
            msgs = tg.messages.select_related("sender").order_by("created_at")
            return Response(DirectMessageSerializer(msgs, many=True).data)
        body = (request.data.get("body") or "").strip()
        if not body:
            return Response({"detail": "Message body required."}, status=status.HTTP_400_BAD_REQUEST)
        msg = DirectMessage.objects.create(sender=request.user, travel_group=tg, body=body)
        return Response(DirectMessageSerializer(msg).data, status=status.HTTP_201_CREATED)


class DirectMessageViewSet(viewsets.ModelViewSet):
    serializer_class = DirectMessageSerializer
    permission_classes = [permissions.IsAuthenticated]

    def get_queryset(self):
        return DirectMessage.objects.filter(Q(sender=self.request.user) | Q(recipient=self.request.user)).order_by("-created_at")

    def perform_create(self, serializer):
        serializer.save(sender=self.request.user)


class LiveAudioRoomViewSet(viewsets.ModelViewSet):
    queryset = LiveAudioRoom.objects.all()
    serializer_class = LiveAudioRoomSerializer
    permission_classes = [permissions.IsAuthenticatedOrReadOnly]
    filterset_fields = ["status"]

    def perform_create(self, serializer):
        room = serializer.save(host=self.request.user)
        room.participants.add(self.request.user)

    @action(detail=True, methods=["post"], permission_classes=[permissions.IsAuthenticated])
    def join(self, request, pk=None):
        room = self.get_object()
        room.participants.add(request.user)
        return Response({"joined": True, "participants": room.participants.count()})


class SpiritualChallengeViewSet(viewsets.ModelViewSet):
    queryset = SpiritualChallenge.objects.filter(active=True)
    serializer_class = SpiritualChallengeSerializer
    permission_classes = [permissions.IsAuthenticatedOrReadOnly]

    @action(detail=True, methods=["post"], permission_classes=[permissions.IsAuthenticated])
    def join(self, request, pk=None):
        ch = self.get_object()
        ch.participants.add(request.user)
        return Response({"joined": True, "participants": ch.participants.count()})


class ContentReportViewSet(viewsets.ModelViewSet):
    serializer_class = ContentReportSerializer
    permission_classes = [permissions.IsAuthenticated]

    def get_queryset(self):
        if is_admin_user(self.request.user):
            return ContentReport.objects.all()
        return ContentReport.objects.filter(reporter=self.request.user)

    def perform_create(self, serializer):
        serializer.save(reporter=self.request.user)

    @action(detail=True, methods=["post"], permission_classes=[IsAdminRole])
    def moderate(self, request, pk=None):
        report = self.get_object()
        report.status = request.data.get("status", "action_taken")
        report.moderator_notes = request.data.get("moderator_notes", "")
        report.save()
        if report.status == "action_taken" and report.post:
            report.post.is_approved = False
            report.post.save(update_fields=["is_approved", "updated_at"])
        return Response(ContentReportSerializer(report).data)
