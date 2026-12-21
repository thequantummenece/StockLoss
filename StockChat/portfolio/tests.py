from decimal import Decimal
from unittest import mock

from django.contrib.auth.models import User
from django.db.models.query import QuerySet
from django.test import TestCase
from django.urls import reverse

from .models import Portfolio


class PortfolioAddTests(TestCase):
    def setUp(self):
        self.user = User.objects.create_user(username="aady", password="pass12345")
        self.client.login(username="aady", password="pass12345")

    def add(self, quantity, invested):
        return self.client.post(reverse("portfolio"), {
            "ticker": "TCS",
            "stock_name": "Tata Consultancy Services",
            "quantity": quantity,
            "invested": invested,
        })

    def test_first_buy_creates_row(self):
        self.add(5, "100.00")
        holding = Portfolio.objects.get(user=self.user, ticker="TCS")
        self.assertEqual(holding.quantity, 5)
        self.assertEqual(holding.invested, Decimal("100.00"))

    def test_second_buy_adds_to_row(self):
        self.add(5, "100.00")
        self.add(3, "60.00")
        holding = Portfolio.objects.get(user=self.user, ticker="TCS")
        self.assertEqual(holding.quantity, 8)
        self.assertEqual(holding.invested, Decimal("160.00"))

    def test_concurrent_first_buy_adds_instead_of_crashing(self):
        # Request A already created the TCS row with 5 shares.
        Portfolio.objects.create(
            user=self.user, ticker="TCS", stock_name="Tata Consultancy Services",
            quantity=5, invested=Decimal("100.00"),
        )

        # Request B checked before A's row existed, so its first update matched nothing.
        real_update = QuerySet.update
        calls = {"count": 0}

        def first_update_misses(queryset, **kwargs):
            calls["count"] += 1
            if calls["count"] == 1:
                return 0
            return real_update(queryset, **kwargs)

        with mock.patch.object(QuerySet, "update", autospec=True, side_effect=first_update_misses):
            response = self.add(3, "60.00")

        self.assertEqual(response.status_code, 302)  # redirect, not a 500
        self.assertEqual(Portfolio.objects.filter(user=self.user, ticker="TCS").count(), 1)
        holding = Portfolio.objects.get(user=self.user, ticker="TCS")
        self.assertEqual(holding.quantity, 8)  # 5 + 3, nothing lost
        self.assertEqual(holding.invested, Decimal("160.00"))
