"""Offline unit tests. Place in your project root and run:
    python -m unittest -v test_flight_tool
No live requests or API credentials are required.
"""

import unittest
from unittest.mock import patch, Mock

try:
    from tools import flight_tool as ft
except ModuleNotFoundError as exc:
    if exc.name != "tools":
        raise
    import flight_tool as ft


class FlightToolTests(unittest.TestCase):
    def setUp(self):
        self.origin = patch.object(ft, "DEFAULT_ORIGIN_IATA", "CCU")
        self.origin.start()
        self.addCleanup(self.origin.stop)

    def test_iso_name_coverage(self):
        self.assertTrue(
            {country.alpha_2 for country in ft.pycountry.countries}
            <= set(ft.COUNTRY_ALIASES.values())
        )

    def test_country_preferences_valid(self):
        for country, iata in ft.COUNTRY_MAIN_AIRPORT.items():
            with self.subTest(country=country):
                self.assertIn(iata, ft.AIRPORTS)
                self.assertTrue(ft.airport_country_matches(ft.AIRPORTS[iata], country))

    def test_city_preferences_valid(self):
        for city, iata in ft.CITY_MAIN_AIRPORT.items():
            with self.subTest(city=city):
                self.assertIn(iata, ft.AIRPORTS)

    def test_aliases(self):
        for query, expected in {
            "U.S.A.": "US", "U.K.": "GB", "U.A.E.": "AE",
            "Bharat": "IN", "Türkiye": "TR", "Côte d’Ivoire": "CI",
            "Papua New Guinea": "PG", "South Sudan": "SS",
            "Nigeria": "NG", "Niger": "NE", "DR Congo": "CD",
            "Republic of Congo": "CG", "South Korea": "KR", "North Korea": "KP",
        }.items():
            with self.subTest(query=query):
                self.assertEqual(ft.country_name_to_code(query), expected)

    def test_routes(self):
        cases = {
            "Find flights from Kolkata to Switzerland": ("CCU", "ZRH"),
            "New York to South Korea": ("JFK", "ICN"),
            "Flights from U.S.A. to Türkiye": ("JFK", "IST"),
            "Plan a 7 days Japan trip from Bangladesh": ("DAC", "NRT"),
            "Flights to Japan from Delhi": ("DEL", "NRT"),
            "flight status from Japan": ("NRT", None),
            "Flights to Iceland": (None, "KEF"),
            "All flights from India": ("DEL", None),
            "Bali": ("CCU", "DPS"),
            "Singapore": ("CCU", "SIN"),
            "Darjeeling to Bangkok": ("IXB", "BKK"),
            "CCU to NRT": ("CCU", "NRT"),
            "flight to Japan on 2027-01-01": (None, "NRT"),
            "from Kolkata to Paris, France": ("CCU", "CDG"),
            "from Kolkata to Sydney, Canada": ("CCU", "YQY"),
            "from Kolkata to Paris, Texas, USA": ("CCU", "PRX"),
            "from Heathrow to Dubai": ("LHR", "DXB"),
            "Puerto Rico": ("CCU", "SJU"),
            "all country flight info": (None, None),
            "show me all global flights": (None, None),
        }
        for query, expected in cases.items():
            with self.subTest(query=query):
                self.assertEqual(ft.parse_route(query), expected)

    def test_dynamic_city(self):
        self.assertEqual(ft.resolve_location_to_iata("Bellingham"), "BLI")

    def test_ambiguity_and_unknown_route(self):
        for query in (
            "", "Atlantis", "from Atlantis to Japan", "from India to Atlantis",
            "Korea", "Congo", "from Paris, US to London", "CCU to CCU",
            "Kolkata Tokyo", "Sydney, India", "from CCU to QQQ",
        ):
            with self.subTest(query=query):
                with self.assertRaises(ft.RouteResolutionError):
                    ft.parse_route(query)

    def test_invalid_default_origin(self):
        with patch.object(ft, "DEFAULT_ORIGIN_IATA", "INVALID"):
            with self.assertRaises(ft.RouteResolutionError):
                ft.parse_route("Japan")

    def test_invalid_query_no_api_call(self):
        with patch.object(ft, "API_KEY", "test-secret"), patch.object(ft.requests, "get") as get:
            result = ft.search_flights("from India to Atlantis")
            self.assertIn("clarification", result)
            get.assert_not_called()

    def test_missing_key_no_api_call(self):
        with patch.object(ft, "API_KEY", ""), patch.object(ft.requests, "get") as get:
            self.assertIn("missing", ft.search_flights("CCU to NRT"))
            get.assert_not_called()

    def test_success_request(self):
        response = Mock(status_code=200, ok=True)
        response.json.return_value = {
            "data": [{"airline": {"name": "Example Airline"}, "flight": {"iata": "EX123"},
                      "flight_status": "active", "departure": {"iata": "CCU", "delay": 0},
                      "arrival": {"iata": "NRT"}}]
        }
        with patch.object(ft, "API_KEY", "test-secret"), patch.object(ft.requests, "get", return_value=response) as get:
            result = ft.search_flights("CCU to NRT", limit=3)
            self.assertIn("EX123", result)
            self.assertIn("0 minutes", result)
            self.assertEqual(get.call_args.kwargs["params"],
                             {"access_key": "test-secret", "limit": 3, "dep_iata": "CCU", "arr_iata": "NRT"})

    def test_empty_and_null_api_responses(self):
        response = Mock(status_code=200, ok=True)
        with patch.object(ft, "API_KEY", "test-secret"), patch.object(ft.requests, "get", return_value=response):
            response.json.return_value = {"data": []}
            self.assertIn("No flight-status records", ft.search_flights("CCU to NRT"))
            response.json.return_value = {"data": None}
            self.assertIn("unexpected", ft.search_flights("CCU to NRT"))
            response.json.return_value = {"data": [{"airline": None, "flight": None}]}
            self.assertIn("Unknown airline", ft.search_flights("CCU to NRT"))

    def test_api_errors_redact_key(self):
        response = Mock(status_code=401, ok=False)
        response.json.return_value = {"error": {"code": "invalid_key", "message": "test-secret invalid"}}
        with patch.object(ft, "API_KEY", "test-secret"), patch.object(ft.requests, "get", return_value=response):
            result = ft.search_flights("CCU to NRT")
            self.assertNotIn("test-secret", result)
            self.assertIn("[redacted]", result)
        with patch.object(ft, "API_KEY", "test-secret"), patch.object(
            ft.requests, "get", side_effect=ft.requests.exceptions.ConnectionError("test-secret")
        ):
            self.assertNotIn("test-secret", ft.search_flights("CCU to NRT"))

    def test_invalid_limit_no_api_call(self):
        with patch.object(ft.requests, "get") as get:
            self.assertIn("limit", ft.search_flights("CCU to NRT", 0))
            get.assert_not_called()


if __name__ == "__main__":
    unittest.main()
