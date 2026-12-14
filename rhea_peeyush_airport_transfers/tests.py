from unittest.mock import patch

from django.test import TestCase

from rhea_peeyush_airport_transfers import models
from rhea_peeyush_airport_transfers.views import HOST

RETURN_URL = "https://cancunconciergedmc.com/rhea-peeyush-airport-transfers"


class SuccessViewTests(TestCase):
    def setUp(self):
        self.sale = models.Sale.objects.create(
            name="Jane", last_name="Doe", email="jane@example.com"
        )
        models.Transport.objects.create(
            key="Departing", name="Hotel - Airport Transfer", price=65.0
        )
        models.Hotel.objects.create(name="Fairmont", extra_price="0.00")

    def test_unknown_url_returns_404(self):
        """The custom 404 handler must answer with a real 404 status."""
        self.assertEqual(self.client.get("/this-url-does-not-exist/").status_code, 404)

    def test_missing_trailing_slash_redirects(self):
        """Django APPEND_SLASH repairs the slash-less success URL."""
        response = self.client.get(f"/rhea-peeyush/success/{self.sale.id}")

        self.assertEqual(response.status_code, 301)
        self.assertTrue(
            response["Location"].endswith(f"/rhea-peeyush/success/{self.sale.id}/")
        )

    @patch("rhea_peeyush_airport_transfers.views.tools.send_sucess_mail")
    def test_buy_returns_slashed_success_url(self, _mail):
        """The redirect sent to the widget points at a real URL."""
        response = self.client.post(
            "/rhea-peeyush/buy/",
            data={
                "name": "Jane",
                "last-name": "Doe",
                "price": 0,
                "vip-code": "",
                "from-host": f"{RETURN_URL}/",
                "phone": "123456789",
                "email": "jane@example.com",
                "transport-type": "Departing",
                "departing-date": "2026-12-20",
                "hotel": "Fairmont",
                "stripe-data": {
                    "Hotel - Airport Transfer": {
                        "amount": 1,
                        "price": 0,
                        "description": (
                            "Departing date:2026-12-20,Hotel:Fairmont"
                        ),
                    }
                },
            },
            content_type="application/json",
        )

        self.assertEqual(response.status_code, 200)
        sale = models.Sale.objects.latest("id")
        self.assertEqual(
            response.json()["redirect"],
            f"{HOST}/rhea-peeyush/success/{sale.id}/?from={RETURN_URL}",
        )

    def test_success_marks_paid_and_redirects_back(self):
        """A valid success URL marks the sale as paid and returns to the client."""
        response = self.client.get(
            f"/rhea-peeyush/success/{self.sale.id}/?from={RETURN_URL}"
        )

        self.assertEqual(response.status_code, 302)
        self.assertEqual(response["Location"], f"{RETURN_URL}/?thanks=true")
        self.sale.refresh_from_db()
        self.assertTrue(self.sale.is_paid)

    def test_success_without_from_returns_404_but_keeps_paid(self):
        """No return URL shows the 404 page without losing the payment."""
        response = self.client.get(f"/rhea-peeyush/success/{self.sale.id}/")

        self.assertEqual(response.status_code, 404)
        self.sale.refresh_from_db()
        self.assertTrue(self.sale.is_paid)

    def test_success_unknown_sale_returns_404(self):
        """An unknown id must not crash with a 500."""
        response = self.client.get(f"/rhea-peeyush/success/999999/?from={RETURN_URL}")

        self.assertEqual(response.status_code, 404)


class BuyPricingTests(TestCase):
    """The server recomputes the price; the client-sent price is ignored."""

    def setUp(self):
        models.Transport.objects.create(
            key="Arriving", name="Airport - Hotel Transfer", price=65.0
        )
        models.Transport.objects.create(
            key="Departing", name="Hotel - Airport Transfer", price=65.0
        )
        models.Transport.objects.create(
            key="Arriving,Departing", name="Round Trip - Transfer", price=130.0
        )
        models.Hotel.objects.create(name="Fairmont", extra_price="0.00")
        models.Hotel.objects.create(name="Pricey", extra_price="10.00")

    def payload(self, **overrides):
        data = {
            "name": "Jane",
            "last-name": "Doe",
            "price": 999,
            "vip-code": "",
            "from-host": f"{RETURN_URL}/",
            "phone": "123456789",
            "email": "jane@example.com",
            "transport-type": "Departing",
            "departing-date": "2026-12-20",
            "hotel": "Fairmont",
            "passengers": "3",
            "arriving-time": "09:30",
            "departing-time": "18:45",
            "arriving-airline": "AA",
            "departing-airline": "BB",
            "arriving-flight": "AA123",
            "departing-flight": "BB456",
            "stripe-data": {
                "Hotel - Airport Transfer": {
                    "amount": 1,
                    "price": 999,
                    "description": "Departing date:2026-12-20,Hotel:Fairmont",
                }
            },
        }
        data.update(overrides)
        return data

    def post(self, data):
        return self.client.post(
            "/rhea-peeyush/buy/", data=data, content_type="application/json"
        )

    @patch("rhea_peeyush_airport_transfers.views.tools.send_sucess_mail")
    @patch("rhea_peeyush_airport_transfers.views.requests.post")
    def test_free_departure_dec20_charges_nothing(self, mock_post, _mail):
        """Dec 20 is free: no Stripe call, stored price 0 despite client 999."""
        response = self.post(self.payload())

        self.assertEqual(response.json()["status"], "success")
        mock_post.assert_not_called()
        self.assertEqual(models.Sale.objects.latest("id").price, 0)

    @patch("rhea_peeyush_airport_transfers.views.tools.send_sucess_mail")
    @patch("rhea_peeyush_airport_transfers.views.requests.post")
    def test_paid_departure_dec21_charges_leg_despite_client_zero(
        self, mock_post, _mail
    ):
        """Another departure day is charged server-side, client price ignored."""
        mock_post.return_value.json.return_value = {
            "stripe_url": "https://stripe.example/session"
        }
        data = self.payload(price=0, **{"departing-date": "2026-12-21"})
        data["stripe-data"]["Hotel - Airport Transfer"][
            "description"
        ] = "Departing date:2026-12-21,Hotel:Fairmont"

        response = self.post(data)

        self.assertEqual(models.Sale.objects.latest("id").price, 65)
        sent = mock_post.call_args.kwargs["json"]
        self.assertEqual(sent["products"]["Hotel - Airport Transfer"]["price"], 65)
        self.assertEqual(
            response.json()["redirect"], "https://stripe.example/session"
        )

    @patch("rhea_peeyush_airport_transfers.views.tools.send_sucess_mail")
    @patch("rhea_peeyush_airport_transfers.views.requests.post")
    def test_round_trip_free_arrival_paid_departure_hotel_per_leg(
        self, mock_post, _mail
    ):
        """Round trip: free arrival leg + paid departure leg + hotel x2."""
        mock_post.return_value.json.return_value = {
            "stripe_url": "https://stripe.example/session"
        }
        data = self.payload(
            **{
                "transport-type": "Arriving,Departing",
                "arriving-date": "2026-12-17",
                "departing-date": "2026-12-22",
                "hotel": "Pricey",
                "stripe-data": {
                    "Round Trip - Transfer": {
                        "amount": 1,
                        "price": 0,
                        "description": (
                            "Arriving date:2026-12-17,Departing date:2026-12-22,"
                            "Hotel:Pricey"
                        ),
                    }
                },
            }
        )

        self.post(data)

        # 0 (arrival Dec 17) + 65 (departure Dec 22) + 10 x 2 legs
        sale = models.Sale.objects.latest("id")
        self.assertEqual(sale.price, 85)
        self.assertEqual(sale.transport_type, "Arriving,Departing")
        self.assertEqual(sale.hotel, "Pricey")
        self.assertEqual(str(sale.arriving_date), "2026-12-17")
        self.assertEqual(str(sale.departing_date), "2026-12-22")
        self.assertEqual(sale.passengers, 3)
        self.assertEqual(str(sale.arriving_time), "09:30:00")
        self.assertEqual(str(sale.departing_time), "18:45:00")
        self.assertEqual(sale.arriving_airline, "AA")
        self.assertEqual(sale.departing_airline, "BB")
        self.assertEqual(sale.arriving_flight, "AA123")
        self.assertEqual(sale.departing_flight, "BB456")

    @patch("rhea_peeyush_airport_transfers.views.tools.send_sucess_mail")
    @patch("rhea_peeyush_airport_transfers.views.requests.post")
    def test_valid_vip_code_is_free_on_paid_date(self, mock_post, _mail):
        models.VipCode.objects.create(value="VIP1", enabled=True)
        data = self.payload(
            **{"vip-code": "VIP1", "departing-date": "2026-12-21"}
        )

        response = self.post(data)

        self.assertEqual(response.json()["status"], "success")
        mock_post.assert_not_called()
        self.assertEqual(models.Sale.objects.latest("id").price, 0)

    @patch("rhea_peeyush_airport_transfers.views.tools.send_sucess_mail")
    def test_missing_departure_date_errors_without_sale(self, _mail):
        """A Departing booking without a date is rejected before saving."""
        response = self.post(self.payload(**{"departing-date": ""}))

        self.assertEqual(response.json()["status"], "error")
        self.assertEqual(models.Sale.objects.count(), 0)

    @patch("rhea_peeyush_airport_transfers.views.tools.send_sucess_mail")
    @patch("rhea_peeyush_airport_transfers.views.requests.post")
    def test_fallback_old_payload_without_structured_fields(
        self, mock_post, _mail
    ):
        """Cached old frontend: transport/dates derived from the description."""
        mock_post.return_value.json.return_value = {
            "stripe_url": "https://stripe.example/session"
        }
        data = self.payload(price=0)
        for field in ("transport-type", "departing-date", "hotel"):
            data.pop(field)
        data["stripe-data"] = {
            "Round Trip - Transfer": {
                "amount": 1,
                "price": 0,
                "description": (
                    "Arriving date:2026-12-17,Departing date:2026-12-21,"
                    "Hotel:Fairmont"
                ),
            }
        }

        self.post(data)

        # Arrival Dec 17 free + departure Dec 21 charged
        self.assertEqual(models.Sale.objects.latest("id").price, 65)
