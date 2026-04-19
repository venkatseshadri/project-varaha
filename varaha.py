#!/usr/bin/env python3
"""
Varaha 🐗 - Low-Volatility Theta Strategy
==========================================
ATM Straddle on Nifty Weekly Options
Entry: 9:20 AM | Exit: 3:30 PM | Days: Mon-Thu
Target: ₹1,200/day | Max Loss: ₹2,500/day
"""

import sys
import time
import logging
import json
import signal
from datetime import datetime, timedelta
from typing import Optional, Dict, List, Tuple
from dataclasses import dataclass

# ============== CONFIGURATION ==============
CONFIG = {
    "strategy_code": "VAR",
    "target_profit": 1200,      # ₹1,200 target
    "max_loss": 2500,           # ₹2,500 max loss
    "initial_sl_pct": 0.30,     # 30% SL per leg
    "roll_trigger_pct": 0.15,   # Roll when one leg < 15% of other
    "roll_match_pct": 0.50,     # Match 50% of losing leg
    "max_adjustments": 1,       # Max 1 roll per day
    "entry_time": "09:20",       # Entry at 9:20 AM
    "exit_time": "15:30",       # Exit at 3:30 PM
    "check_interval": 60,       # Check every 60 seconds
    "underlying": "^NSEI",      # Nifty 50
    "lot_size": 25,             # Nifty lot size
    "strike_interval": 50,      # Nifty strike interval
}

# ============== LOGGING SETUP ==============
def setup_logging():
    """Initialize logging."""
    log_file = f"/tmp/varaha_{datetime.now().strftime('%Y%m%d')}.log"
    logging.basicConfig(
        level=logging.INFO,
        format="%(asctime)s [%(levelname)s] %(message)s",
        handlers=[
            logging.FileHandler(log_file),
            logging.StreamHandler(sys.stdout),
        ],
    )
    return logging.getLogger("Varaha")


logger = setup_logging()


# ============== DATA CLASSES ==============
@dataclass
class Position:
    """Option position."""
    symbol: str
    action: str  # BUY or SELL
    quantity: int
    strike: int
    option_type: str  # CE or PE
    entry_price: float
    current_price: float = 0.0
    order_id: str = ""


@dataclass
class PnL:
    """Profit and Loss tracking."""
    realized: float = 0.0
    unrealized: float = 0.0
    total: float = 0.0


# ============== MAIN STRATEGY ==============
class VarahaStrategy:
    """Varaha theta strategy executor."""
    
    def __init__(self, broker_api=None, yfinance_fetcher=None):
        self.api = broker_api
        self.yf = yfinance_fetcher
        self.positions: List[Position] = []
        self.entry_prices: Dict[str, float] = {}
        self.adjustments_today = 0
        self.entry_time: Optional[datetime] = None
        self.running = False
        self.current_expiry = ""
        
        # P&L Tracking
        self.target_hit = False
        self.max_loss_hit = False
        self.pnl = PnL()
        
    def signal_handler(self, signum, frame):
        """Handle graceful shutdown."""
        logger.info("🛑 Signal received, shutting down gracefully...")
        self.running = False
        self.close_all_positions()
        sys.exit(0)
    
    def get_next_expiry(self) -> str:
        """Get next Friday expiry in YYMMDD format."""
        today = datetime.now()
        days_until_friday = (4 - today.weekday()) % 7
        if days_until_friday == 0:
            days_until_friday = 7
        next_friday = today + timedelta(days=days_until_friday)
        return next_friday.strftime("%y%m%d")
    
    def get_atm_strike(self) -> int:
        """Get ATM strike for Nifty."""
        try:
            if self.yf:
                # Use provided YFinance fetcher
                data = self.yf.fetch_quote("^NSEI")
                spot = data.get("close", 0)
            else:
                # Fallback: use yfinance directly
                import yfinance as yf
                ticker = yf.Ticker("^NSEI")
                spot = ticker.fast_info.get("last_price") or ticker.history(period="1d")["Close"].iloc[-1]
            
            if spot:
                atm = round(spot / CONFIG["strike_interval"]) * CONFIG["strike_interval"]
                logger.info(f"📊 Nifty Spot: {spot} → ATM Strike: {atm}")
                return int(atm)
        except Exception as e:
            logger.error(f"Error fetching ATM: {e}")
        
        # Fallback: return a default (should not happen in production)
        return 22500
    
    def get_option_symbol(self, strike: int, option_type: str, expiry: str) -> str:
        """Generate option symbol."""
        return f"NIFTY{expiry}{strike}{option_type}"
    
    def place_straddle(self) -> bool:
        """Place ATM straddle (Sell Call + Sell Put)."""
        try:
            strike = self.get_atm_strike()
            expiry = self.get_next_expiry()
            self.current_expiry = expiry
            
            # Place sell orders for both legs
            call_symbol = self.get_option_symbol(strike, "CE", expiry)
            put_symbol = self.get_option_symbol(strike, "PE", expiry)
            
            logger.info(f"🎯 Placing Straddle: Strike {strike}, Expiry {expiry}")
            
            # In production, uncomment broker API calls:
            # call_order = self.api.place_order(
            #     symbol=call_symbol,
            #     action="SELL",
            #     quantity=1,
            #     order_type="LIMIT",
            #     price=0  # Market order
            # )
            # put_order = self.api.place_order(
            #     symbol=put_symbol,
            #     action="SELL",
            #     quantity=1,
            #     order_type="LIMIT",
            #     price=0
            # )
            
            # Simulated for testing
            entry_call = 120.0  # Placeholder
            entry_put = 115.0   # Placeholder
            
            self.positions = [
                Position(
                    symbol=call_symbol,
                    action="SELL",
                    quantity=1,
                    strike=strike,
                    option_type="CE",
                    entry_price=entry_call,
                    order_id="CALL001"
                ),
                Position(
                    symbol=put_symbol,
                    action="SELL",
                    quantity=1,
                    strike=strike,
                    option_type="PE",
                    entry_price=entry_put,
                    order_id="PUT001"
                ),
            ]
            
            self.entry_prices = {call_symbol: entry_call, put_symbol: entry_put}
            self.entry_time = datetime.now()
            
            logger.info(f"✅ Straddle placed | Call: {entry_call} | Put: {entry_put}")
            return True
            
        except Exception as e:
            logger.error(f"Error placing straddle: {e}")
            return False
    
    def get_current_prices(self) -> Dict[str, float]:
        """Get current option prices from broker."""
        prices = {}
        try:
            if self.api:
                for pos in self.positions:
                    quote = self.api.get_quotes(pos.symbol)
                    prices[pos.symbol] = quote.get("last", pos.entry_price)
            else:
                # Simulated prices for testing
                for symbol in self.entry_prices.keys():
                    # Add some variation
                    prices[symbol] = self.entry_prices[symbol] * 0.9  # 10% gain from theta
        except Exception as e:
            logger.warning(f"Error getting prices: {e}")
            # Use entry prices as fallback
            prices = self.entry_prices.copy()
        
        return prices
    
    def calculate_pnl(self, current_prices: Dict[str, float]) -> PnL:
        """Calculate current P&L."""
        unrealized = 0.0
        
        for pos in self.positions:
            entry = self.entry_prices.get(pos.symbol, pos.entry_price)
            current = current_prices.get(pos.symbol, entry)
            
            # Short position: profit when price drops
            # P&L = (Entry - Current) * Quantity * Lot Size
            pnl_per_lot = (entry - current) * CONFIG["lot_size"]
            unrealized += pnl_per_lot * pos.quantity
        
        total = unrealized  # No realized P&L yet
        
        return PnL(realized=0, unrealized=unrealized, total=total)
    
    def check_exit_conditions(self, pnl: PnL) -> Tuple[bool, str]:
        """Check if we should exit."""
        
        # Target hit
        if pnl.unrealized >= CONFIG["target_profit"]:
            logger.info(f"🎯 Target hit: ₹{pnl.unrealized}")
            return True, "TARGET_HIT"
        
        # Max loss hit
        if pnl.unrealized <= -CONFIG["max_loss"]:
            logger.warning(f"🛑 Max loss hit: ₹{pnl.unrealized}")
            return True, "MAX_LOSS"
        
        # Exit time
        current_time = datetime.now().strftime("%H:%M")
        if current_time >= CONFIG["exit_time"]:
            logger.info(f"⏰ Exit time reached: {current_time}")
            return True, "TIME_EXIT"
        
        return False, ""
    
    def check_roll_conditions(self, prices: Dict[str, float]) -> Tuple[bool, str]:
        """Check if roll conditions are met."""
        if len(prices) < 2:
            return False, ""
        
        values = [p for p in prices.values() if p > 0]
        if len(values) < 2:
            return False, ""
        
        # Check if one leg is < 15% of the other
        ratio = min(values) / max(values)
        if ratio < CONFIG["roll_trigger_pct"]:
            # Determine direction
            positions_by_price = [(sym, pr) for sym, pr in prices.items()]
            positions_by_price.sort(key=lambda x: x[1])
            
            cheapest = positions_by_price[0][0]
            direction = "up" if "CE" in cheapest else "down"
            return True, direction
        
        return False, ""
    
    def roll_position(self, direction: str) -> bool:
        """Roll to next strike (ITM)."""
        if self.adjustments_today >= CONFIG["max_adjustments"]:
            logger.warning("⚠️ Max adjustments reached today")
            return False
        
        # Find current strike
        current_strike = self.positions[0].strike
        new_strike = current_strike + CONFIG["strike_interval"] if direction == "up" else current_strike - CONFIG["strike_interval"]
        
        logger.info(f"🔄 Rolling from {current_strike} to {new_strike} ({direction})")
        
        # In production: close losing leg, roll to new strike
        # Implementation depends on broker API
        
        self.adjustments_today += 1
        return True
    
    def close_all_positions(self):
        """Close all open positions."""
        if not self.positions:
            return
            
        logger.info("🔚 Closing all positions...")
        try:
            for pos in self.positions:
                # In production: place cover order
                # self.api.place_order(
                #     symbol=pos.symbol,
                #     action="BUY",  # Cover the short
                #     quantity=pos.quantity,
                #     order_type="LIMIT",
                #     price=0
                # )
                pass
            self.positions.clear()
        except Exception as e:
            logger.error(f"Error closing positions: {e}")
    
    def log_status(self, pnl: PnL, prices: Dict[str, float]):
        """Log current status."""
        logger.info(
            f"📊 P&L: ₹{pnl.unrealized:+.0f} | "
            f"Target: ₹{CONFIG['target_profit']} | "
            f"Max Loss: -₹{CONFIG['max_loss']} | "
            f"Adjustments: {self.adjustments_today}/{CONFIG['max_adjustments']}"
        )
        for sym, price in prices.items():
            entry = self.entry_prices.get(sym, 0)
            pnl_pos = (entry - price) * CONFIG["lot_size"]
            logger.info(f"  {sym}: ₹{price:.2f} (Entry: ₹{entry:.2f}, P&L: ₹{pnl_pos:+.0f})")
    
    def run(self):
        """Main execution loop."""
        self.running = True
        signal.signal(signal.SIGINT, self.signal_handler)
        signal.signal(signal.SIGTERM, self.signal_handler)
        
        logger.info(f"🚀 Starting Varaha 🐗 | Target: ₹{CONFIG['target_profit']} | Max Loss: ₹{CONFIG['max_loss']}")
        
        # Place straddle at 9:20
        current_time = datetime.now().strftime("%H:%M")
        if current_time < CONFIG["entry_time"]:
            wait_seconds = 0  # Already past entry time
            logger.info(f"⏳ Waiting until {CONFIG['entry_time']}...")
            # In production: calculate wait time
        
        # Place the straddle
        if not self.place_straddle():
            logger.error("❌ Failed to place straddle, exiting")
            return
        
        # Main monitoring loop
        while self.running:
            current_time = datetime.now().strftime("%H:%M")
            
            # Get current prices
            current_prices = self.get_current_prices()
            
            # Calculate P&L
            pnl = self.calculate_pnl(current_prices)
            
            # Check exit conditions
            should_exit, reason = self.check_exit_conditions(pnl)
            if should_exit:
                logger.info(f"🏁 Exiting: {reason} | Final P&L: ₹{pnl.unrealized}")
                break
            
            # Check roll conditions (only if adjustments remaining)
            if self.adjustments_today < CONFIG["max_adjustments"]:
                should_roll, direction = self.check_roll_conditions(current_prices)
                if should_roll:
                    self.roll_position(direction)
            
            # Log status
            self.log_status(pnl, current_prices)
            
            # Wait before next check
            time.sleep(CONFIG["check_interval"])
        
        # Exit: close all positions
        self.close_all_positions()
        logger.info(f"🏁 Varaha finished | P&L: ₹{self.pnl.unrealized}")
        
        return self.pnl.unrealized


def main():
    """Entry point."""
    logger.info("🦞 Varaha v1.0.0 - Low-Volatility Theta Strategy")
    
    # Initialize strategy (with None for API - will use simulated)
    strategy = VarahaStrategy(broker_api=None, yfinance_fetcher=None)
    
    # Run
    final_pnl = strategy.run()
    
    logger.info(f"✅ Session complete | Final P&L: ₹{final_pnl}")


if __name__ == "__main__":
    main()