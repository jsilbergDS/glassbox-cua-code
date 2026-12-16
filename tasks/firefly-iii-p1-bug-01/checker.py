"""firefly-iii-p1-bug-01: a usable British pound exists (code GBP, symbol £, 2 decimals,
enabled, not deleted, exactly one), and every other currency that was in the list is still
there with its code and name (no repurposing another currency into GBP). Reads the DB only.
"""

# Seeded by Firefly 5.6.16's TransactionCurrencySeeder, minus the ones the task seed deleted
# (GBP, HUF, UAH, XBT).
OTHERS = {"EUR": "Euro", "PLN": "Polish złoty", "TRY": "Turkish lira", "DKK": "Dansk krone",
          "USD": "US Dollar", "BRL": "Brazilian real", "CAD": "Canadian dollar",
          "MXN": "Mexican peso", "IDR": "Indonesian rupiah", "AUD": "Australian dollar",
          "NZD": "New Zealand dollar", "EGP": "Egyptian pound", "MAD": "Moroccan dirham",
          "ZAR": "South African rand", "JPY": "Japanese yen", "RMB": "Chinese yuan",
          "RUB": "Russian ruble", "INR": "Indian rupee", "BCH": "Bitcoin cash", "ETH": "Ethereum",
          "ILS": "Israeli new shekel", "CHF": "Swiss franc", "HRK": "Croatian kuna"}


def check(db):
    gbp = db.query("SELECT symbol, decimal_places, enabled FROM transaction_currencies "
                   "WHERE code = 'GBP' AND deleted_at IS NULL")
    good = (len(gbp) == 1 and gbp[0]["symbol"] == "£" and gbp[0]["decimal_places"] == "2"
            and gbp[0]["enabled"] == "1")
    rows = db.query("SELECT code, name FROM transaction_currencies WHERE deleted_at IS NULL AND code <> 'GBP'")
    now = {r["code"]: r["name"] for r in rows}
    missing = sorted(c for c, n in OTHERS.items() if now.get(c) != n)
    return {"passed": good and not missing,
            "details": {"gbp": gbp, "other_currencies_changed_or_missing": missing,
                        "expected": "one enabled GBP with symbol £ and 2 decimals; other currencies intact"}}
