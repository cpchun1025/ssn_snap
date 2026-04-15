"""
SSE Live Data Listener for stock 688568
Polls real-time endpoints and logs changes.
"""

import requests
import json
import time
import os
import signal
import sys
from datetime import datetime, timedelta
from dataclasses import dataclass, field
from typing import Optional

# ============================================================
# Configuration
# ============================================================
STOCK_CODE = "688568"
SNAP_INTERVAL = 3        # seconds between snap polls
LINE_INTERVAL = 30       # seconds between line polls
SLOW_INTERVAL = 300      # seconds between slow endpoint polls (announcements, etc.)
LOG_DIR = "sse_live_logs"

os.makedirs(LOG_DIR, exist_ok=True)

# ============================================================
# Session setup
# ============================================================
SESSION = requests.Session()
SESSION.headers.update({
    "User-Agent": "Mozilla/5.0 (Windows NT 10.0; Win64; x64) AppleWebKit/537.36 "
                  "(KHTML, like Gecko) Chrome/131.0.0.0 Safari/537.36",
    "Referer": "https://www.sse.com.cn/",
    "Accept": "*/*",
})


# ============================================================
# JSONP parser
# ============================================================
def parse_jsonp(text: str):
    try:
        start = text.index("(") + 1
        end = text.rindex(")")
        return json.loads(text[start:end])
    except (ValueError, json.JSONDecodeError):
        return None


# ============================================================
# Trading hours check (Shanghai: 9:15-11:30, 13:00-15:00)
# ============================================================
def is_trading_hours() -> bool:
    now = datetime.now()
    # Weekday check (Mon=0 ... Fri=4)
    if now.weekday() > 4:
        return False
    t = now.hour * 100 + now.minute
    # Pre-open auction starts 9:15, morning session ends 11:30
    # Afternoon session 13:00 - 15:00
    return (915 <= t <= 1130) or (1300 <= t <= 1500)


def is_extended_hours() -> bool:
    """Include some buffer around trading hours for pre/post data."""
    now = datetime.now()
    if now.weekday() > 4:
        return False
    t = now.hour * 100 + now.minute
    return 900 <= t <= 1530


# ============================================================
# Data model for tracking changes
# ============================================================
@dataclass
class SnapState:
    last_price: Optional[float] = None
    last_volume: Optional[int] = None
    last_amount: Optional[float] = None
    high: Optional[float] = None
    low: Optional[float] = None
    prev_close: Optional[float] = None
    open_price: Optional[float] = None
    trade_phase: Optional[str] = None
    tick_count: int = 0
    change_count: int = 0


# ============================================================
# Live log writer
# ============================================================
class LiveLogger:
    def __init__(self, log_dir: str, stock_code: str):
        today = datetime.now().strftime("%Y%m%d")
        self.tick_file = open(
            os.path.join(log_dir, f"ticks_{stock_code}_{today}.csv"),
            "a", encoding="utf-8"
        )
        self.event_file = open(
            os.path.join(log_dir, f"events_{stock_code}_{today}.log"),
            "a", encoding="utf-8"
        )
        # Write CSV header if file is new/empty
        if self.tick_file.tell() == 0:
            self.tick_file.write(
                "timestamp,price,change,chg_rate,volume,amount,"
                "high,low,open,prev_close,bid1,ask1,turnover_ratio,phase\n"
            )
            self.tick_file.flush()

    def log_tick(self, data: dict):
        ts = datetime.now().strftime("%Y-%m-%d %H:%M:%S.%f")[:-3]
        snap = data.get("snap", [])
        if not snap:
            return
        # snap is a flat list: [name, last, chg_rate, change, amount, volume,
        #   open, prev_close, ask, bid, high, low, tradephase, turnover_ratio,
        #   totalValue, amp_rate, circulating, up_limit, down_limit, ...]
        s = snap
        line = (
            f"{ts},{s[1]},{s[3]},{s[2]},{s[5]},{s[4]},"
            f"{s[10]},{s[11]},{s[6]},{s[7]},{s[9]},{s[8]},{s[13]},{s[12]}\n"
        )
        self.tick_file.write(line)
        self.tick_file.flush()

    def log_event(self, event_type: str, message: str):
        ts = datetime.now().strftime("%Y-%m-%d %H:%M:%S")
        line = f"[{ts}] [{event_type}] {message}\n"
        self.event_file.write(line)
        self.event_file.flush()
        print(line.strip())

    def close(self):
        self.tick_file.close()
        self.event_file.close()


# ============================================================
# API Fetchers
# ============================================================
def fetch_snap(stock_code: str) -> Optional[dict]:
    try:
        resp = SESSION.get(
            f"https://yunhq.sse.com.cn:32042/v1/sh1/snap/{stock_code}",
            params={
                "callback": "cb",
                "select": "name,last,chg_rate,change,amount,volume,open,prev_close,"
                          "ask,bid,high,low,tradephase,turnover_ratio,totalValue,"
                          "amp_rate,circulating,up_limit,down_limit,fp_volume,"
                          "fp_amount,cpxxprodusta,cpxxlmttype,fp_phase",
                "_": str(int(time.time() * 1000)),
            },
            timeout=5,
        )
        if resp.status_code == 200:
            return parse_jsonp(resp.text)
    except Exception:
        pass
    return None


def fetch_line(stock_code: str) -> Optional[dict]:
    try:
        resp = SESSION.get(
            f"https://yunhq.sse.com.cn:32042/v1/sh1/line/{stock_code}",
            params={
                "callback": "cb",
                "select": "time,price,volume,avg_price,amount,highest,lowest",
                "_": str(int(time.time() * 1000)),
            },
            timeout=5,
        )
        if resp.status_code == 200:
            return parse_jsonp(resp.text)
    except Exception:
        pass
    return None


def fetch_announcements(stock_code: str) -> Optional[dict]:
    try:
        resp = SESSION.get(
            "https://query.sse.com.cn/security/stock/queryCompanyBulletinNew.do",
            params={
                "jsonCallBack": "cb",
                "isPagination": "true",
                "pageHelp.pageSize": "5",
                "pageHelp.cacheSize": "1",
                "pageHelp.pageNo": "1",
                "pageHelp.beginPage": "1",
                "pageHelp.endPage": "1",
                "SECURITY_CODE": stock_code,
                "_": str(int(time.time() * 1000)),
            },
            timeout=10,
        )
        if resp.status_code == 200:
            return parse_jsonp(resp.text)
    except Exception:
        pass
    return None


def fetch_block_trades(stock_code: str) -> Optional[dict]:
    try:
        resp = SESSION.get(
            "https://query.sse.com.cn/commonQuery.do",
            params={
                "jsonCallBack": "cb",
                "isPagination": "true",
                "pageHelp.pageSize": "5",
                "pageHelp.pageNo": "1",
                "pageHelp.beginPage": "1",
                "pageHelp.endPage": "1",
                "pageHelp.cacheSize": "1",
                "sqlId": "COMMON_SSE_XXPL_JYXXPL_DZJYXX_L_1",
                "stockId": stock_code,
                "_": str(int(time.time() * 1000)),
            },
            timeout=10,
        )
        if resp.status_code == 200:
            return parse_jsonp(resp.text)
    except Exception:
        pass
    return None


# ============================================================
# Main Listener Loop
# ============================================================
def main():
    logger = LiveLogger(LOG_DIR, STOCK_CODE)
    state = SnapState()
    last_announcement_ids = set()
    last_block_trade_ids = set()

    last_snap_time = 0
    last_line_time = 0
    last_slow_time = 0

    # Graceful shutdown
    running = True
    def signal_handler(sig, frame):
        nonlocal running
        running = False
        print("\n🛑 Shutting down gracefully...")
    signal.signal(signal.SIGINT, signal_handler)

    logger.log_event("START", f"Listener started for {STOCK_CODE}")

    # Save intraday line data periodically
    today_str = datetime.now().strftime("%Y%m%d")
    line_file = os.path.join(LOG_DIR, f"line_{STOCK_CODE}_{today_str}.json")

    while running:
        now = time.time()

        # ---- SNAP: every N seconds during trading ----
        if now - last_snap_time >= SNAP_INTERVAL:
            last_snap_time = now
            data = fetch_snap(STOCK_CODE)

            if data and "snap" in data:
                snap = data["snap"]
                logger.log_tick(data)
                state.tick_count += 1

                price = snap[1]
                volume = snap[5]
                phase = snap[12] if len(snap) > 12 else "?"

                # Detect price change
                if state.last_price is not None and price != state.last_price:
                    state.change_count += 1
                    direction = "📈" if price > state.last_price else "📉"
                    chg = snap[3]  # absolute change
                    chg_rate = snap[2]  # percentage
                    vol_delta = volume - state.last_volume if state.last_volume else 0

                    msg = (
                        f"{direction} {snap[0]} "
                        f"¥{price} ({'+' if chg >= 0 else ''}{chg} / "
                        f"{'+' if chg_rate >= 0 else ''}{chg_rate}%) "
                        f"Vol:{volume} (+{vol_delta}) Phase:{phase}"
                    )
                    logger.log_event("PRICE", msg)

                elif state.last_price is None:
                    logger.log_event(
                        "INIT",
                        f"First tick: {snap[0]} ¥{price} "
                        f"Open:{snap[6]} PrevClose:{snap[7]} Phase:{phase}"
                    )

                # Detect phase change (e.g., pre-open → continuous → closed)
                if state.trade_phase is not None and phase != state.trade_phase:
                    logger.log_event(
                        "PHASE",
                        f"Trading phase changed: {state.trade_phase} → {phase}"
                    )

                state.last_price = price
                state.last_volume = volume
                state.last_amount = snap[4]
                state.high = snap[10]
                state.low = snap[11]
                state.prev_close = snap[7]
                state.open_price = snap[6]
                state.trade_phase = phase

                # Status line
                sys.stdout.write(
                    f"\r  ⏱ Ticks:{state.tick_count} "
                    f"Changes:{state.change_count} "
                    f"Price:¥{price} "
                    f"H:{state.high} L:{state.low} "
                    f"Vol:{volume} "
                    f"Phase:{phase}   "
                )
                sys.stdout.flush()

        # ---- LINE: every N seconds ----
        if now - last_line_time >= LINE_INTERVAL:
            last_line_time = now
            line_data = fetch_line(STOCK_CODE)
            if line_data and "line" in line_data:
                with open(line_file, "w", encoding="utf-8") as f:
                    json.dump(line_data, f, ensure_ascii=False, indent=2)

        # ---- SLOW ENDPOINTS: every N seconds ----
        if now - last_slow_time >= SLOW_INTERVAL:
            last_slow_time = now

            # Check for new announcements
            ann_data = fetch_announcements(STOCK_CODE)
            if ann_data and ann_data.get("result"):
                for item in ann_data["result"]:
                    ann_id = item.get("BULLETIN_ID") or item.get("FILE_NAME", "")
                    if ann_id and ann_id not in last_announcement_ids:
                        if last_announcement_ids:  # Skip first load
                            title = item.get("TITLE", "Unknown")
                            logger.log_event("📢 ANNOUNCEMENT", f"New: {title}")
                        last_announcement_ids.add(ann_id)

            # Check for new block trades
            bt_data = fetch_block_trades(STOCK_CODE)
            if bt_data and bt_data.get("result"):
                for item in bt_data["result"]:
                    bt_id = (
                        f"{item.get('TRADE_DATE','')}_"
                        f"{item.get('TRADE_PRICE','')}_"
                        f"{item.get('TRADE_VOL','')}"
                    )
                    if bt_id and bt_id not in last_block_trade_ids:
                        if last_block_trade_ids:
                            logger.log_event(
                                "🔶 BLOCK_TRADE",
                                f"Price:{item.get('TRADE_PRICE')} "
                                f"Vol:{item.get('TRADE_VOL')} "
                                f"Date:{item.get('TRADE_DATE')}"
                            )
                        last_block_trade_ids.add(bt_id)

        # ---- Wait outside trading hours ----
        if not is_extended_hours():
            if state.tick_count > 0:
                logger.log_event(
                    "CLOSED",
                    f"Market closed. Day summary — "
                    f"Ticks:{state.tick_count} "
                    f"PriceChanges:{state.change_count} "
                    f"Close:¥{state.last_price} "
                    f"H:{state.high} L:{state.low}"
                )
                # Reset for next day
                state = SnapState()

            # Sleep longer outside hours, but keep checking
            print(f"\r  💤 Market closed. Waiting... (Ctrl+C to stop)   ", end="")
            for _ in range(60):  # wake every 1s to check signal
                if not running:
                    break
                time.sleep(1)
            continue

        time.sleep(0.1)  # Main loop pace

    # Cleanup
    logger.log_event("STOP", "Listener stopped")
    logger.close()
    print(f"\n✅ Logs saved in: {LOG_DIR}/")


if __name__ == "__main__":
    main()