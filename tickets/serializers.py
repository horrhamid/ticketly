from typing import Any

from django.contrib.auth import get_user_model
from rest_framework import serializers

from .models import Comment, Ticket

User = get_user_model()


class UserSerializer(serializers.ModelSerializer):
    class Meta:
        model = User
        fields = ("id", "email", "role")
        read_only_fields = fields


class RegisterSerializer(serializers.ModelSerializer):
    password = serializers.CharField(write_only=True, min_length=8)
    role = serializers.ChoiceField(
        choices=User.Roles.choices, default=User.Roles.CUSTOMER, required=False
    )

    class Meta:
        model = User
        fields = ("id", "email", "password", "role")
        read_only_fields = ("id",)

    def create(self, validated_data: dict[str, Any]) -> User:
        request = self.context.get("request")
        desired_role = validated_data.pop("role", User.Roles.CUSTOMER)
        role = desired_role
        if not request or not request.user.is_authenticated or request.user.role != User.Roles.ADMIN:
            role = User.Roles.CUSTOMER
        user = User.objects.create_user(role=role, **validated_data)
        return user


class TicketSerializer(serializers.ModelSerializer):
    created_by = UserSerializer(read_only=True)
    assigned_to = UserSerializer(read_only=True)

    class Meta:
        model = Ticket
        fields = (
            "id",
            "title",
            "description",
            "priority",
            "status",
            "created_by",
            "assigned_to",
            "created_at",
            "updated_at",
        )
        read_only_fields = ("status", "created_by", "assigned_to", "created_at", "updated_at")


class TicketWriteSerializer(serializers.ModelSerializer):
    assigned_to = serializers.PrimaryKeyRelatedField(
        queryset=User.objects.filter(role=User.Roles.AGENT), required=False, allow_null=True
    )

    class Meta:
        model = Ticket
        fields = ("title", "description", "priority", "assigned_to")

    def validate(self, attrs: dict[str, Any]) -> dict[str, Any]:
        request = self.context.get("request")
        ticket: Ticket | None = getattr(self, "instance", None)

        if request and request.user.role == User.Roles.CUSTOMER and ticket:
            if ticket.status != Ticket.Status.OPEN and any(
                key in {"title", "description"} for key in attrs
            ):
                raise serializers.ValidationError(
                    "Customers can only edit open tickets.", code="forbidden_edit"
                )

        assigned = attrs.get("assigned_to")
        if assigned and request and request.user.role != User.Roles.ADMIN:
            raise serializers.ValidationError({"assigned_to": "Only admins may assign directly."})

        return attrs

    def create(self, validated_data: dict[str, Any]) -> Ticket:
        request = self.context.get("request")
        creator = request.user if request else None
        if not creator or not creator.is_authenticated:
            raise serializers.ValidationError("Authenticated user required.")
        ticket = Ticket(created_by=creator, **validated_data)
        ticket.full_clean()
        ticket.save()
        return ticket

    def update(self, instance: Ticket, validated_data: dict[str, Any]) -> Ticket:
        for field, value in validated_data.items():
            setattr(instance, field, value)
        instance.full_clean()
        instance.save()
        return instance


class CommentSerializer(serializers.ModelSerializer):
    author = UserSerializer(read_only=True)

    class Meta:
        model = Comment
        fields = ("id", "body", "is_internal", "author", "created_at")
        read_only_fields = ("id", "author", "created_at")


class CommentCreateSerializer(serializers.ModelSerializer):
    class Meta:
        model = Comment
        fields = ("body", "is_internal")

    def validate(self, attrs: dict[str, Any]) -> dict[str, Any]:
        request = self.context.get("request")
        if request and request.user.role == User.Roles.CUSTOMER:
            attrs["is_internal"] = False
        return attrs
