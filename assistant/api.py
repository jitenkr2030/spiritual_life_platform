from rest_framework import permissions, serializers, status, viewsets
from rest_framework.decorators import api_view, permission_classes
from rest_framework.response import Response
from assistant.models import AIRecommendationLog, AssistantConversation, AssistantMessage
from assistant.services import generate_spiritual_assistant_reply


class AssistantMessageSerializer(serializers.ModelSerializer):
    class Meta:
        model = AssistantMessage
        fields = "__all__"


class AssistantConversationSerializer(serializers.ModelSerializer):
    messages = AssistantMessageSerializer(many=True, read_only=True)

    class Meta:
        model = AssistantConversation
        fields = "__all__"


class AIRecommendationLogSerializer(serializers.ModelSerializer):
    class Meta:
        model = AIRecommendationLog
        fields = "__all__"


class AssistantConversationViewSet(viewsets.ReadOnlyModelViewSet):
    serializer_class = AssistantConversationSerializer
    permission_classes = [permissions.IsAuthenticated]

    def get_queryset(self):
        return AssistantConversation.objects.filter(user=self.request.user).prefetch_related("messages")


@api_view(["POST"])
@permission_classes([permissions.IsAuthenticated])
def assistant_chat(request):
    prompt = (request.data.get("prompt") or request.data.get("message") or "").strip()
    if not prompt:
        return Response({"detail": "prompt is required."}, status=status.HTTP_400_BAD_REQUEST)
    conv_id = request.data.get("conversation_id")
    conv = AssistantConversation.objects.filter(pk=conv_id, user=request.user).first() if conv_id else None
    result = generate_spiritual_assistant_reply(request.user, prompt, conversation=conv)
    return Response(result, status=status.HTTP_201_CREATED)
