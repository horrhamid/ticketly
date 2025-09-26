import uuid

from django.contrib.auth.base_user import BaseUserManager
from django.contrib.auth.models import AbstractUser
from django.core.exceptions import ValidationError
from django.db import models
from django.utils.translation import gettext_lazy as _


class UserManager(BaseUserManager):
    use_in_migrations = True

    def create_user(self, email, password=None, **extra_fields):
        if not email:
            raise ValueError("The email must be set")
        email = self.normalize_email(email)
        extra_fields.setdefault("role", self.model.Roles.CUSTOMER)
        user = self.model(email=email, **extra_fields)
        user.set_password(password)
        user.save(using=self._db)
        return user

    def create_superuser(self, email, password=None, **extra_fields):
        extra_fields.setdefault("is_staff", True)
        extra_fields.setdefault("is_superuser", True)
        extra_fields.setdefault("role", self.model.Roles.ADMIN)

        if extra_fields.get("is_staff") is not True:
            raise ValueError("Superuser must have is_staff=True.")
        if extra_fields.get("is_superuser") is not True:
            raise ValueError("Superuser must have is_superuser=True.")

        return self.create_user(email, password, **extra_fields)


class User(AbstractUser):
    class Roles(models.TextChoices):
        CUSTOMER = "customer", "Customer"
        AGENT = "agent", "Agent"
        ADMIN = "admin", "Admin"

    username = models.CharField(
        _("username"),
        max_length=150,
        blank=True,
        null=True,
        help_text=_("Optional username."),
    )
    email = models.EmailField(_("email address"), unique=True)
    role = models.CharField(max_length=20, choices=Roles.choices, default=Roles.CUSTOMER)

    USERNAME_FIELD = "email"
    REQUIRED_FIELDS: list[str] = []

    objects = UserManager()

    def __str__(self) -> str:
        return self.email


class Ticket(models.Model):
    class Priority(models.TextChoices):
        LOW = "low", "Low"
        NORMAL = "normal", "Normal"
        HIGH = "high", "High"
        URGENT = "urgent", "Urgent"

    class Status(models.TextChoices):
        OPEN = "open", "Open"
        IN_PROGRESS = "in_progress", "In Progress"
        RESOLVED = "resolved", "Resolved"
        CLOSED = "closed", "Closed"

    id = models.UUIDField(primary_key=True, default=uuid.uuid4, editable=False)
    title = models.CharField(max_length=140)
    description = models.TextField(max_length=10_000)
    priority = models.CharField(
        max_length=20, choices=Priority.choices, default=Priority.NORMAL
    )
    status = models.CharField(max_length=20, choices=Status.choices, default=Status.OPEN)
    created_by = models.ForeignKey(
        User, related_name="created_tickets", on_delete=models.CASCADE
    )
    assigned_to = models.ForeignKey(
        User,
        related_name="assigned_tickets",
        on_delete=models.SET_NULL,
        blank=True,
        null=True,
    )
    created_at = models.DateTimeField(auto_now_add=True)
    updated_at = models.DateTimeField(auto_now=True)

    class Meta:
        ordering = ["-created_at"]

    def __str__(self) -> str:
        return f"{self.title} ({self.status})"

    def clean(self) -> None:
        if self.assigned_to and self.assigned_to.role != User.Roles.AGENT:
            raise ValidationError({"assigned_to": "Assignee must be an agent."})

    def can_view(self, user: User) -> bool:
        if not user or not user.is_authenticated:
            return False
        if user.role == User.Roles.ADMIN:
            return True
        if user == self.created_by:
            return True
        if self.assigned_to and user == self.assigned_to:
            return True
        return False

    def transition_to(self, new_status: str, actor: User) -> None:
        if new_status not in Ticket.Status.values:
            raise ValidationError({"status": "Invalid status."})

        if self.status == new_status:
            return

        allowed = {
            Ticket.Status.OPEN: {Ticket.Status.IN_PROGRESS},
            Ticket.Status.IN_PROGRESS: {Ticket.Status.RESOLVED},
            Ticket.Status.RESOLVED: {Ticket.Status.CLOSED},
            Ticket.Status.CLOSED: set(),
        }

        if new_status not in allowed[self.status]:
            raise ValidationError({"status": "Invalid status transition."})

        if actor.role in {User.Roles.AGENT, User.Roles.ADMIN}:
            self.status = new_status
            return

        if (
            self.status == Ticket.Status.RESOLVED
            and new_status == Ticket.Status.CLOSED
            and actor == self.created_by
        ):
            self.status = new_status
            return

        raise ValidationError({"status": "You cannot transition this ticket."})


class Comment(models.Model):
    id = models.UUIDField(primary_key=True, default=uuid.uuid4, editable=False)
    ticket = models.ForeignKey(Ticket, related_name="comments", on_delete=models.CASCADE)
    author = models.ForeignKey(User, related_name="comments", on_delete=models.CASCADE)
    body = models.TextField(max_length=5_000)
    is_internal = models.BooleanField(default=False)
    created_at = models.DateTimeField(auto_now_add=True)

    class Meta:
        ordering = ["created_at"]

    def __str__(self) -> str:
        return f"Comment by {self.author} on {self.ticket}"

    def can_view(self, user: User) -> bool:
        if not user or not user.is_authenticated:
            return False
        if self.is_internal and user.role == User.Roles.CUSTOMER:
            return False
        return self.ticket.can_view(user)
