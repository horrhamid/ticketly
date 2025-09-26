from django.contrib.auth import get_user_model
from rest_framework import status
from rest_framework.test import APITestCase

User = get_user_model()


class TicketWorkflowTests(APITestCase):
    def setUp(self):
        self.customer = User.objects.create_user(email="customer@example.com", password="pass12345")
        self.other_customer = User.objects.create_user(email="other@example.com", password="pass12345")
        self.agent = User.objects.create_user(
            email="agent@example.com", password="pass12345", role=User.Roles.AGENT
        )

    def test_customer_creates_ticket_and_visibility(self):
        self.client.force_authenticate(user=self.customer)
        response = self.client.post(
            "/api/v1/tickets/",
            {"title": "Printer issue", "description": "It is jammed.", "priority": "high"},
            format="json",
        )
        self.assertEqual(response.status_code, status.HTTP_201_CREATED)
        ticket_id = response.data["id"]
        self.assertEqual(response.data["status"], "open")
        self.assertIsNone(response.data["assigned_to"])

        self.client.force_authenticate(user=self.other_customer)
        list_response = self.client.get("/api/v1/tickets/")
        self.assertEqual(list_response.status_code, status.HTTP_200_OK)
        self.assertEqual(list_response.data["count"], 0)

        self.client.force_authenticate(user=self.agent)
        list_all = self.client.get("/api/v1/tickets/")
        self.assertEqual(list_all.status_code, status.HTTP_200_OK)
        self.assertEqual(list_all.data["count"], 1)
        self.assertEqual(list_all.data["results"][0]["id"], ticket_id)

    def test_assignment_and_status_flow(self):
        self.client.force_authenticate(user=self.customer)
        create_response = self.client.post(
            "/api/v1/tickets/",
            {"title": "Network down", "description": "Cannot access internet."},
            format="json",
        )
        ticket_id = create_response.data["id"]

        self.client.force_authenticate(user=self.agent)
        assign_url = f"/api/v1/tickets/{ticket_id}/assign/"
        assign_response = self.client.post(assign_url, format="json")
        self.assertEqual(assign_response.status_code, status.HTTP_200_OK)
        self.assertEqual(assign_response.data["assigned_to"]["email"], self.agent.email)

        status_url = f"/api/v1/tickets/{ticket_id}/status/"
        in_progress = self.client.post(status_url, {"status": "in_progress"}, format="json")
        self.assertEqual(in_progress.status_code, status.HTTP_200_OK)
        self.assertEqual(in_progress.data["status"], "in_progress")

        resolved = self.client.post(status_url, {"status": "resolved"}, format="json")
        self.assertEqual(resolved.status_code, status.HTTP_200_OK)
        self.assertEqual(resolved.data["status"], "resolved")

        self.client.force_authenticate(user=self.customer)
        closed = self.client.post(status_url, {"status": "closed"}, format="json")
        self.assertEqual(closed.status_code, status.HTTP_200_OK)
        self.assertEqual(closed.data["status"], "closed")

    def test_customer_internal_comment_forced_public(self):
        self.client.force_authenticate(user=self.customer)
        create_response = self.client.post(
            "/api/v1/tickets/",
            {"title": "App crash", "description": "Crash on launch."},
            format="json",
        )
        ticket_id = create_response.data["id"]

        comment_response = self.client.post(
            f"/api/v1/tickets/{ticket_id}/comments",
            {"body": "Any update?", "is_internal": True},
            format="json",
        )
        self.assertEqual(comment_response.status_code, status.HTTP_201_CREATED)
        self.assertFalse(comment_response.data["is_internal"])
        self.assertEqual(comment_response.data["author"]["email"], self.customer.email)
