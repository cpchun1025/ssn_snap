#!/usr/bin/env python3
"""
SSE Data Fetcher v2 — Multi-ticker, board-aware, bilingual, concurrent
Based on SSE frontend JS source analysis (search_stocksDepositoryReceipts_2021.js)

Usage:
    python sse_fetcher_v2.py                    # fetch configured TICKERS
    python sse_fetcher_v2.py --list-all         # fetch full stock list first, then all
"""

import requests
import json
import os
import sys
import time
import threading
from datetime import datetime, timedelta
from concurrent.futures import ThreadPoolExecutor, as_completed

# ╔══════════════════════════════════════════════════════════════╗
# ║  CONFIGURATION — edit this section                          ║
# ╚══════════════════════════════════════════════════════════════╝

BASE_DIR        = "data"              # root output directory → data/{date}/...
TICKERS         = ["600000", "601318", "688388", "600388", "688568", "688981"]  # default tickers (override with --list-all)
BATCH_SIZE      = 2                   # concurrent tickers per batch (2 safe, 3 aggressive)
MIN_INTERVAL    = 0.45                # seconds between ANY two HTTP requests (global)
BATCH_COOLDOWN  = 3.0                 # seconds pause between batches
TARGET_ROWS     = 50                  # max rows per paginated endpoint
PAGE_SIZE       = 50                  # rows per page request

# ╔══════════════════════════════════════════════════════════════╗
# ║  DERIVED CONSTANTS — do not edit                            ║
# ╚══════════════════════════════════════════════════════════════╝

NOW             = datetime.now()
DATE_TAG        = NOW.strftime("%Y%m%d")
TODAY_DASH      = NOW.strftime("%Y-%m-%d")
TODAY_COMPACT   = NOW.strftime("%Y%m%d")
TIMESTAMP       = NOW.strftime("%Y%m%d_%H%M%S")
ONE_YEAR_AGO    = (NOW - timedelta(days=365)).strftime("%Y%m%d")
THREE_YEAR_AGO  = (NOW - timedelta(days=1095)).strftime("%Y-%m-%d")

DATE_DIR        = os.path.join(BASE_DIR, DATE_TAG)
MARKET_DIR      = os.path.join(DATE_DIR, "_market")

# URLs
QUERY_URL       = "https://query.sse.com.cn/commonQuery.do"
SOA_QUERY_URL   = "https://query.sse.com.cn/commonSoaQuery.do"
SSE_QUERY_URL   = "https://query.sse.com.cn/sseQuery/commonQuery.do"
ANNOUNCE_URL    = "https://query.sse.com.cn/security/stock/queryCompanyBulletinNew.do"
HQ_SNAP_URL     = "https://yunhq.sse.com.cn:32042/v1/sh1/snap"
HQ_LINE_URL     = "https://yunhq.sse.com.cn:32042/v1/sh1/line"


# ╔══════════════════════════════════════════════════════════════╗
# ║  BILINGUAL NAME MAP                                         ║
# ╚══════════════════════════════════════════════════════════════╝

EN_NAMES = {
    # market-wide
    "RZRQ_汇总":               "margin_trading_market_summary",
    # per-ticker
    "01_公司概况":              "01_company_overview",
    "02_证券类型":              "02_security_type",
    "03_实时行情快照":          "03_realtime_snapshot",
    "04_成交概况_每日":         "04_trading_overview_daily",
    "05_融资融券_汇总":         "05_margin_trading_summary",
    "06_融资融券_明细":         "06_margin_trading_detail",
    "07_大宗交易":              "07_block_trades",
    "08_交易信息公开":          "08_trading_disclosure",
    "09_股本结构":              "09_share_structure",
    "10_前十大股东":            "10_top10_shareholders",
    "11_筹资_首发增发":         "11_fundraising_ipo_seo",
    "12_筹资_配股":             "12_fundraising_rights_issue",
    "13_筹资_B股首发":          "13_fundraising_b_share_ipo",
    "14_筹资_B股增发":          "14_fundraising_b_share_seo",
    "15_筹资_B股配股":          "15_fundraising_b_share_rights",
    "16_首日表现":              "16_first_day_performance",
    "17_利润分配_分红":         "17_profit_dividend_cash",
    "18_利润分配_送股":         "18_profit_dividend_stock",
    "19_利润分配_分红B":        "19_profit_dividend_cash_b",
    "20_公司公告":              "20_company_announcements",
    "21_监管措施":              "21_regulatory_actions",
    "22_监管问询":              "22_regulatory_inquiries",
    "23_分时行情":              "23_intraday_line",
    "_combined":                "_combined",
}


# ╔══════════════════════════════════════════════════════════════╗
# ║  GLOBAL RATE LIMITER                                        ║
# ╚══════════════════════════════════════════════════════════════╝

class RateLimiter:
    """Thread-safe rate limiter: ensures min interval between requests."""
    def __init__(self, min_interval: float):
        self.min_interval = min_interval
        self._lock = threading.Lock()
        self._last = 0.0
        self._count = 0

    def wait(self):
        with self._lock:
            now = time.time()
            gap = now - self._last
            if gap < self.min_interval:
                time.sleep(self.min_interval - gap)
            self._last = time.time()
            self._count += 1

    @property
    def total_requests(self):
        return self._count


LIMITER = RateLimiter(MIN_INTERVAL)


# ╔══════════════════════════════════════════════════════════════╗
# ║  HTTP SESSION                                               ║
# ╚══════════════════════════════════════════════════════════════╝

SESSION = requests.Session()
SESSION.headers.update({
    "User-Agent":      "Mozilla/5.0 (Windows NT 10.0; Win64; x64) AppleWebKit/537.36 "
                       "(KHTML, like Gecko) Chrome/131.0.0.0 Safari/537.36",
    "Referer":         "https://www.sse.com.cn/",
    "Accept":          "*/*",
    "Accept-Language":  "zh-CN,zh;q=0.9,en;q=0.8",
})

# thread-local session (avoid connection conflicts)
_thread_local = threading.local()

def get_session():
    if not hasattr(_thread_local, "session"):
        s = requests.Session()
        s.headers.update(SESSION.headers)
        _thread_local.session = s
    return _thread_local.session


# ╔══════════════════════════════════════════════════════════════╗
# ║  BOARD DETECTION                                            ║
# ╚══════════════════════════════════════════════════════════════╝

def detect_board(code: str) -> str:
    """688xxx → KCB (科创板), else → MAIN (主板)"""
    return "KCB" if code.startswith("688") else "MAIN"

def is_kcb(code: str) -> bool:
    return detect_board(code) == "KCB"


# ╔══════════════════════════════════════════════════════════════╗
# ║  ENDPOINT CATALOG BUILDERS                                  ║
# ╚══════════════════════════════════════════════════════════════╝

def build_market_catalog() -> dict:
    """Market-wide endpoints — run once, not per ticker."""
    return {
        "RZRQ_汇总": {
            "url": SOA_QUERY_URL,
            "paginated": True,
            "result_key": "result",
            "params": {
                "jsonCallBack": "callback",
                "isPagination": "true",
                "sqlId": "RZRQ_HZ_INFO",
                "pageHelp.pageSize": str(PAGE_SIZE),
                "pageHelp.pageNo": "1",
                "pageHelp.beginPage": "1",
                "pageHelp.endPage": "1",
                "pageHelp.cacheSize": "1",
            }
        },
    }


def build_ticker_catalog(code: str) -> dict:
    """
    Per-ticker endpoints — board-aware.
    Corrected from SSE JS source: search_stocksDepositoryReceipts_2021.js
    Key fixes:
      - 交易信息公开: MAIN uses commonSoaQuery + JYGKXX_ZL + token=QUERY
      - 十大股东: uses commonSoaQuery (not commonQuery)
      - LIST_BOARD: 1=主板, 2=科创板
      - IS_STAR: 0=主板, 1=科创板
    """
    board       = detect_board(code)
    star        = board == "KCB"
    list_board  = "2" if star else "1"
    is_star     = "1" if star else "0"

    cat = {}

    # ── 01 公司概况 ──────────────────────────────────────────
    cat["01_公司概况"] = {
        "url": QUERY_URL,
        "paginated": False,
        "params": {
            "jsonCallBack": "callback",
            "isPagination": "false",
            "sqlId": "COMMON_SSE_CP_GPJCTPZ_GPLB_GPGK_GSGK_C",
            "COMPANY_CODE": code,
        }
    }

    # ── 02 证券类型 ──────────────────────────────────────────
    cat["02_证券类型"] = {
        "url": QUERY_URL,
        "paginated": False,
        "params": {
            "jsonCallBack": "callback",
            "isPagination": "false",
            "sqlId": "COMMON_SSE_ZQLX_C",
            "SEC_CODE": code,
        }
    }

    # ── 03 实时行情快照 ─────────────────────────────────────
    snap_select = (
        "name,last,chg_rate,change,amount,volume,open,prev_close,"
        "ask,bid,high,low,tradephase,turnover_ratio,totalValue,"
        "amp_rate,circulating,up_limit,down_limit,"
    )
    if star:
        snap_select += "fp_volume,fp_amount,cpxxprodusta,cpxxlmttype,fp_phase"
    else:
        snap_select += "hlt_tag,gdr_ratio,gdr_prevpx,gdr_currency"

    cat["03_实时行情快照"] = {
        "url": f"{HQ_SNAP_URL}/{code}",
        "paginated": False,
        "params": {
            "callback": "callback",
            "select": snap_select,
        }
    }

    # ── 04 成交概况(日) ─────────────────────────────────────
    cat["04_成交概况_每日"] = {
        "url": QUERY_URL,
        "paginated": False,
        "params": {
            "jsonCallBack": "callback",
            "isPagination": "false",
            "sqlId": "COMMON_SSE_CP_GPJCTPZ_GPLB_CJGK_MRGK_C",
            "SEC_CODE": code,
            "TX_DATE": "",           # empty → latest
        }
    }

    # ── 06 融资融券明细 ─────────────────────────────────────
    cat["06_融资融券_明细"] = {
        "url": SOA_QUERY_URL,        # ← commonSoaQuery!
        "paginated": True,
        "result_key": "result",
        "params": {
            "jsonCallBack": "callback",
            "isPagination": "true",
            "pageHelp.pageSize": str(PAGE_SIZE),
            "pageHelp.pageCount": "50",
            "pageHelp.pageNo": "1",
            "pageHelp.beginPage": "1",
            "pageHelp.cacheSize": "1",
            "pageHelp.endPage": "6",
            "sqlId": "RZRQ_MX_INFO",
            "preStockCode": code,
            "beginDate": ONE_YEAR_AGO,
            "endDate": TODAY_COMPACT,
        }
    }

    # ── 07 大宗交易 ─────────────────────────────────────────
    cat["07_大宗交易"] = {
        "url": QUERY_URL,
        "paginated": True,
        "result_key": "result",
        "params": {
            "jsonCallBack": "callback",
            "isPagination": "true",
            "pageHelp.pageSize": str(PAGE_SIZE),
            "pageHelp.pageNo": "1",
            "pageHelp.beginPage": "1",
            "pageHelp.endPage": "5",
            "pageHelp.cacheSize": "1",
            "sqlId": "COMMON_SSE_XXPL_JYXXPL_DZJYXX_L_1",
            "stockId": code,
            "startDate": "",
            "endDate": "",
        }
    }

    # ── 08 交易信息公开 ★ board-dependent ★ ─────────────────
    if star:
        cat["08_交易信息公开"] = {
            "url": QUERY_URL,
            "paginated": True,
            "result_key": "result",
            "params": {
                "jsonCallBack": "callback",
                "isPagination": "true",
                "pageHelp.pageSize": str(PAGE_SIZE),
                "pageHelp.pageCount": "5",
                "pageHelp.pageNo": "1",
                "pageHelp.beginPage": "1",
                "pageHelp.cacheSize": "1",
                "pageHelp.endPage": "5",
                "sqlId": "COMMON_SSE_PL_JYXXPL_KCBJYGKXX_GGCX_L",
                "secCode": code,
                "refType": "",
                "beginDate": "",
                "endDate": "",
            }
        }
    else:
        cat["08_交易信息公开"] = {
            "url": SOA_QUERY_URL,    # ← MAIN uses commonSoaQuery!
            "paginated": True,
            "result_key": "result",
            "params": {
                "jsonCallBack": "callback",
                "isPagination": "true",
                "pageHelp.pageSize": str(PAGE_SIZE),
                "pageHelp.pageCount": "5",
                "pageHelp.pageNo": "1",
                "pageHelp.beginPage": "1",
                "pageHelp.cacheSize": "1",
                "pageHelp.endPage": "5",
                "token": "QUERY",    # ← MAIN board needs this!
                "sqlId": "JYGKXX_ZL",
                "secCode": code,
                "branchName": "",
                "refType": "",
                "tradeDateStart": "2017-01-01",
                "tradeDateEnd": TODAY_DASH,
            }
        }

    # ── 09 股本结构 ─────────────────────────────────────────
    cat["09_股本结构"] = {
        "url": QUERY_URL,
        "paginated": False,
        "params": {
            "jsonCallBack": "callback",
            "isPagination": "false",
            "sqlId": "COMMON_SSE_CP_GPJCTPZ_GPLB_GPGK_GBJG_C",
            "COMPANY_CODE": code,
        }
    }

    # ── 10 前十大股东 ───────────────────────────────────────
    cat["10_前十大股东"] = {
        "url": SOA_QUERY_URL,        # ← commonSoaQuery!
        "paginated": False,
        "params": {
            "jsonCallBack": "callback",
            "isPagination": "false",
            "sqlId": "COMMON_SSE_PL_XBRL_TOP10SHAREHOLDERS",
            "stockId": code,
        }
    }

    # ── 11 筹资_首发增发 ────────────────────────────────────
    cat["11_筹资_首发增发"] = {
        "url": QUERY_URL,
        "paginated": False,
        "params": {
            "jsonCallBack": "callback",
            "isPagination": "false",
            "sqlId": "COMMON_SSE_CP_GPJCTPZ_GPLB_CZQK_AGKCBZFSF_S",
            "COMPANY_CODE": code,
            "ISS_FLAG": "1,2",
            "LIST_BOARD": list_board,   # ← board-aware
            "type": "inParams",
        }
    }

    # ── 12 筹资_配股 ────────────────────────────────────────
    cat["12_筹资_配股"] = {
        "url": QUERY_URL,
        "paginated": False,
        "params": {
            "jsonCallBack": "callback",
            "isPagination": "false",
            "sqlId": "COMMON_SSE_CP_GPJCTPZ_GPLB_CZQK_AGKCBPG_S",
            "COMPANY_CODE": code,
            "LIST_BOARD": list_board,   # ← board-aware
        }
    }

    # ── 13-15 B股筹资 (only for MAIN board) ─────────────────
    if not star:
        cat["13_筹资_B股首发"] = {
            "url": QUERY_URL,
            "paginated": False,
            "params": {
                "jsonCallBack": "callback",
                "isPagination": "false",
                "sqlId": "COMMON_SSE_ZQPZ_GPLB_CZQK_BGSCFX_S",
                "productid": code,
            }
        }
        cat["14_筹资_B股增发"] = {
            "url": QUERY_URL,
            "paginated": False,
            "params": {
                "jsonCallBack": "callback",
                "isPagination": "false",
                "sqlId": "COMMON_SSE_ZQPZ_GPLB_CZQK_BGZF_S",
                "productid": code,
            }
        }
        cat["15_筹资_B股配股"] = {
            "url": QUERY_URL,
            "paginated": False,
            "params": {
                "jsonCallBack": "callback",
                "isPagination": "false",
                "sqlId": "COMMON_SSE_ZQPZ_GPLB_CZQK_BGPG_S",
                "productid": code,
            }
        }

    # ── 16 首日表现 ─────────────────────────────────────────
    cat["16_首日表现"] = {
        "url": QUERY_URL,
        "paginated": True,
        "result_key": "result",
        "params": {
            "jsonCallBack": "callback",
            "isPagination": "true",
            "pageHelp.pageSize": str(PAGE_SIZE),
            "pageHelp.pageNo": "1",
            "pageHelp.beginPage": "1",
            "pageHelp.cacheSize": "1",
            "pageHelp.endPage": "1",
            "sqlId": "COMMON_SSE_SJ_GPSJ_SRBX_L",
            "COMPANY_CODE": code,
            "START_DATE": "",
            "END_DATE": "",
        }
    }

    # ── 17 利润分配_分红 ────────────────────────────────────
    cat["17_利润分配_分红"] = {
        "url": QUERY_URL,
        "paginated": True,
        "result_key": "result",
        "params": {
            "jsonCallBack": "callback",
            "isPagination": "true",
            "pageHelp.pageSize": str(PAGE_SIZE),
            "pageHelp.pageNo": "1",
            "pageHelp.beginPage": "1",
            "pageHelp.cacheSize": "1",
            "pageHelp.endPage": "1",
            "sqlId": "COMMON_SSE_CP_GPJCTPZ_GPLB_LRFP_FH_L",
            "COMPANY_CODE": code,
            "IS_STAR": is_star,         # ← board-aware
            "CONDITION_ZBA": "" if star else "1",
            "CONDITION_ZBB": "",
        }
    }

    # ── 18 利润分配_送股 ────────────────────────────────────
    cat["18_利润分配_送股"] = {
        "url": QUERY_URL,
        "paginated": True,
        "result_key": "result",
        "params": {
            "jsonCallBack": "callback",
            "isPagination": "true",
            "pageHelp.pageSize": str(PAGE_SIZE),
            "pageHelp.pageNo": "1",
            "pageHelp.beginPage": "1",
            "pageHelp.cacheSize": "1",
            "pageHelp.endPage": "1",
            "sqlId": "COMMON_SSE_CP_GPJCTPZ_GPLB_LRFP_SG_L",
            "COMPANY_CODE": code,
            "IS_STAR": is_star,
        }
    }

    # ── 19 利润分配_分红B (MAIN only) ───────────────────────
    if not star:
        cat["19_利润分配_分红B"] = {
            "url": QUERY_URL,
            "paginated": True,
            "result_key": "result",
            "params": {
                "jsonCallBack": "callback",
                "isPagination": "true",
                "pageHelp.pageSize": str(PAGE_SIZE),
                "pageHelp.pageNo": "1",
                "pageHelp.beginPage": "1",
                "pageHelp.cacheSize": "1",
                "pageHelp.endPage": "1",
                "sqlId": "COMMON_SSE_CP_GPJCTPZ_GPLB_LRFP_FH_L",
                "COMPANY_CODE": code,
                "IS_STAR": "0",
                "CONDITION_ZBA": "",
                "CONDITION_ZBB": "1",
            }
        }

    # ── 20 公司公告 ─────────────────────────────────────────
    cat["20_公司公告"] = {
        "url": ANNOUNCE_URL,
        "paginated": True,
        "result_key": "result",
        "params": {
            "jsonCallBack": "callback",
            "isPagination": "true",
            "pageHelp.pageSize": str(PAGE_SIZE),
            "pageHelp.cacheSize": "1",
            "pageHelp.pageNo": "1",
            "pageHelp.beginPage": "1",
            "pageHelp.endPage": "1",
            "SECURITY_CODE": code,
            "START_DATE": "",
            "END_DATE": "",
            "TITLE": "",
            "BULLETIN_TYPE": "",
        }
    }

    # ── 21 监管措施 ─────────────────────────────────────────
    cat["21_监管措施"] = {
        "url": SOA_QUERY_URL,
        "paginated": True,
        "result_key": "result",
        "params": {
            "jsonCallBack": "callback",
            "isPagination": "true",
            "pageHelp.pageSize": str(PAGE_SIZE),
            "pageHelp.pageNo": "1",
            "pageHelp.beginPage": "1",
            "pageHelp.cacheSize": "1",
            "pageHelp.endPage": "5",
            "sqlId": "BS_KCB_GGLL_NEW",
            "siteId": "28",
            "channelId": "10007,10008,10009,10010",
            "order": "createTime|desc,stockcode|asc",
            "stockcode": code,
            "extGGLX": "", "extGGDL": "", "extWTFL": "",
            "extTeacher": "", "type": "",
            "createTime": "", "createTimeEnd": "",
        }
    }

    # ── 22 监管问询 ─────────────────────────────────────────
    cat["22_监管问询"] = {
        "url": SOA_QUERY_URL,
        "paginated": True,
        "result_key": "result",
        "params": {
            "jsonCallBack": "callback",
            "isPagination": "true",
            "pageHelp.pageSize": str(PAGE_SIZE),
            "pageHelp.pageNo": "1",
            "pageHelp.beginPage": "1",
            "pageHelp.cacheSize": "1",
            "pageHelp.endPage": "5",
            "sqlId": "BS_KCB_GGLL_NEW",
            "siteId": "28",
            "channelId": "10743,10744,10012",
            "order": "createTime|desc,stockcode|asc",
            "stockcode": code,
            "extGGLX": "", "extGGDL": "", "extWTFL": "",
            "extTeacher": "", "type": "",
            "createTime": "", "createTimeEnd": "",
        }
    }

    # ── 23 分时行情 ─────────────────────────────────────────
    cat["23_分时行情"] = {
        "url": f"{HQ_LINE_URL}/{code}",
        "paginated": False,
        "params": {
            "callback": "callback",
            "select": "time,price,volume,avg_price,amount,highest,lowest",
        }
    }

    return cat


# ╔══════════════════════════════════════════════════════════════╗
# ║  STOCK LIST FETCHER (for --list-all mode)                   ║
# ╚══════════════════════════════════════════════════════════════╝

def fetch_all_stock_codes() -> list:
    """
    Fetch all SSE stock codes (A + KCB).
    Returns sorted list of 6-digit code strings.
    """
    codes = []
    for stock_type in ["1", "8"]:   # 1=A股, 8=科创板
        label = "主板A" if stock_type == "1" else "科创板"
        print(f"  📋 Fetching {label} stock list...")
        page_no = 1
        while True:
            LIMITER.wait()
            params = {
                "jsonCallBack": "callback",
                "isPagination": "true",
                "pageHelp.pageSize": "500",
                "pageHelp.pageNo": str(page_no),
                "pageHelp.beginPage": str(page_no),
                "pageHelp.endPage": str(page_no),
                "pageHelp.cacheSize": "1",
                "sqlId": "COMMON_SSE_CP_GPJCTPZ_GPLB_GP_L",
                "STOCK_TYPE": stock_type,
                "COMPANY_STATUS": "2,4,5,7,8",
                "type": "inParams",
                "_": str(int(time.time() * 1000)),
            }
            try:
                resp = SESSION.get(SSE_QUERY_URL, params=params, timeout=15)
                data = parse_jsonp(resp.text)
                rows = extract_rows(data)
                if not rows:
                    break
                for r in rows:
                    c = r.get("A_STOCK_CODE", r.get("B_STOCK_CODE", ""))
                    if c and c != "-":
                        codes.append(str(c).strip())
                total_pages = get_total_pages(data)
                print(f"    page {page_no}/{total_pages}, +{len(rows)} codes")
                if page_no >= total_pages:
                    break
                page_no += 1
            except Exception as e:
                print(f"    ✗ Error on page {page_no}: {e}")
                break

    codes = sorted(set(codes))
    print(f"  ✅ Total: {len(codes)} unique stock codes")
    return codes


# ╔══════════════════════════════════════════════════════════════╗
# ║  FETCH ENGINE                                               ║
# ╚══════════════════════════════════════════════════════════════╝

def parse_jsonp(text):
    try:
        start = text.index("(") + 1
        end = text.rindex(")")
        return json.loads(text[start:end])
    except (ValueError, json.JSONDecodeError):
        return {"_raw": text[:500]}


def extract_rows(data, result_key="result"):
    if not isinstance(data, dict):
        return []
    # direct result array
    if result_key in data and isinstance(data[result_key], list):
        return data[result_key]
    # nested in pageHelp.data
    ph = data.get("pageHelp", {})
    if isinstance(ph, dict) and isinstance(ph.get("data"), list):
        return ph["data"]
    # top-level data
    if isinstance(data.get("data"), list):
        return data["data"]
    return []


def get_total_pages(data):
    if not isinstance(data, dict):
        return 1
    ph = data.get("pageHelp", {})
    if isinstance(ph, dict):
        try:
            return max(1, int(ph.get("pageCount", 1)))
        except (ValueError, TypeError):
            return 1
    return 1


def get_total_rows(data):
    if not isinstance(data, dict):
        return 0
    ph = data.get("pageHelp", {})
    if isinstance(ph, dict):
        try:
            return int(ph.get("total", 0))
        except (ValueError, TypeError):
            return 0
    return 0


def fetch_single(url, params):
    LIMITER.wait()
    p = {**params, "_": str(int(time.time() * 1000))}
    sess = get_session()
    resp = sess.get(url, params=p, timeout=15)
    resp.raise_for_status()
    return parse_jsonp(resp.text)


def fetch_paginated(url, params, result_key="result", target_rows=TARGET_ROWS):
    all_rows = []
    page_no = 1
    total_pages = None

    while True:
        pp = {**params}
        pp["pageHelp.pageNo"] = str(page_no)
        pp["pageHelp.beginPage"] = str(page_no)
        pp["pageHelp.endPage"] = str(page_no)

        data = fetch_single(url, pp)

        if isinstance(data, dict) and data.get("success") == "false":
            break

        rows = extract_rows(data, result_key)

        if page_no == 1:
            total_pages = get_total_pages(data)

        if not rows:
            break
        all_rows.extend(rows)

        if len(all_rows) >= target_rows:
            break
        if total_pages and page_no >= total_pages:
            break
        page_no += 1

    return all_rows, {
        "pages_fetched": page_no,
        "total_pages": total_pages,
        "rows_collected": len(all_rows),
    }


def fetch_endpoint(name, api):
    """Fetch a single endpoint. Returns result dict."""
    try:
        if api.get("paginated"):
            rk = api.get("result_key", "result")
            rows, meta = fetch_paginated(api["url"], api["params"], rk, TARGET_ROWS)
            return {"endpoint": name, "meta": meta, "data": rows}
        else:
            return fetch_single(api["url"], api["params"])
    except Exception as e:
        return {"_exception": str(e), "endpoint": name}


# ╔══════════════════════════════════════════════════════════════╗
# ║  SAVE LOGIC — bilingual                                     ║
# ╚══════════════════════════════════════════════════════════════╝

def save_json(data, path):
    os.makedirs(os.path.dirname(path), exist_ok=True)
    with open(path, "w", encoding="utf-8") as f:
        json.dump(data, f, ensure_ascii=False, indent=2)


def save_bilingual(data, folder, cn_name):
    """Save as both Chinese and English named files."""
    en_name = EN_NAMES.get(cn_name, cn_name)
    save_json(data, os.path.join(folder, f"{cn_name}_cn.json"))
    save_json(data, os.path.join(folder, f"{en_name}_en.json"))


# ╔══════════════════════════════════════════════════════════════╗
# ║  RZRQ FILTER HELPER                                        ║
# ╚══════════════════════════════════════════════════════════════╝

RZRQ_CODE_FIELDS = ("stockCode", "SEC_CODE", "secCode", "SECURITY_CODE")

def filter_rzrq(rzrq_data, code):
    rows = rzrq_data.get("data", [])
    matched = [
        r for r in rows
        if any(str(r.get(f, "")).strip() == code for f in RZRQ_CODE_FIELDS)
    ]
    return {
        "endpoint": "05_融资融券_汇总",
        "ticker": code,
        "rows_matched": len(matched),
        "data": matched,
    }


# ╔══════════════════════════════════════════════════════════════╗
# ║  TICKER PROCESSOR (runs in thread)                          ║
# ╚══════════════════════════════════════════════════════════════╝

def process_ticker(code, rzrq_cache=None):
    """Process all endpoints for one ticker. Thread-safe."""
    board = detect_board(code)
    ticker_dir = os.path.join(DATE_DIR, code)
    catalog = build_ticker_catalog(code)
    results = {}
    ok = 0
    fail = 0

    print(f"\n  ┌─ {code} ({board}) ─ {len(catalog)} endpoints")

    for name, api in catalog.items():
        result = fetch_endpoint(name, api)
        results[name] = result
        save_bilingual(result, ticker_dir, name)

        # quick status
        is_err = isinstance(result, dict) and ("_exception" in result or result.get("success") == "false")
        if is_err:
            fail += 1
            print(f"  │  ✗ {name}")
        else:
            ok += 1
            n = len(result.get("data", [])) if "data" in result else len(extract_rows(result))
            tag = f" [{n}r]" if n else ""
            print(f"  │  ✓ {name}{tag}")

    # attach filtered RZRQ from cache (no extra HTTP)
    if rzrq_cache and rzrq_cache.get("data"):
        filtered = filter_rzrq(rzrq_cache, code)
        results["05_融资融券_汇总"] = filtered
        save_bilingual(filtered, ticker_dir, "05_融资融券_汇总")
        n = filtered["rows_matched"]
        print(f"  │  ✓ 05_融资融券_汇总 [{n}r cache]")

    # combined file
    save_bilingual(results, ticker_dir, "_combined")

    print(f"  └─ {code} done: ✓{ok} ✗{fail}")
    return code, results


# ╔══════════════════════════════════════════════════════════════╗
# ║  MAIN                                                       ║
# ╚══════════════════════════════════════════════════════════════╝

def main():
    tickers = list(TICKERS)

    # --list-all mode: fetch all SSE codes
    # if "--list-all" in sys.argv:
    if True:
        print("=" * 60)
        print("FETCHING ALL SSE STOCK CODES")
        print("=" * 60)
        tickers = fetch_all_stock_codes()
        # save the code list
        os.makedirs(MARKET_DIR, exist_ok=True)
        save_json({"date": DATE_TAG, "count": len(tickers), "codes": tickers},
                  os.path.join(MARKET_DIR, "stock_list.json"))
        print(f"  Saved {len(tickers)} codes to {MARKET_DIR}/stock_list.json")

    print(f"\n{'=' * 60}")
    print(f"SSE FETCHER v2")
    print(f"  Date:     {DATE_TAG}")
    print(f"  Tickers:  {len(tickers)}")
    print(f"  Batch:    {BATCH_SIZE} concurrent")
    print(f"  Rate:     {MIN_INTERVAL}s min interval")
    print(f"  Output:   {DATE_DIR}/")
    print(f"{'=' * 60}")

    # ── Phase 1: Market-wide ─────────────────────────────────
    print(f"\n{'─' * 50}")
    print("PHASE 1: Market-wide endpoints")
    print(f"{'─' * 50}")

    os.makedirs(MARKET_DIR, exist_ok=True)
    market_catalog = build_market_catalog()
    market_results = {}

    for name, api in market_catalog.items():
        result = fetch_endpoint(name, api)
        market_results[name] = result
        save_bilingual(result, MARKET_DIR, name)
        n = len(result.get("data", []))
        print(f"  ✓ {name} [{n} rows]")

    rzrq_cache = market_results.get("RZRQ_汇总", {})

    # ── Phase 2: Per-ticker (batched concurrent) ─────────────
    print(f"\n{'─' * 50}")
    print(f"PHASE 2: {len(tickers)} tickers in batches of {BATCH_SIZE}")
    print(f"{'─' * 50}")

    all_results = {}
    total_batches = (len(tickers) + BATCH_SIZE - 1) // BATCH_SIZE

    for batch_idx in range(0, len(tickers), BATCH_SIZE):
        batch = tickers[batch_idx : batch_idx + BATCH_SIZE]
        batch_num = batch_idx // BATCH_SIZE + 1

        print(f"\n{'━' * 50}")
        print(f"BATCH {batch_num}/{total_batches}: {batch}")
        print(f"{'━' * 50}")

        with ThreadPoolExecutor(max_workers=len(batch)) as executor:
            futures = {
                executor.submit(process_ticker, code, rzrq_cache): code
                for code in batch
            }
            for future in as_completed(futures):
                code = futures[future]
                try:
                    code, results = future.result()
                    all_results[code] = results
                except Exception as e:
                    print(f"  ✗✗ {code} FAILED: {e}")
                    all_results[code] = {"_exception": str(e)}

        # cooldown between batches
        remaining = len(tickers) - (batch_idx + len(batch))
        if remaining > 0:
            print(f"\n  ⏳ {BATCH_COOLDOWN}s cooldown... ({remaining} tickers left)")
            time.sleep(BATCH_COOLDOWN)

    # ── Summary ──────────────────────────────────────────────
    print(f"\n\n{'=' * 60}")
    print("SUMMARY")
    print(f"{'=' * 60}")
    print(f"  Total HTTP requests: {LIMITER.total_requests}")
    print(f"  Output directory:    {DATE_DIR}/")

    for code, results in all_results.items():
        if isinstance(results, dict) and "_exception" in results:
            print(f"  [{code}] ✗ FAILED")
            continue
        ok = sum(1 for d in results.values()
                 if isinstance(d, dict)
                 and "_exception" not in d
                 and d.get("success") != "false")
        total = len(results)
        print(f"  [{code}] ✓ {ok}/{total} endpoints")

    # master index
    master = {
        "fetch_date": DATE_TAG,
        "fetch_time": TIMESTAMP,
        "tickers": list(all_results.keys()),
        "config": {
            "batch_size": BATCH_SIZE,
            "min_interval": MIN_INTERVAL,
            "target_rows": TARGET_ROWS,
        }
    }
    save_json(master, os.path.join(DATE_DIR, "_index.json"))
    print(f"\n  📁 Index: {DATE_DIR}/_index.json")
    print(f"  ✅ Done!")


if __name__ == "__main__":
    main()