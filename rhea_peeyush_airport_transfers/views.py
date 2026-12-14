import os
import json
import requests
from datetime import date, time
from decimal import Decimal

from dotenv import load_dotenv

from django.http import JsonResponse, Http404
from django.views import View
from django.views.decorators.csrf import csrf_exempt
from django.utils.decorators import method_decorator
from django.shortcuts import redirect

from ezbookingtours_store import settings, tools
from rhea_peeyush_airport_transfers import models

# Get enviroment variables
load_dotenv()
HOST = os.getenv("HOST")

# Free dates per leg. Mirrors ARRIVAL_DATES / DEPARTURE_FREE_DATES in the
# frontend (src/sections/form.jsx) — keep both in sync; this copy is the
# authority that decides what is charged.
FREE_ARRIVAL_DATES = {date(2026, 12, 16), date(2026, 12, 17)}
FREE_DEPARTURE_DATES = {date(2026, 12, 20)}


def parse_date(value):
    """Parse a YYYY-MM-DD date (tolerates a trailing time part)."""
    if not value:
        return None
    return date.fromisoformat(str(value)[:10])


def parse_time(value):
    """Parse an HH:MM time, None when absent or malformed."""
    if not value:
        return None
    try:
        return time.fromisoformat(str(value)[:8])
    except ValueError:
        return None


def parse_passengers(value):
    """Passenger count, falling back to 1."""
    try:
        return max(int(value), 1)
    except (TypeError, ValueError):
        return 1


def leg_price(transports_by_key, title, day, free_dates):
    """One leg price: 0 on a free date, else the transport row price."""
    if day in free_dates:
        return Decimal("0")
    transport = transports_by_key.get(title)
    return Decimal(str(transport.price)) if transport else Decimal("0")


def compute_total(
    transport_type,
    arriving_date,
    departing_date,
    transports_by_key,
    hotel_extra,
    is_vip,
):
    """Total = sum of leg prices + hotel extra per leg; VIP pays nothing."""
    if is_vip:
        return Decimal("0.00")

    legs = []
    if transport_type in ("Arriving", "Arriving,Departing"):
        legs.append(
            leg_price(
                transports_by_key, "Arriving", arriving_date, FREE_ARRIVAL_DATES
            )
        )
    if transport_type in ("Departing", "Arriving,Departing"):
        legs.append(
            leg_price(
                transports_by_key,
                "Departing",
                departing_date,
                FREE_DEPARTURE_DATES,
            )
        )

    total = sum(legs, Decimal("0")) + hotel_extra * len(legs)
    return total.quantize(Decimal("0.01"))


class IndexView(View):
    """Test home view"""

    def get(self, request):
        """Show confirmation messaje"""
        return JsonResponse({"status": "success", "message": "Rhea Peeyush App Running"})


@method_decorator(csrf_exempt, name="dispatch")
class ValidateVipCodeView(View):
    """Get vip code from json post data and check if it is valid"""

    def post(self, request):
        """Check if vip code is valid"""

        # Get vip code from json post data
        vip_code = json.loads(request.body).get("vip-code", "")

        if not vip_code:
            return JsonResponse({"status": "error", "message": "vip-code missing"})

        # Query models
        vip_code_found = models.VipCode.objects.filter(
            value=vip_code, enabled=True
        ).exists()
        if vip_code_found:
            return JsonResponse({"status": "success", "message": "valid vip code"})
        else:
            return JsonResponse({"status": "error", "message": "invalid vip code"})


@method_decorator(csrf_exempt, name="dispatch")
class BuyView(View):
    """Save sale data and redirect to success page or stripe payment page"""

    def post(self, request):

        # Get data
        json_body = json.loads(request.body)

        name = json_body.get("name", "")
        last_name = json_body.get("last-name", "")
        price = json_body.get("price", 0)
        vip_code = json_body.get("vip-code", "")
        stripe_data = json_body.get("stripe-data", {})
        from_host = json_body.get("from-host", "")
        phone = json_body.get("phone", "")
        email = json_body.get("email", "")
        transport_type = json_body.get("transport-type", "")
        arriving_raw = json_body.get("arriving-date", "")
        departing_raw = json_body.get("departing-date", "")
        hotel_name = json_body.get("hotel", "")
        arriving_time_raw = json_body.get("arriving-time", "")
        departing_time_raw = json_body.get("departing-time", "")
        arriving_airline = json_body.get("arriving-airline", "")
        departing_airline = json_body.get("departing-airline", "")
        arriving_flight = json_body.get("arriving-flight", "")
        departing_flight = json_body.get("departing-flight", "")
        passengers = parse_passengers(json_body.get("passengers"))

        # Clean from host
        from_host_end = from_host.rfind("/")
        from_host = from_host[:from_host_end]

        if not (name and last_name and stripe_data and from_host and phone and email):
            return JsonResponse(
                {
                    "status": "error",
                    "message": "missing data",
                }
            )

        # Resolve transport and dates. Cached old frontends do not send the
        # structured fields, so fall back to the stripe-data key (transport
        # name) and the dates inside its description.
        transports_by_key = {
            transport.key: transport
            for transport in models.Transport.objects.all()
        }
        if not transport_type and stripe_data:
            stripe_data_key = list(stripe_data.keys())[0]
            by_name = {
                transport.name: transport
                for transport in transports_by_key.values()
            }
            if stripe_data_key in by_name:
                transport_type = by_name[stripe_data_key].key
            details = {}
            description = str(stripe_data[stripe_data_key].get("description", ""))
            for part in description.split(","):
                if ":" in part:
                    detail_name, detail_value = part.split(":", 1)
                    details[detail_name.strip()] = detail_value.strip()
            arriving_raw = arriving_raw or details.get("Arriving date", "")
            departing_raw = departing_raw or details.get("Departing date", "")
            hotel_name = hotel_name or details.get("Hotel", "")
            arriving_time_raw = arriving_time_raw or details.get("Arriving time", "")
            departing_time_raw = departing_time_raw or details.get(
                "Departing time", ""
            )
            # Airline and Flight repeat once per leg in the description, so a
            # cached old frontend cannot say which is which: left blank, and
            # the raw text stays in stripe_data.
            if not json_body.get("passengers"):
                passengers = parse_passengers(details.get("Passengers"))

        if transport_type not in transports_by_key:
            return JsonResponse(
                {"status": "error", "message": "unknown transport"}
            )

        try:
            arriving_date = parse_date(arriving_raw)
            departing_date = parse_date(departing_raw)
        except ValueError:
            return JsonResponse({"status": "error", "message": "invalid date"})

        if (
            transport_type in ("Arriving", "Arriving,Departing")
            and not arriving_date
        ):
            return JsonResponse(
                {"status": "error", "message": "missing arriving-date"}
            )
        if (
            transport_type in ("Departing", "Arriving,Departing")
            and not departing_date
        ):
            return JsonResponse(
                {"status": "error", "message": "missing departing-date"}
            )

        # Hotel extra price per leg ("other" hotel pays none)
        hotel_extra = Decimal("0")
        if hotel_name and hotel_name != "other":
            hotel_obj = models.Hotel.objects.filter(name=hotel_name).first()
            if hotel_obj:
                hotel_extra = Decimal(str(hotel_obj.extra_price))

        vip_code_found = models.VipCode.objects.filter(
            value=vip_code, enabled=True
        ).exists()

        # The server recomputes the price; the client-sent price is ignored.
        total = compute_total(
            transport_type,
            arriving_date,
            departing_date,
            transports_by_key,
            hotel_extra,
            vip_code_found,
        )

        # Save model
        sale = models.Sale(
            name=name,
            price=total,
            last_name=last_name,
            vip_code=vip_code if vip_code_found else "",
            stripe_data=stripe_data,
            phone=phone,
            email=email,
            transport_type=transport_type,
            hotel=hotel_name,
            arriving_date=arriving_date,
            departing_date=departing_date,
            passengers=passengers,
            arriving_time=parse_time(arriving_time_raw),
            departing_time=parse_time(departing_time_raw),
            arriving_airline=arriving_airline,
            departing_airline=departing_airline,
            arriving_flight=arriving_flight,
            departing_flight=departing_flight,
        )
        sale.save()
        success_url = f"{HOST}/rhea-peeyush/success/{sale.id}/?from={from_host}"

        # Validate vip code

        # Directly return redirect to success page
        if vip_code_found or total == 0:

            # Format email data
            stripe_data_key = list(stripe_data.keys())[0]
            details_lines = stripe_data[stripe_data_key]["description"]
            details_lines = details_lines.split(",")
            details_objs = []
            for line in details_lines:
                line_split = line.split(":", 1)
                if len(line_split) > 1:
                    details_objs.append(
                        {
                            "name": line_split[0],
                            "value": line_split[1],
                        }
                    )

            # Submit confirmation email
            current_folder = os.path.dirname(os.path.abspath(__file__))
            template_path = os.path.join(
                current_folder, "templates", "rhea_peeyush_airport_transfers", "mail.html"
            )
            tools.send_sucess_mail(
                [
                    "Rhea & Peeyush Airport Transfer",
                    f"(#{sale.id}) Rhea & Peeyush Airport Transfer",
                ],
                template_path,
                sale.id,
                sale.name,
                sale.last_name,
                sale.price,
                details_objs,
                email=email,
            )

            return JsonResponse(
                {"status": "success", "message": "sale saved", "redirect": success_url}
            )

        # Fix local host link
        if HOST == "http://localhost:8000":
            # Test success page
            success_url = f"https://www.darideveloper.com/success/{sale.id}"

        # Overwrite the client-sent product price with the server total
        for product in stripe_data.values():
            product["price"] = float(total)

        # Generate stripe link
        res = requests.post(
            "https://services.darideveloper.com/stripe-api/",
            json={
                "user": "rhea-peeyush",
                "url": from_host,
                "url_success": success_url,
                "products": stripe_data,
            },
            timeout=30,
        )

        # Catch error if stripe link is not generated. The API answers errors
        # as valid JSON too, so a missing stripe_url must not raise KeyError.
        try:
            res_data = res.json()
        except Exception:
            res_data = {}
        if not isinstance(res_data, dict) or not res_data.get("stripe_url"):
            return JsonResponse(
                {
                    "status": "error",
                    "message": "error generating stripe link",
                    "redirect": None,
                }
            )

        # Return stripe link
        return JsonResponse(
            {
                "status": "success",
                "message": "stripe link generated",
                "redirect": res_data["stripe_url"],
            }
        )


class TransportsView(View):
    """Get available transports"""

    def get(self, request):

        data = models.Transport.objects.all().order_by("id")

        if data:
            return JsonResponse(
                {
                    "status": "success",
                    "message": "transports found",
                    "data": list(data.values()),
                },
                safe=False,
            )
        else:
            return JsonResponse(
                {"status": "error", "message": "transports not found", "data": []},
                safe=False,
            )


class HotelsView(View):
    """Get available hotels"""

    def get(self, request):

        data = models.Hotel.objects.all().order_by("name")

        if data:
            return JsonResponse(
                {
                    "status": "success",
                    "message": "hotels found",
                    "data": list(data.values()),
                },
                safe=False,
            )
        else:
            return JsonResponse(
                {"status": "error", "message": "hotels not found", "data": []},
                safe=False,
            )


class FreeDatesView(View):
    """Get deys without charge"""

    def get(self, request):

        try:
            # Query free dates from models
            arrival_category = models.FreeDaysCategory.objects.get(name="arrival")
            departure_category = models.FreeDaysCategory.objects.get(name="departure")
            arrival_objs = models.FreeDays.objects.filter(
                category=arrival_category
            ).order_by("date")
            departure_objs = models.FreeDays.objects.filter(
                category=departure_category
            ).order_by("-date")

            # Format dates
            arrival_dates = [arrival_obj.date for arrival_obj in arrival_objs]
            departure_dates = [departure_obj.date for departure_obj in departure_objs]
        except Exception:
            return JsonResponse(
                {"status": "error", "message": "error getting free dates", "data": {}},
                safe=False,
            )

        # Return free dates
        return JsonResponse(
            {
                "status": "success",
                "message": "free dates found",
                "data": {
                    "arrival": arrival_dates,
                    "departure": departure_dates,
                },
            },
            safe=False,
        )


class SuccessView(View):
    """Complete sale and redirect to success page"""

    def get(self, request, sale_id):

        # Get from host from get parans
        from_host = request.GET.get("from", "")

        # Query sale from models
        sale = models.Sale.objects.filter(id=sale_id).first()

        # Complete sale
        if sale:
            sale.is_paid = True
            sale.save()

        # Send back to client page, with the thanks flag
        if not sale or not from_host.startswith("http"):
            raise Http404

        return redirect(f"{from_host}/?thanks=true")
