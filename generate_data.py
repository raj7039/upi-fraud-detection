import csv
import random
from datetime import datetime, timedelta

random.seed(42)  # same data every run, so your results are repeatable

START = datetime(2026, 12, 1, 8, 0, 0)
users = [f"user{i:03d}@upi" for i in range(200)]
device_of = {u: f"dev-{i:03d}" for i, u in enumerate(users)}  # each user's usual device
events = []

def add(ts, sender, receiver, amount, device, status="SUCCESS", reason="", scenario="normal"):
    events.append((ts, sender, receiver, amount, device, status, reason, scenario))

# 1. Normal traffic: 3000 random transfers over 7 days
for _ in range(3000):
    s, r = random.sample(users, 2)
    ts = START + timedelta(seconds=random.randint(0, 7 * 24 * 3600))
    amount = random.choice([50, 100, 150, 200, 300, 500, 800, 1200, 2000, 3500, 5000])
    if random.random() < 0.02:  # occasional single wrong PIN (normal)
        add(ts, s, r, amount, device_of[s], "FAILED", "WRONG_PIN")
    else:
        add(ts, s, r, amount, device_of[s])

# 2. Mule account: many victims pay one account, which cashes out fast
t0 = START + timedelta(days=3, hours=14)
for v in random.sample(users, 25):
    add(t0 + timedelta(seconds=random.randint(0, 1800)), v, "mule01@upi",
        random.randint(500, 2000), device_of[v], scenario="mule_collection")
for i in range(3):
    add(t0 + timedelta(minutes=35 + i * 3), "mule01@upi", "cashout01@upi",
        12000, "dev-MULE1", scenario="mule_cashout")

# 3. PIN brute force: many wrong PINs from an unknown device, then success
t1 = START + timedelta(days=2, hours=2)
for i in range(8):
    add(t1 + timedelta(seconds=i * 12), "user007@upi", "user050@upi", 1000,
        "dev-ATTACK1", "FAILED", "WRONG_PIN", "pin_bruteforce")
add(t1 + timedelta(seconds=100), "user007@upi", "unknown77@upi", 9000,
    "dev-ATTACK1", scenario="pin_bruteforce")

# 4. Account takeover: new device, then large transfers to a new payee
t2 = START + timedelta(days=4, hours=22)
add(t2, "user042@upi", "unknown88@upi", 49000, "dev-NEW9", scenario="account_takeover")
add(t2 + timedelta(minutes=2), "user042@upi", "unknown88@upi", 48000,
    "dev-NEW9", scenario="account_takeover")

# 5. Structuring: repeated amounts just under a 50,000 threshold (my own synthetic limit)
t3 = START + timedelta(days=5, hours=11)
for i in range(4):
    add(t3 + timedelta(minutes=i * 20), "user110@upi", f"newpayee{i}@upi", 49900,
        device_of["user110@upi"], scenario="structuring")

# 6. Hard cases: legitimate activity that should NOT be flagged
# 6a. Busy shop: 15 customers pay a merchant in 20 minutes, no cash-out
t4 = START + timedelta(days=1, hours=13)
for v in random.sample(users, 15):
    add(t4 + timedelta(seconds=random.randint(0, 1200)), v, "shop01@upi",
        random.randint(100, 900), device_of[v])

# 6b. Forgetful user: 5 wrong PINs on their OWN device, then success
t5 = START + timedelta(days=6, hours=9)
for i in range(5):
    add(t5 + timedelta(seconds=i * 15), "user033@upi", "user120@upi", 700,
        device_of["user033@upi"], "FAILED", "WRONG_PIN")
add(t5 + timedelta(seconds=100), "user033@upi", "user120@upi", 700,
    device_of["user033@upi"])

# 6c. New phone: user pays a KNOWN payee from a new device
add(START + timedelta(days=1), "user075@upi", "user076@upi", 500, device_of["user075@upi"])
add(START + timedelta(days=6, hours=18), "user075@upi", "user076@upi", 25000, "dev-NEWPHONE")

# Write files: transactions (what a detector sees) and ground truth (answers, for scoring)
events.sort(key=lambda e: e[0])
with open("transactions.csv", "w", newline="") as f, open("ground_truth.csv", "w", newline="") as g:
    tw, gw = csv.writer(f), csv.writer(g)
    tw.writerow(["txn_id", "timestamp", "sender", "receiver", "amount", "device_id", "status", "reason"])
    gw.writerow(["txn_id", "scenario"])
    for n, (ts, s, r, amt, dev, st, rs, sc) in enumerate(events, start=1):
        txn_id = f"TXN{n:06d}"
        tw.writerow([txn_id, ts.strftime("%Y-%m-%d %H:%M:%S"), s, r, amt, dev, st, rs])
        gw.writerow([txn_id, sc])

print(f"Created {len(events)} transactions")