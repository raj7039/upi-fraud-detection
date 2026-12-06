import pandas as pd

tx = pd.read_csv("transactions.csv", parse_dates=["timestamp"])
truth = pd.read_csv("ground_truth.csv")
tx = tx.sort_values("timestamp").reset_index(drop=True)
ok = tx[tx["status"] == "SUCCESS"]
failed_pin = tx[(tx["status"] == "FAILED") & (tx["reason"] == "WRONG_PIN")]

# Each sender's usual device = the one they use most on successful payments
usual_device = (ok.groupby("sender")["device_id"]
                  .agg(lambda s: s.mode().iloc[0]).to_dict())


def detect_mule_collection(df, window="30min", min_senders=10, payout="60min", ratio=0.3):
    """Many senders pay one account in a short window AND the account pays out a large share soon after."""
    w, p, flagged = pd.Timedelta(window), pd.Timedelta(payout), set()
    for receiver, g in df.groupby("receiver"):
        if g["sender"].nunique() < min_senders:
            continue
        out = df[df["sender"] == receiver]
        for t in g["timestamp"]:
            win = g[(g["timestamp"] >= t - w) & (g["timestamp"] <= t)]
            if win["sender"].nunique() < min_senders:
                continue
            paid_out = out[(out["timestamp"] > t) & (out["timestamp"] <= t + p)]["amount"].sum()
            if paid_out >= ratio * win["amount"].sum():
                flagged.update(win["txn_id"])
    return flagged


def detect_mule_cashout(df, window="1h", min_senders=10, ratio=0.3):
    """An account that just received money from many senders sends a large share out fast."""
    w, flagged = pd.Timedelta(window), set()
    for acct, out in df.groupby("sender"):
        inc = df[df["receiver"] == acct]
        if inc["sender"].nunique() < min_senders:
            continue
        for _, row in out.iterrows():
            t = row["timestamp"]
            inflow = inc[(inc["timestamp"] >= t - w) & (inc["timestamp"] <= t)]
            outflow = out[(out["timestamp"] >= t - w) & (out["timestamp"] <= t)]
            if (inflow["sender"].nunique() >= min_senders
                    and outflow["amount"].sum() >= ratio * inflow["amount"].sum()):
                flagged.add(row["txn_id"])
    return flagged


def detect_pin_bruteforce(failed, df, window="2min", min_fail=5, follow="10min"):
    """Many wrong PINs in a short time from a device that is NOT the account's usual device."""
    w, f, flagged = pd.Timedelta(window), pd.Timedelta(follow), set()
    for sender, g in failed.groupby("sender"):
        g = g.sort_values("timestamp")
        for t in g["timestamp"]:
            win = g[(g["timestamp"] >= t - w) & (g["timestamp"] <= t)]
            if len(win) < min_fail:
                continue
            dev = win["device_id"].iloc[-1]
            if dev == usual_device.get(sender):
                continue  # owner on their own phone: likely a forgotten PIN
            flagged.update(win["txn_id"])
            last = win["timestamp"].max()
            later = df[(df["sender"] == sender) & (df["device_id"] == dev)
                       & (df["timestamp"] > last) & (df["timestamp"] <= last + f)]
            flagged.update(later["txn_id"])
    return flagged


def detect_takeover(df, min_amount=20000, fresh="1h"):
    """New device AND new payee (both first seen within the last hour) AND high value."""
    fr = pd.Timedelta(fresh)
    d = df[df["status"] == "SUCCESS"].copy()
    d["sender_first"] = d.groupby("sender")["timestamp"].transform("min")
    d["device_first"] = d.groupby(["sender", "device_id"])["timestamp"].transform("min")
    d["payee_first"] = d.groupby(["sender", "receiver"])["timestamp"].transform("min")
    m = ((d["device_first"] > d["sender_first"])            # sender had history before this device
         & (d["timestamp"] - d["device_first"] <= fr)
         & (d["timestamp"] - d["payee_first"] <= fr)
         & (d["amount"] >= min_amount))
    return set(d[m]["txn_id"])


def detect_structuring(df, low=45000, high=50000, window="6h", min_count=3):
    """Repeated transfers just under a (synthetic) 50,000 limit."""
    w, flagged = pd.Timedelta(window), set()
    d = df[(df["amount"] >= low) & (df["amount"] < high)]
    for sender, g in d.groupby("sender"):
        for t in g["timestamp"]:
            win = g[(g["timestamp"] >= t - w) & (g["timestamp"] <= t)]
            if len(win) >= min_count:
                flagged.update(win["txn_id"])
    return flagged


detections = {
    "1 Mule collection": (detect_mule_collection(ok), "mule_collection"),
    "2 Mule cash-out": (detect_mule_cashout(ok), "mule_cashout"),
    "3 PIN brute force": (detect_pin_bruteforce(failed_pin, tx), "pin_bruteforce"),
    "4 Account takeover": (detect_takeover(tx), "account_takeover"),
    "5 Structuring": (detect_structuring(ok), "structuring"),
}

# ---- Scoring against the answer key ----
label = truth.set_index("txn_id")["scenario"]
print(f"\n{'Detection':<22}{'Caught':>10}{'False pos.':>13}")
print("-" * 45)
for name, (flag, scenario) in detections.items():
    actual = set(label[label == scenario].index)
    tp, fp = len(flag & actual), len(flag - actual)
    print(f"{name:<22}{f'{tp}/{len(actual)}':>10}{fp:>13}")

all_flagged = set().union(*[f for f, _ in detections.values()])
fraud = set(label[label != "normal"].index)
normal_flagged = len(all_flagged - fraud)
print("-" * 45)
print(f"Fraud transactions caught: {len(all_flagged & fraud)}/{len(fraud)}")
print(f"Normal transactions wrongly flagged: {normal_flagged} of {len(label) - len(fraud)}")

# Save what was flagged, with the detections that fired
rows = [(t, name) for name, (flag, _) in detections.items() for t in flag]
out = (pd.DataFrame(rows, columns=["txn_id", "detection"])
         .groupby("txn_id")["detection"].apply(", ".join).reset_index()
         .merge(tx, on="txn_id").sort_values("timestamp"))
out.to_csv("flagged_transactions.csv", index=False)
print("\nSaved flagged_transactions.csv")