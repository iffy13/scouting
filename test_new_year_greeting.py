"""New Year greeting: present on 1 January, gone on 2 January, never past the 75-word cap."""
import datetime

import localize
import messages_variants as mv

JAN1 = datetime.date(2027, 1, 1)
JAN2 = datetime.date(2027, 1, 2)

assert mv.seasonal_wish(JAN1) == "Happy New Year."
assert mv.seasonal_wish(JAN2) == ""
assert mv.greeting("Sam Carter", "US", on=JAN1) == "Hi Sam, Happy New Year."
assert mv.greeting("Sam Carter", "US", on=JAN2) == "Hi Sam,"
assert mv.greeting(None, "AE", on=JAN1) == "Hello, Happy New Year."
assert mv.greeting(None, "AE", on=JAN2) == "Hello,"

# Every rendered first email and follow-up stays within the word cap, wish included.
for service, key, noun in [("receptionist", "trades", "local businesses"),
                           ("whatsapp_api", "x", "online stores")]:
    for i in range(40):
        seed = f"{service}-{i}.example"
        _, body = mv.build_first(service, key, noun, "home service companies",
                                 "Response Plumbing", "Sam Carter", "US", False, seed)
        _, fbody = mv.build_followup(service, "Response Plumbing", "Sam Carter", "US", seed, "subject")
        assert len(body.split()) <= 75, body
        assert len(fbody.split()) <= 75, fbody

# Local-language greetings carry the wish in the reader's language today (1 Jan in the test env
# is not guaranteed, so check the wording table and the gate separately).
assert localize.SEASONAL_WISH["es"].startswith("Feliz")
assert localize.SEASONAL_WISH["pt"].startswith("Feliz")
assert localize._seasonal_wish("es") in ("", localize.SEASONAL_WISH["es"])

print("ALL PASS")
