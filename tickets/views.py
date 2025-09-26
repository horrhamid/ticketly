from django.contrib.auth import get_user_model
from django.core.exceptions import ValidationError as DjangoValidationError
from django.shortcuts import get_object_or_404
from rest_framework import generics, mixins, status, viewsets
from rest_framework.decorators import action
from rest_framework.exceptions import PermissionDenied
from rest_framework.permissions import AllowAny, IsAuthenticated
from rest_framework.response import Response
from rest_framework.views import APIView
from rest_framework_simplejwt.serializers import TokenObtainPairSerializer
from rest_framework_simplejwt.views import TokenObtainPairView

from .models import Comment, Ticket
from .serializers import (
    CommentCreateSerializer,
    CommentSerializer,
    RegisterSerializer,
    TicketSerializer,
    TicketWriteSerializer,
    UserSerializer,
)

User = get_user_model()


class EmailTokenObtainPairSerializer(TokenObtainPairSerializer):
    username_field = User.EMAIL_FIELD


class EmailTokenObtainPairView(TokenObtainPairView):
    serializer_class = EmailTokenObtainPairSerializer


class RegisterView(generics.CreateAPIView):
    serializer_class = RegisterSerializer
    permission_classes = [AllowAny]


class MeView(APIView):
    permission_classes = [IsAuthenticated]

    def get(self, request):
        return Response(UserSerializer(request.user).data)


class TicketViewSet(viewsets.ModelViewSet):
    queryset = Ticket.objects.select_related("created_by", "assigned_to")

    def get_queryset(self):
        user = self.request.user
        qs = super().get_queryset()
        if not user.is_authenticated:
            return qs.none()
        mine_flag = self.request.query_params.get("mine")
        if user.role in {User.Roles.ADMIN, User.Roles.AGENT}:
            if mine_flag == "true" and user.role == User.Roles.AGENT:
                return qs.filter(assigned_to=user)
            return qs
        return qs.filter(created_by=user)

    def get_serializer_class(self):
        if self.action in {"create", "update", "partial_update"}:
            return TicketWriteSerializer
        return TicketSerializer

    def get_object(self):
        ticket = super().get_object()
        if not ticket.can_view(self.request.user):
            raise PermissionDenied("You do not have access to this ticket.")
        return ticket

    def create(self, request, *args, **kwargs):
        serializer = self.get_serializer(data=request.data)
        serializer.is_valid(raise_exception=True)
        ticket = serializer.save()
        read_serializer = TicketSerializer(ticket, context=self.get_serializer_context())
        headers = self.get_success_headers(read_serializer.data)
        return Response(read_serializer.data, status=status.HTTP_201_CREATED, headers=headers)

    def update(self, request, *args, **kwargs):
        kwargs.setdefault("partial", False)
        return self._update(request, *args, **kwargs)

    def partial_update(self, request, *args, **kwargs):
        kwargs.setdefault("partial", True)
        return self._update(request, *args, **kwargs)

    def _update(self, request, *args, **kwargs):
        partial = kwargs.pop("partial", False)
        instance = self.get_object()
        serializer = self.get_serializer(instance, data=request.data, partial=partial)
        serializer.is_valid(raise_exception=True)
        ticket = serializer.save()
        read_serializer = TicketSerializer(ticket, context=self.get_serializer_context())
        return Response(read_serializer.data)

    @action(detail=True, methods=["post"], url_path="assign")
    def assign(self, request, pk=None):
        ticket = self.get_object()
        user = request.user

        if user.role == User.Roles.AGENT:
            if ticket.assigned_to and ticket.assigned_to != user:
                return Response(
                    {"detail": "Ticket already assigned."}, status=status.HTTP_400_BAD_REQUEST
                )
            if ticket.assigned_to == user:
                serializer = TicketSerializer(ticket, context=self.get_serializer_context())
                return Response(serializer.data)
            ticket.assigned_to = user
        elif user.role == User.Roles.ADMIN:
            assignee_id = request.data.get("assigned_to")
            if not assignee_id:
                return Response(
                    {"assigned_to": "Provide an agent id."},
                    status=status.HTTP_400_BAD_REQUEST,
                )
            assignee = get_object_or_404(
                User.objects.filter(role=User.Roles.AGENT), pk=assignee_id
            )
            ticket.assigned_to = assignee
        else:
            raise PermissionDenied("You cannot assign tickets.")

        try:
            ticket.full_clean()
        except DjangoValidationError as exc:
            return Response(exc.message_dict, status=status.HTTP_400_BAD_REQUEST)

        ticket.save(update_fields=["assigned_to", "updated_at"])
        serializer = TicketSerializer(ticket, context=self.get_serializer_context())
        return Response(serializer.data)

    @action(detail=True, methods=["post"], url_path="status")
    def set_status(self, request, pk=None):
        ticket = self.get_object()
        new_status = request.data.get("status")
        if not new_status:
            return Response(
                {"status": "Status is required."}, status=status.HTTP_400_BAD_REQUEST
            )

        try:
            ticket.transition_to(new_status, request.user)
        except DjangoValidationError as exc:
            return Response(exc.message_dict, status=status.HTTP_400_BAD_REQUEST)

        ticket.save(update_fields=["status", "updated_at"])
        serializer = TicketSerializer(ticket, context=self.get_serializer_context())
        return Response(serializer.data)


class CommentViewSet(mixins.ListModelMixin, mixins.CreateModelMixin, viewsets.GenericViewSet):
    serializer_class = CommentSerializer

    def get_ticket(self) -> Ticket:
        if not hasattr(self, "_ticket"):
            self._ticket = get_object_or_404(Ticket, pk=self.kwargs["ticket_pk"])
        if not self._ticket.can_view(self.request.user):
            raise PermissionDenied("You do not have access to this ticket.")
        return self._ticket

    def get_queryset(self):
        ticket = self.get_ticket()
        qs = ticket.comments.select_related("author")
        if self.request.user.role == User.Roles.CUSTOMER:
            qs = qs.filter(is_internal=False)
        return qs

    def get_serializer_class(self):
        if self.action == "create":
            return CommentCreateSerializer
        return CommentSerializer

    def create(self, request, *args, **kwargs):
        ticket = self.get_ticket()
        user = self.request.user
        if user.role == User.Roles.AGENT and ticket.assigned_to and ticket.assigned_to != user:
            raise PermissionDenied("Only assigned agent may comment.")
        if user.role == User.Roles.AGENT and not ticket.assigned_to:
            raise PermissionDenied("Assign the ticket before commenting.")
        serializer = self.get_serializer(data=request.data)
        serializer.is_valid(raise_exception=True)
        comment = serializer.save(ticket=ticket, author=user)
        read_serializer = CommentSerializer(comment, context=self.get_serializer_context())
        headers = self.get_success_headers(read_serializer.data)
        return Response(read_serializer.data, status=status.HTTP_201_CREATED, headers=headers)
