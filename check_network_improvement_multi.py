import requests
import json
import os
import time
from datetime import datetime, timedelta

# ============================================================
# Configuration
# ============================================================
TICKERS = [
    "688568",  # 中科星图
    "600519",  # 贵州茅台
]

OUTPUT_DIR = "sse_data"
TODAY = datetime.now().strftime("%Y%m%d")
ONE_YEAR_AGO = (datetime.now() - timedelta(days=365)).strftime("%Y%m%d")

TARGET_ROWS = 50
PAGE_SIZE = 50

SESSION = requests.Session()
SESSION.headers.update({
    "User-Agent": "Mozilla/5.0 (Windows NT 10.0; Win64; x64) AppleWebKit/537.36 "
                  "(KHTML, like Gecko) Chrome/131.0.0.0 Safari/537.36",
    "Referer": "https://www.sse.com.cn/",
    "Accept": "*/*",
    "Accept-Language": "zh-CN,zh;q=0.9,en;q=0.8",
})


# ============================================================
# Market-wide endpoints — 全日跑一次就夠
# ============================================================
def build_market_catalog() -> dict:
    """Endpoints that are NOT per-ticker. Fetch once, filter later."""
    return {
        "RZRQ_汇总": {
            "url": "https://query.sse.com.cn/commonSoaQuery.do",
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
        # 你日後有其他 market-wide endpoint 加喺呢度
        # 例如：全市場大宗交易匯總、ETF 期權合約公告 etc.
    }


# ============================================================
# Per-ticker endpoints
# ============================================================
def build_ticker_catalog(code: str) -> dict:
    """Endpoints that need a stock code."""
    return {
        "01_公司概况": {
            "url": "https://query.sse.com.cn/commonQuery.do",
            "paginated": False,
            "params": {
                "jsonCallBack": "callback",
                "isPagination": "false",
                "sqlId": "COMMON_SSE_CP_GPJCTPZ_GPLB_GPGK_GSGK_C",
                "COMPANY_CODE": code,
            }
        },
        "02_证券类型": {
            "url": "https://query.sse.com.cn/commonQuery.do",
            "paginated": False,
            "params": {
                "jsonCallBack": "callback",
                "isPagination": "false",
                "sqlId": "COMMON_SSE_ZQLX_C",
                "SEC_CODE": code,
            }
        },
        "03_实时行情快照": {
            "url": f"https://yunhq.sse.com.cn:32042/v1/sh1/snap/{code}",
            "paginated": False,
            "params": {
                "callback": "callback",
                "select": "name,last,chg_rate,change,amount,volume,open,prev_close,"
                          "ask,bid,high,low,tradephase,turnover_ratio,totalValue,"
                          "amp_rate,circulating,up_limit,down_limit,fp_volume,"
                          "fp_amount,cpxxprodusta,cpxxlmttype,fp_phase",
            }
        },
        "04_成交概况_每日": {
            "url": "https://query.sse.com.cn/commonQuery.do",
            "paginated": True,
            "result_key": "result",
            "params": {
                "jsonCallBack": "callback",
                "isPagination": "true",
                "pageHelp.pageSize": str(PAGE_SIZE),
                "pageHelp.pageNo": "1",
                "pageHelp.beginPage": "1",
                "pageHelp.endPage": "1",
                "pageHelp.cacheSize": "1",
                "sqlId": "COMMON_SSE_CP_GPJCTPZ_GPLB_CJGK_MRGK_C",
                "SEC_CODE": code,
            }
        },
        "06_融资融券_明细": {
            "url": "https://query.sse.com.cn/commonSoaQuery.do",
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
                "pageHelp.endPage": "1",
                "sqlId": "RZRQ_MX_INFO",
                "beginDate": ONE_YEAR_AGO,
                "endDate": TODAY,
                "preStockCode": code,
            }
        },
        "07_大宗交易": {
            "url": "https://query.sse.com.cn/commonQuery.do",
            "paginated": True,
            "result_key": "result",
            "params": {
                "jsonCallBack": "callback",
                "isPagination": "true",
                "pageHelp.pageSize": str(PAGE_SIZE),
                "pageHelp.pageNo": "1",
                "pageHelp.beginPage": "1",
                "pageHelp.endPage": "1",
                "pageHelp.cacheSize": "1",
                "sqlId": "COMMON_SSE_XXPL_JYXXPL_DZJYXX_L_1",
                "stockId": code,
            }
        },
        "08_交易信息公开": {
            "url": "https://query.sse.com.cn/commonQuery.do",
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
                "pageHelp.endPage": "1",
                "sqlId": "COMMON_SSE_PL_JYXXPL_KCBJYGKXX_GGCX_L",
                "secCode": code,
            }
        },
        "09_股本结构": {
            "url": "https://query.sse.com.cn/commonQuery.do",
            "paginated": False,
            "params": {
                "jsonCallBack": "callback",
                "isPagination": "false",
                "sqlId": "COMMON_SSE_CP_GPJCTPZ_GPLB_GPGK_GBJG_C",
                "COMPANY_CODE": code,
            }
        },
        "10_前十大股东": {
            "url": "https://query.sse.com.cn/commonSoaQuery.do",
            "paginated": False,
            "params": {
                "jsonCallBack": "callback",
                "isPagination": "false",
                "sqlId": "COMMON_SSE_PL_XBRL_TOP10SHAREHOLDERS",
                "stockId": code,
            }
        },
        "11_筹资情况_增发首发": {
            "url": "https://query.sse.com.cn/commonQuery.do",
            "paginated": False,
            "params": {
                "jsonCallBack": "callback",
                "isPagination": "false",
                "ISS_FLAG": "1,2",
                "sqlId": "COMMON_SSE_CP_GPJCTPZ_GPLB_CZQK_AGKCBZFSF_S",
                "COMPANY_CODE": code,
                "LIST_BOARD": "2",
                "type": "inParams",
            }
        },
        "12_筹资情况_配股": {
            "url": "https://query.sse.com.cn/commonQuery.do",
            "paginated": False,
            "params": {
                "jsonCallBack": "callback",
                "isPagination": "false",
                "sqlId": "COMMON_SSE_CP_GPJCTPZ_GPLB_CZQK_AGKCBPG_S",
                "COMPANY_CODE": code,
                "LIST_BOARD": "2",
            }
        },
        "13_利润分配_分红": {
            "url": "https://query.sse.com.cn/commonQuery.do",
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
                "IS_STAR": "1",
                "CONDITION_ZBA": "1",
                "COMPANY_CODE": code,
            }
        },
        "14_利润分配_送股": {
            "url": "https://query.sse.com.cn/commonQuery.do",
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
                "IS_STAR": "1",
            }
        },
        "15_公司日历": {
            "url": "https://query.sse.com.cn/commonQuery.do",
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
            }
        },
        "16_公司公告": {
            "url": "https://query.sse.com.cn/security/stock/queryCompanyBulletinNew.do",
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
            }
        },
        "17_相关公告_监管": {
            "url": "https://query.sse.com.cn/commonSoaQuery.do",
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
                "siteId": "28",
                "sqlId": "BS_KCB_GGLL_NEW",
                "channelId": "10743,10744,10012",
                "order": "createTime|desc,stockcode|asc",
                "stockcode": code,
            }
        },
        "18_相关公告_公司信息": {
            "url": "https://query.sse.com.cn/commonSoaQuery.do",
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
                "siteId": "28",
                "sqlId": "BS_KCB_GGLL_NEW",
                "channelId": "10007,10008,10009,10010",
                "order": "createTime|desc,stockcode|asc",
                "stockcode": code,
            }
        },
        "19_分时行情": {
            "url": f"https://yunhq.sse.com.cn:32042/v1/sh1/line/{code}",
            "paginated": False,
            "params": {
                "callback": "callback",
                "select": "time,price,volume,avg_price,amount,highest,lowest",
            }
        },
    }


# ============================================================
# Helpers
# ============================================================
def parse_jsonp(text):
    try:
        start = text.index("(") + 1
        end = text.rindex(")")
        return json.loads(text[start:end])
    except (ValueError, json.JSONDecodeError):
        return {"_raw": text}


def extract_rows(data, result_key="result"):
    if not isinstance(data, dict):
        return []
    if result_key in data and isinstance(data[result_key], list):
        return data[result_key]
    page_help = data.get("pageHelp", {})
    if isinstance(page_help, dict) and isinstance(page_help.get("data"), list):
        return page_help["data"]
    if isinstance(data.get("data"), list):
        return data["data"]
    return []


def get_total_pages(data):
    if not isinstance(data, dict):
        return 1
    ph = data.get("pageHelp", {})
    if isinstance(ph, dict):
        try:
            return int(ph.get("pageCount", 1))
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
    p = {**params, "_": str(int(time.time() * 1000))}
    resp = SESSION.get(url, params=p, timeout=15)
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

        print(f"      📄 Page {page_no}"
              + (f"/{total_pages}" if total_pages else "")
              + f"  (got {len(all_rows)} so far)")

        data = fetch_single(url, pp)

        if isinstance(data, dict) and (data.get("success") == "false" or data.get("error")):
            print(f"      ⚠ API Error: {data.get('error', data.get('errorMsg', '?'))}")
            break

        rows = extract_rows(data, result_key)

        if page_no == 1:
            total_pages = get_total_pages(data)
            total_avail = get_total_rows(data)
            if total_avail:
                print(f"      📊 {total_avail} rows available, {total_pages} pages")

        if not rows:
            break

        all_rows.extend(rows)
        print(f"      ✓ +{len(rows)} rows")

        if len(all_rows) >= target_rows:
            break
        if total_pages and page_no >= total_pages:
            break

        page_no += 1
        time.sleep(0.3)

    meta = {
        "pages_fetched": page_no,
        "total_pages_available": total_pages,
        "rows_collected": len(all_rows),
    }
    return all_rows, meta


def save_json(data, path):
    os.makedirs(os.path.dirname(path), exist_ok=True)
    with open(path, "w", encoding="utf-8") as f:
        json.dump(data, f, ensure_ascii=False, indent=2)


def fetch_endpoint(name, api):
    """Fetch a single endpoint (paginated or not). Returns result dict."""
    print(f"\n    {'─' * 45}")
    print(f"    {name}")
    print(f"      url:   {api['url']}")
    print(f"      sqlId: {api['params'].get('sqlId', 'N/A')}")

    try:
        if api.get("paginated"):
            rk = api.get("result_key", "result")
            rows, meta = fetch_paginated(api["url"], api["params"], rk, TARGET_ROWS)
            result = {"endpoint": name, "pagination_meta": meta, "data": rows}
            print(f"      📦 {len(rows)} rows collected")
        else:
            result = fetch_single(api["url"], api["params"])
            if isinstance(result, dict) and (result.get("success") == "false" or result.get("error")):
                print(f"      ⚠ API Error: {result.get('error', result.get('errorMsg', '?'))}")
            else:
                rows = extract_rows(result)
                print(f"      ✓ {len(rows)} records" if rows else "      ✓ OK")
        return result

    except Exception as e:
        print(f"      ✗ {e}")
        return {"_exception": str(e)}


# ============================================================
# RZRQ 汇总 filter helper
# ============================================================

# SSE RZRQ_HZ_INFO 嘅 row 通常有 "stockCode" 或 "SEC_CODE" field
# 實際 field name 要睇 response，呢度列幾個常見嘅
RZRQ_CODE_FIELDS = ("stockCode", "SEC_CODE", "secCode", "SECURITY_CODE", "sec_code")


def filter_rzrq_for_ticker(rzrq_data: dict, code: str) -> dict:
    """從 market-wide RZRQ 汇总 data 入面 filter 出某隻 ticker。"""
    rows = rzrq_data.get("data", [])
    if not rows:
        return {"data": [], "note": "no market data to filter"}

    filtered = []
    for row in rows:
        for field in RZRQ_CODE_FIELDS:
            val = row.get(field, "")
            if str(val).strip() == str(code).strip():
                filtered.append(row)
                break

    return {
        "endpoint": "RZRQ_汇总_filtered",
        "ticker": code,
        "rows_matched": len(filtered),
        "data": filtered,
    }


# ============================================================
# Main
# ============================================================
def main():
    timestamp = datetime.now().strftime("%Y%m%d_%H%M%S")
    market_dir = os.path.join(OUTPUT_DIR, "_market")
    os.makedirs(market_dir, exist_ok=True)

    # ── Phase 1: Market-wide endpoints (run once) ────────────
    print(f"\n{'#' * 60}")
    print(f"# PHASE 1: Market-wide endpoints (one-off)")
    print(f"{'#' * 60}")

    market_catalog = build_market_catalog()
    market_results = {}

    for name, api in market_catalog.items():
        result = fetch_endpoint(name, api)
        market_results[name] = result
        save_json(result, os.path.join(market_dir, f"{name}.json"))
        time.sleep(0.5)

    # cache RZRQ 汇总 for per-ticker filtering
    rzrq_hz = market_results.get("RZRQ_汇总", {})
    rzrq_row_count = len(rzrq_hz.get("data", []))
    print(f"\n  💾 RZRQ 汇总 cached: {rzrq_row_count} rows (will filter per ticker)")

    # ── Phase 2: Per-ticker endpoints ────────────────────────
    all_ticker_results = {}

    for i, code in enumerate(TICKERS):
        print(f"\n\n{'#' * 60}")
        print(f"# PHASE 2: Ticker {i + 1}/{len(TICKERS)}: {code}")
        print(f"{'#' * 60}")

        ticker_dir = os.path.join(OUTPUT_DIR, code)
        ticker_catalog = build_ticker_catalog(code)
        ticker_results = {}

        for name, api in ticker_catalog.items():
            result = fetch_endpoint(name, api)
            ticker_results[name] = result
            save_json(result, os.path.join(ticker_dir, f"{name}.json"))
            time.sleep(0.5)

        # ── Attach filtered RZRQ 汇总 (no extra HTTP call) ──
        if rzrq_hz and rzrq_hz.get("data"):
            filtered = filter_rzrq_for_ticker(rzrq_hz, code)
            ticker_results["05_融资融券_汇总"] = filtered
            save_json(filtered, os.path.join(ticker_dir, "05_融资融券_汇总.json"))
            print(f"\n    ── RZRQ 汇总 (from cache): {filtered['rows_matched']} rows for {code}")
        else:
            print(f"\n    ── RZRQ 汇总: no cached data to filter")

        # Save combined
        save_json(ticker_results, os.path.join(ticker_dir, f"_all_{code}_{timestamp}.json"))
        all_ticker_results[code] = ticker_results

        if i < len(TICKERS) - 1:
            print(f"\n  ⏳ 2s cooldown...")
            time.sleep(2)

    # ── Summary ──────────────────────────────────────────────
    print(f"\n\n{'=' * 60}")
    print("SUMMARY")
    print(f"{'=' * 60}")

    # Market
    print(f"\n  [MARKET]")
    for name, data in market_results.items():
        if isinstance(data, dict) and "pagination_meta" in data:
            n = data["pagination_meta"]["rows_collected"]
            print(f"    ✓ {name}  [{n} rows]")
        elif isinstance(data, dict) and ("_error" in data or "_exception" in data):
            print(f"    ✗ {name}")
        else:
            print(f"    ✓ {name}")

    # Per ticker
    for code, results in all_ticker_results.items():
        ok = sum(1 for d in results.values()
                 if isinstance(d, dict)
                 and "_error" not in d
                 and "_exception" not in d
                 and d.get("success") != "false")
        fail = len(results) - ok
        print(f"\n  [{code}]  ✓ {ok}  /  ✗ {fail}")

        for name, data in results.items():
            if isinstance(data, dict) and ("_error" in data or "_exception" in data):
                print(f"    ✗ {name}")
            elif isinstance(data, dict) and data.get("success") == "false":
                print(f"    ⚠ {name}")
            elif isinstance(data, dict) and "pagination_meta" in data:
                n = data["pagination_meta"]["rows_collected"]
                print(f"    ✓ {name}  [{n} rows]")
            elif isinstance(data, dict) and "rows_matched" in data:
                n = data["rows_matched"]
                print(f"    ✓ {name}  [{n} rows from cache]")
            else:
                rows = extract_rows(data) if isinstance(data, dict) else []
                detail = f"  [{len(rows)} rows]" if rows else ""
                print(f"    ✓ {name}{detail}")

    # Master file
    master = {"_market": market_results, **all_ticker_results}
    master_path = os.path.join(OUTPUT_DIR, f"_master_{timestamp}.json")
    save_json(master, master_path)
    print(f"\n  📁 Master: {master_path}")


if __name__ == "__main__":
    main()