"""Offline tests for the wrong-country / delivery-platform lead checks (the PR #5 bug).

No network, no keys, no database: python test_wrong_country.py   (or pytest test_wrong_country.py)
"""
from lead_filter import (
    email_blocker_reason, junk_reason, lead_blocker_reason, normalize_country, normalize_host,
    platform_reason, wrong_country_reason,
)
from scrapers.google_places import CITIES, QUERY_COUNTRY_NAMES


def test_wrong_country_blocked_at_scrape_and_send():
    # The original incident: León, Spain (.es) saved as Mexico.
    assert wrong_country_reason("MX", "restaurante.example.es")
    assert wrong_country_reason("MX", "restaurante.example.es", "https://restaurante.example.es/menu")
    lead = {"name": "Restaurante Sol", "domain": "restaurante.example.es",
            "website": "https://restaurante.example.es", "country": "MX"}
    assert lead_blocker_reason(lead)
    # Other foreign endings, including ones PR #5's short list missed.
    for domain in ("klinik.example.de", "tandarts.example.nl", "clinic.example.jp", "shop.example.co.za"):
        assert wrong_country_reason("MX", domain), domain


def test_own_country_and_generic_endings_allowed():
    assert wrong_country_reason("MX", "clinica.example.mx") is None
    assert wrong_country_reason("MX", "clinica.example.com.mx") is None
    assert wrong_country_reason("MX", "clinica.example.com") is None
    assert wrong_country_reason("MX", "clinica.example.io") is None
    assert wrong_country_reason("ES", "clinica.example.ai") is None
    assert wrong_country_reason("AU", "plumber.example.com.au") is None
    assert wrong_country_reason("GB", "plumber.example.co.uk") is None
    assert wrong_country_reason("UK", "plumber.example.co.uk") is None
    assert wrong_country_reason("UK", "plumber.example.uk") is None
    assert wrong_country_reason("GB", "plumber.example.gb") is None
    assert wrong_country_reason("ES", "clinica.example.eu") is None
    assert wrong_country_reason("MX", "clinica.example.com.au")
    assert wrong_country_reason("MX", "plumber.example.co.uk")


def test_co_tradeoff():
    # Colombian .co saved as another Latin/Iberian country blocks; generic .co elsewhere is kept.
    assert wrong_country_reason("MX", "restaurante.example.co")
    assert wrong_country_reason("AR", "restaurante.example.com.co")
    assert wrong_country_reason("ES", "restaurante.example.co")
    assert wrong_country_reason("CO", "restaurante.example.co") is None
    assert wrong_country_reason("US", "startup.example.co") is None


def test_platforms_blocked_without_substring_false_positives():
    for site in ("https://www.rappi.cl/restaurante", "https://rappi.com.mx/x", "https://www.pedidosya.com.ar/x",
                 "https://www.ifood.com.br/delivery/x", "https://www.mercadolibre.com.mx/x",
                 "https://www.mercadolivre.com.br/x", "https://www.didiglobal.com/food",
                 "https://linktr.ee/restaurante", "https://beacons.ai/restaurante"):
        assert platform_reason(site), site
        assert junk_reason("Restaurante Sol", normalize_host(site), site), site
    # A real business whose name merely contains a platform name is not a platform.
    assert platform_reason("https://rappioli.example.com") is None
    assert platform_reason("https://notrappi.example.mx") is None
    lead = {"name": "Restaurante Sol", "domain": "rappi.cl",
            "website": "https://www.rappi.cl/restaurante", "country": "CL"}
    assert lead_blocker_reason(lead)


def test_malformed_hosts_do_not_fail_open():
    for value in ("example.es:8080", "example.es/", "example.es.", "EXAMPLE.ES", "www.example.es",
                  "https://www.example.es:443/menu?x=1", "user@example.es"):
        assert normalize_host(value).endswith("example.es"), value
        assert wrong_country_reason("MX", value), value
    assert normalize_host("https://www.example.com.mx:8443/a") == "example.com.mx"
    assert wrong_country_reason("MX", "not a domain")


def test_country_names_and_unknown_country():
    assert normalize_country("Mexico") == "MX"
    assert normalize_country("México") == "MX"
    assert normalize_country("Spain") == "ES"
    assert normalize_country("UK") == "GB"
    assert normalize_country("") is None
    assert normalize_country("Atlantis") is None
    assert wrong_country_reason("Mexico", "clinica.example.mx") is None
    assert wrong_country_reason("Mexico", "clinica.example.es")
    # Unknown stored country fails closed on a country-code domain, generic endings still pass.
    assert wrong_country_reason("", "clinica.example.es")
    assert wrong_country_reason(None, "clinica.example.mx")
    assert wrong_country_reason("", "clinica.example.com") is None


def test_email_domain_checked():
    assert email_blocker_reason("MX", "hola@restaurante.example.es")
    assert email_blocker_reason("MX", "hola@rappi.cl")
    assert email_blocker_reason("MX", "hola@restaurante.example.mx") is None
    assert email_blocker_reason("MX", "restaurante@gmail.com") is None
    lead = {"name": "Clinica Sol", "domain": "clinica.example.mx",
            "website": "https://clinica.example.mx", "country": "MX"}
    assert lead_blocker_reason(lead, ["hola@clinica.example.es"])
    assert lead_blocker_reason(lead, ["hola@clinica.example.es", "hola@clinica.example.mx"]) is None


def test_junk_verdict_blocks_at_send():
    lead = {"name": "Top 10 clinics in Mexico", "domain": "clinics.example.com",
            "website": "https://clinics.example.com", "country": "MX"}
    assert lead_blocker_reason(lead)
    good = {"name": "Clinica Sol", "domain": "clinica.example.mx",
            "website": "https://clinica.example.mx", "country": "MX", "service_id": "whatsapp_api"}
    assert lead_blocker_reason(good) is None


def test_ambiguous_cities_disambiguated():
    assert "León, Guanajuato" in CITIES["MX"]
    assert "Córdoba, Argentina" in CITIES["AR"]
    assert "Santiago de Chile" in CITIES["CL"]
    assert "Concepción, Chile" in CITIES["CL"]
    for country in CITIES:
        assert QUERY_COUNTRY_NAMES.get(country), country


if __name__ == "__main__":
    for name, fn in list(globals().items()):
        if name.startswith("test_"):
            fn()
            print("ok", name)
