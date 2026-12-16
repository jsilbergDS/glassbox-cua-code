# paperless-p1-afford-03 seed (v3.3.3): 60 delivery notes tagged "Order 4711" without
# archive serial numbers; the user's archive is numbered up to 2000.
from _p1_asn import seed

seed("Order 4711", 60, "2026-01-05", 2000, "Delivery note")
print("seeded paperless-p1-afford-03")
