# Varaha 🐗

Low-volatility theta strategy for Nifty weekly options using ATM straddle.

## Mission
> ₹1,200/day (₹1,000 net + ₹200 slippage/brokerage)

## Strategy Parameters

| Parameter | Value |
|-----------|-------|
| Target MTM | ₹1,200 |
| Max Loss | ₹2,500 |
| Initial SL | 30% per leg |
| Roll Trigger | One leg < 15% of other |
| Roll Match | 50% of losing leg |
| Max Adjustments | 1/day |
| Order Type | LIMIT |

## Schedule

| Day | Time | Action |
|-----|------|--------|
| Monday | 09:20 AM | Execute VAR |
| Tuesday | 09:20 AM | Execute VAR |
| Wednesday | 09:20 AM | Execute VAR |
| Thursday | 09:20 AM | Execute VAR |
| Friday | OFF | Low theta decay |

## Execution Flow

1. **09:20 AM** - Sell ATM Call + ATM Put (Straddle)
2. **Monitor** - Every 60 seconds: check target/max loss
3. **Adjust** - Max 1 roll per day (15% trigger → close winner, move SL to BE)
4. **Exit** - Target hit (₹1,200) OR Max loss hit (₹2,500) OR 3:30 PM

## Requirements

- Python 3.10+
- Noren API (Shoonya/Flattrade)
- YFinance for live data

## Run

```bash
python varaha.py
```

## License

MIT