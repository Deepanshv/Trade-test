# Change these to suit you.
# Where ideas are emailed. Left blank on purpose: in a PUBLIC repo a hard-coded address
# would be visible to everyone. If you send from the same Gmail you want to receive at,
# it goes there automatically. To send elsewhere, set the MAIL_TO secret in Actions.
MAIL_TO_DEFAULT = ""
CAPITAL = 50_000          # total money you trade with (Rs)
RISK_PCT = 0.5            # max % of CAPITAL lost if one trade hits stop loss
MAX_TRADES = 5           # up to this many trade ideas on strong days (quality filters still apply)
REWARD_RISK = 1.5         # target distance = 1.5 x stop distance
SLOTS = 3                 # capital is split into this many parts, one per trade
SLIPPAGE_PCT = 0.05       # assumed price slip on each side, % (estimate)
BROKERAGE_PCT = 0.03      # per order, % ... check your broker
BROKERAGE_CAP = 20        # ... or this many rupees, whichever is lower
RANGE_MINUTES = 15        # opening range: 15 or 30
MIN_STOP_PCT = 0.4        # stop is never closer than this % of price
MIN_PRICE = 100           # skip very low priced shares
MIN_OPEN_VOLUME = 1.2     # today's opening volume vs its recent average (0 = off)
NIFTY_FILTER = True       # only buy if Nifty is up at the opening, only sell if down
MIN_NIFTY_MOVE = 0.0      # skip flat days: Nifty must have moved this % (0 = off)
MAX_GAP_PCT = 2.0         # skip stocks that open further than this from yesterday's close
STOP_ATR_MULT = 0.5       # stop distance is capped at this fraction of ATR (higher = wider stop)
EXIT_MODE = "target"      # "target" = fixed REWARD_RISK target; "trail" = breakeven-then-trail, let winners run
MIN_NET_RR = 0.0          # reject a trade if its reward:risk AFTER costs is below this (0 = off)
MONTE_CARLO = True        # attach per-idea odds (the "time machine": replay + real history)
MC_REPLAYS = 4000         # simulated sessions per idea (more = steadier, slower)
MC_SEED = 19              # fixed, so the odds are reproducible
MC_WINDOW = 2             # resample bars within +/- this many 5-minute slots of the same time
MC_FILTER = True          # hide ideas the odds say lean toward the stop (keep coin-flip or better)
COOLOFF_LOSSES = 3        # after this many losing paper trades in a row, show a "step away" banner

# Large, liquid NSE stocks (Yahoo symbols). Edit freely.
UNIVERSE = {
    "RELIANCE": "Reliance Industries", "HDFCBANK": "HDFC Bank", "ICICIBANK": "ICICI Bank",
    "INFY": "Infosys", "TCS": "Tata Consultancy Services", "SBIN": "State Bank of India",
    "BHARTIARTL": "Bharti Airtel", "ITC": "ITC", "LT": "Larsen & Toubro",
    "AXISBANK": "Axis Bank", "KOTAKBANK": "Kotak Mahindra Bank", "HINDUNILVR": "Hindustan Unilever",
    "BAJFINANCE": "Bajaj Finance", "MARUTI": "Maruti Suzuki", "SUNPHARMA": "Sun Pharma",
    "M&M": "Mahindra and Mahindra", "HCLTECH": "HCL Technologies", "NTPC": "NTPC",
    "TITAN": "Titan Company", "ULTRACEMCO": "UltraTech Cement", "POWERGRID": "Power Grid",
    "TATASTEEL": "Tata Steel", "ASIANPAINT": "Asian Paints", "ADANIPORTS": "Adani Ports",
    "COALINDIA": "Coal India", "ONGC": "ONGC", "JSWSTEEL": "JSW Steel", "WIPRO": "Wipro",
    "BAJAJ-AUTO": "Bajaj Auto", "HINDALCO": "Hindalco", "TECHM": "Tech Mahindra",
    "CIPLA": "Cipla", "DRREDDY": "Dr Reddy's", "EICHERMOT": "Eicher Motors",
    "GRASIM": "Grasim", "NESTLEIND": "Nestle India", "BEL": "Bharat Electronics",
}
INDEX = "^NSEI"

# At most one trade per sector, so all trades do not fail together.
SECTORS = {
    "bank/finance": "HDFCBANK ICICIBANK SBIN AXISBANK KOTAKBANK BAJFINANCE",
    "it": "INFY TCS HCLTECH WIPRO TECHM",
    "auto": "MARUTI M&M BAJAJ-AUTO EICHERMOT",
    "metal/mining": "TATASTEEL JSWSTEEL HINDALCO COALINDIA",
    "pharma": "SUNPHARMA CIPLA DRREDDY",
    "energy/power": "RELIANCE NTPC POWERGRID ONGC",
    "cement": "ULTRACEMCO GRASIM",
    "consumer": "ITC HINDUNILVR NESTLEIND TITAN ASIANPAINT",
}
