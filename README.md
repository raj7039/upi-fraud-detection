# UPI Fraud Detection (Synthetic Data)

Rule-based detection of common UPI fraud patterns in Python, scored against a labeled synthetic dataset.

**All data is fictional. No real accounts, people or bank data are used.**

## Scenarios

| Scenario | What it looks like |
|---|---|
| Mule collection | Many different senders pay one account within 30 minutes, and the account pays out a large share soon after |
| Mule cash-out | That account sends a large share of the money out within an hour |
| PIN brute force | 5+ wrong PINs within 2 minutes from a device that is not the account's usual device |
| Account takeover | New device and new payee, both within the last hour, with a high-value transfer |
| Structuring | 3+ transfers just under a 50,000 limit within 6 hours (the limit is my own synthetic value) |

The dataset also contains 3000 normal transactions and three legitimate hard cases: a busy shop receiving many payments, a user entering a wrong PIN on their own phone, and a new phone paying a known payee.

## Files

- `generate_data.py`: creates `transactions.csv` (what a detector sees) and `ground_truth.csv` (the answer key)
- `detect.py`: runs five detections, scores them against the answer key, and saves `flagged_transactions.csv`
- `results.txt`: output of the main run (seed 42)
- `results_seed7.txt`: output of a second run on data from a different random seed, with the rules unchanged

## Results

| | Fraud caught | Normal flagged (false positives) |
|---|---|---|
| Before tuning | 43/43 | 21 of 3023 |
| After tuning (seed 42) | 43/43 | 0 of 3023 |
| Second run (seed 7, rules unchanged) | 43/43 | 0 of 3023 |

**Per detection (after tuning, seed 42):** mule collection 25/25, mule cash-out 3/3, PIN brute force 9/9, account takeover 2/2, structuring 4/4, with 0 false positives each.

**Tuning:** The first version flagged the busy shop (mule collection fired on many payers alone) and the forgetful user (the PIN rule fired on the owner's own device). I changed mule collection to also require a large payout soon after, and PIN brute force to ignore the account's usual device.

## Limitations

- **Synthetic data.** I wrote both the fraud scenarios and the rules, so the scores show the rules work as designed, not that they would work on real traffic.
- **The seed 7 run is a weak test.** Changing the seed only changes the random normal traffic and timing. The fraud scenarios and hard cases are hardcoded, so it doesn't show the rules generalize to attacks I did not design.
- **Tuned on the test cases.** The thresholds were adjusted using the same hard cases I used to evaluate them.
- Real fraud is messier. A real system would use more signals, such as device reputation, geolocation and customer history, and would measure precision and recall on far more data.

## Run it

```
pip install pandas
python generate_data.py
python detect.py
```

## Author

Raj Santosh Verma, aspiring SOC Analyst. LinkedIn: linkedin.com/in/raj-verma-69a326403