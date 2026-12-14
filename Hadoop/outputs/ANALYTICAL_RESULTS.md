# Flight Analytics — Results Summary

All values below were computed by the ten Hadoop Streaming jobs on the 1,233,608-record source file. Delayed means arrival delay > 15 minutes; on-time arrival in Q9 means arrival delay ≤ 15 minutes.

## 1. Airline delays, cancellations, and variability

- Highest average arrival delay: **Hawaiian Airlines Inc.** (0.3625 min).
- Highest delay variability: **JetBlue Airways** (population standard deviation 24.3274 min).
- Highest cancellation rate: **Hawaiian Airlines Inc.** (0.0000%). All source records have CANCELLED = 0, so every airline rate is zero.

## 2. Calendar and departure-hour variation

- Highest average arrival delay by month: **06**, -1.4414 min across 105211 flights.
- Highest average arrival delay by day of week: **Friday**, -3.0785 min across 182953 flights.
- Highest average arrival delay by scheduled departure hour: **21**, 0.0350 min across 37351 flights.

## 3. Origin airports and routes (at least 100 valid arrivals)

- Highest-delay origin: **SCK**, 6.4427 min (131 valid arrivals).
- Highest-delay route: **BDL->SJU**, 12.5225 min (111 valid arrivals).

## 4. Recorded delay-cause contributions

- **LATE_AIRCRAFT:** 2216295.0000 minutes (41.9108% of recorded cause minutes).
- **CARRIER:** 1831976.0000 minutes (34.6432% of recorded cause minutes).
- **NAS:** 1239851.0000 minutes (23.4460% of recorded cause minutes).
- **SECURITY:** 0.0000 minutes (0.0000% of recorded cause minutes).
- **WEATHER:** 0.0000 minutes (0.0000% of recorded cause minutes).

Weather and security are present as columns but contain zero minutes throughout this source sample.

## 5. Cancellation reasons and annual cancellation/diversion rates

No cancellation reasons can be ranked because the source contains no cancelled flights. Rates are computed from the unchanged flags:

| Year | Flights | Cancellation rate | Diversion rate |
|---:|---:|---:|---:|
| 2019 | 312036 | 0.0000% | 0.0000% |
| 2020 | 196127 | 0.0000% | 0.0000% |
| 2021 | 255260 | 0.0000% | 0.0000% |
| 2022 | 281271 | 0.0000% | 0.0000% |
| 2023 | 188914 | 0.0000% | 0.0000% |

The 2020 rates are therefore both 0%; this is a property of the supplied sampled dataset, not an imputed result.

## 6. Distance and departure-delay recovery

- Distance versus arrival-delay Pearson correlation: **-0.0102** (n = 1233608).
- Among 369898 departures with departure delay > 0, mean net recovery was **6.9690 min**; 75.5303% recovered some delay.

## 7. Taxi-out association and airport taxi times

- Taxi-out versus arrival-delay Pearson correlation: **0.2863** (n = 1233608).
- Longest average taxi-out: **DIK**, 24.7879 min across 33 flights.

## 8. Post-2020 delayed-flight proportions versus identical 2019 months

- **2021:** average same-month change **-1.4194 percentage points** (range -6.7190 to 3.8120 points).
- **2022:** average same-month change **1.9120 percentage points** (range -2.4643 to 4.0647 points).
- **2023:** average same-month change **2.3922 percentage points** (range -2.7529 to 6.1289 points).

Month-level counts, rates, percentage-point changes, and relative changes are in the Q8 CSV.

## 9. Late departures arriving on time

**238324 of 369898** late-departing flights (64.4297%) arrived within 15 minutes of schedule.

