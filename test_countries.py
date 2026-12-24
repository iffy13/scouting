from countries import excluded, lead_excluded, EXCLUDED
for c in "NG IN PK PH KE GH BD ZA ID EG VN".split(): assert excluded(c),c
assert excluded("Nigeria") and excluded("South Africa")
assert excluded("", "", "a@shop.com.ng") and excluded("", "", "a@shop.co.za")
assert excluded("", "creator in Lagos, Nigeria")
assert not excluded("US", "mentions Nigeria in a video", "a@shop.com")
assert not excluded("GB") and not excluded("JP")
assert lead_excluded({"country":"NG","email":"a@x.com"})
assert lead_excluded({"country":"","channel":"Manila creator","email":"a@x.com"})
assert not lead_excluded({"country":"US","channel":"Austin studio","email":"a@x.com"})
print("ALL PASS", len(EXCLUDED))
