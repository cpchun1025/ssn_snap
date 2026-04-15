import requests
import json
import os
import time
from datetime import datetime

# ============================================================
# Configuration — 喺呢度加你想 track 嘅 ticker
# ============================================================
TICKERS = [
    "688568",  # 中科星图
    "600519",  # 贵州茅台
    "688981",  # 中芯国际
    # 加幾多隻都得...
]

OUTPUT_DIR = "sse_data"
TODAY = datetime.now().strftime("%Y%m%d")

SESSION = requests.Session()
SESSION.headers.update({
    "User-Agent": "Mozilla/5.0 (Windows NT 10.0; Win64; x64) AppleWebKit/537.36 "
                  "(KHTML, like Gecko) Chrome/131.0.0.0 Safari/537.36",
    "Referer": "https://www.sse.com.cn/",
    "Accept": "*/*",
    "Accept-Language": "zh-CN,zh;q=0.9,en;q=0.8",
})


# ============================================================
# 動態生成 API catalog — 每隻 ticker 一份
# ============================================================
def build_api_catalog(code: str) -> dict:
    """Generate the full API catalog for a given stock code."""
    return {
        "01_公司概况": {
            "url": "https://query.sse.com.cn/commonQuery.do",
            "params": {
                "jsonCallBack": "callback",
                "isPagination": "false",
                "sqlId": "COMMON_SSE_CP_GPJCTPZ_GPLB_GPGK_GSGK_C",
                "COMPANY_CODE": code,
            }
        },
        "02_证券类型": {
            "url": "https://query.sse.com.cn/commonQuery.do",
            "params": {
                "jsonCallBack": "callback",
                "isPagination": "false",
                "sqlId": "COMMON_SSE_ZQLX_C",
                "SEC_CODE": code,
            }
        },
        "03_实时行情快照": {
            "url": f"https://yunhq.sse.com.cn:32042/v1/sh1/snap/{code}",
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
            "params": {
                "jsonCallBack": "callback",
                "sqlId": "COMMON_SSE_CP_GPJCTPZ_GPLB_CJGK_MRGK_C",
                "SEC_CODE": code,
            }
        },
        "05_融资融券_汇总": {
            "url": "https://query.sse.com.cn/commonSoaQuery.do",
            "params": {
                "jsonCallBack": "callback",
                "isPagination": "true",
                "sqlId": "RZRQ_HZ_INFO",
                "pageHelp.pageSize": "100",
            }
        },
        "06_融资融券_明细": {
            "url": "https://query.sse.com.cn/commonSoaQuery.do",
            "params": {
                "jsonCallBack": "callback",
                "isPagination": "true",
                "pageHelp.pageSize": "5",
                "pageHelp.pageCount": "50",
                "pageHelp.pageNo": "1",
                "pageHelp.beginPage": "1",
                "pageHelp.cacheSize": "1",
                "pageHelp.endPage": "1",
                "sqlId": "RZRQ_MX_INFO",
                "beginDate": TODAY,
                "endDate": TODAY,
                "preStockCode": code,
            }
        },
        "07_大宗交易": {
            "url": "https://query.sse.com.cn/commonQuery.do",
            "params": {
                "jsonCallBack": "callback",
                "isPagination": "true",
                "pageHelp.pageSize": "5",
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
            "params": {
                "jsonCallBack": "callback",
                "isPagination": "true",
                "pageHelp.pageSize": "5",
                "pageHelp.pageCount": "5",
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
            "params": {
                "jsonCallBack": "callback",
                "isPagination": "false",
                "sqlId": "COMMON_SSE_CP_GPJCTPZ_GPLB_GPGK_GBJG_C",
                "COMPANY_CODE": code,
            }
        },
        "10_前十大股东": {
            "url": "https://query.sse.com.cn/commonSoaQuery.do",
            "params": {
                "jsonCallBack": "callback",
                "isPagination": "false",
                "sqlId": "COMMON_SSE_PL_XBRL_TOP10SHAREHOLDERS",
                "stockId": code,
            }
        },
        "11_筹资情况_增发首发": {
            "url": "https://query.sse.com.cn/commonQuery.do",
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
            "params": {
                "jsonCallBack": "callback",
                "isPagination": "true",
                "pageHelp.pageSize": "5",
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
            "params": {
                "jsonCallBack": "callback",
                "isPagination": "true",
                "pageHelp.pageSize": "5",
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
            "params": {
                "jsonCallBack": "callback",
                "isPagination": "true",
                "sqlId": "COMMON_SSE_SJ_GPSJ_SRBX_L",
                "COMPANY_CODE": code,
            }
        },
        "16_公司公告": {
            "url": "https://query.sse.com.cn/security/stock/queryCompanyBulletinNew.do",
            "params": {
                "jsonCallBack": "callback",
                "isPagination": "true",
                "pageHelp.pageSize": "10",
                "pageHelp.cacheSize": "1",
                "pageHelp.pageNo": "1",
                "pageHelp.beginPage": "1",
                "pageHelp.endPage": "1",
                "SECURITY_CODE": code,
            }
        },
        "17_相关公告_监管": {
            "url": "https://query.sse.com.cn/commonSoaQuery.do",
            "params": {
                "jsonCallBack": "callback",
                "isPagination": "true",
                "pageHelp.pageSize": "5",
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
            "params": {
                "jsonCallBack": "callback",
                "isPagination": "true",
                "pageHelp.pageSize": "5",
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
            "params": {
                "callback": "callback",
                "select": "time,price,volume,avg_price,amount,highest,lowest",
            }
        },
    }


def parse_jsonp(text):
    try:
        start = text.index("(") + 1
        end = text.rindex(")")
        return json.loads(text[start:end])
    except (ValueError, json.JSONDecodeError):
        return {"_raw": text}


def fetch_ticker(code: str):
    """Fetch all endpoints for a single ticker."""
    ticker_dir = os.path.join(OUTPUT_DIR, code)
    os.makedirs(ticker_dir, exist_ok=True)

    catalog = build_api_catalog(code)
    timestamp = datetime.now().strftime("%Y%m%d_%H%M%S")
    results = {}

    print(f"\n{'#'*60}")
    print(f"# TICKER: {code}")
    print(f"{'#'*60}")

    for name, api in catalog.items():
        print(f"\n  {'='*50}")
        print(f"  Fetching: {name}")
        print(f"    URL: {api['url']}")
        print(f"    sqlId: {api['params'].get('sqlId', 'N/A')}")

        try:
            params = {**api["params"], "_": str(int(time.time() * 1000))}
            resp = SESSION.get(api["url"], params=params, timeout=15)
            print(f"    Status: {resp.status_code}")

            if resp.status_code == 200:
                data = parse_jsonp(resp.text)

                if isinstance(data, dict):
                    if data.get("success") == "false" or data.get("error"):
                        print(f"    ⚠ API Error: {data.get('error', data.get('errorMsg', 'Unknown'))}")
                    else:
                        result = data.get("result", data.get("data", []))
                        if isinstance(result, list):
                            print(f"    ✓ Got {len(result)} records")
                        else:
                            print(f"    ✓ Got data")

                results[name] = data

                file_path = os.path.join(ticker_dir, f"{name}.json")
                with open(file_path, "w", encoding="utf-8") as f:
                    json.dump(data, f, ensure_ascii=False, indent=2)
                print(f"    Saved: {file_path}")
            else:
                print(f"    ✗ HTTP Error: {resp.status_code}")
                results[name] = {"_error": resp.status_code, "_body": resp.text[:500]}

        except Exception as e:
            print(f"    ✗ Exception: {e}")
            results[name] = {"_exception": str(e)}

        time.sleep(0.5)

    # Save combined per-ticker file
    combined_path = os.path.join(ticker_dir, f"_all_{code}_{timestamp}.json")
    with open(combined_path, "w", encoding="utf-8") as f:
        json.dump(results, f, ensure_ascii=False, indent=2)

    return results


def main():
    all_results = {}
    timestamp = datetime.now().strftime("%Y%m%d_%H%M%S")

    for i, code in enumerate(TICKERS):
        print(f"\n\n{'*'*60}")
        print(f"* Processing ticker {i+1}/{len(TICKERS)}: {code}")
        print(f"{'*'*60}")

        all_results[code] = fetch_ticker(code)

        # 每隻 ticker 之間停一停，禮貌啲
        if i < len(TICKERS) - 1:
            print(f"\n  ⏳ Waiting 2s before next ticker...")
            time.sleep(2)

    # ============================================================
    # Summary
    # ============================================================
    print(f"\n\n{'='*60}")
    print("SUMMARY")
    print(f"{'='*60}")

    for code, results in all_results.items():
        ok = sum(1 for d in results.values()
                 if isinstance(d, dict) and "_error" not in d
                 and "_exception" not in d and d.get("success") != "false")
        fail = len(results) - ok
        print(f"\n  [{code}]  ✓ {ok} OK  /  ✗ {fail} Failed")
        for name, data in results.items():
            if isinstance(data, dict) and ("_error" in data or "_exception" in data):
                status = "✗ FAILED"
            elif isinstance(data, dict) and data.get("success") == "false":
                status = "⚠ API ERROR"
            else:
                status = "✓ OK"
            print(f"    {status}  {name}")

    # Save master combined file
    os.makedirs(OUTPUT_DIR, exist_ok=True)
    master_path = os.path.join(OUTPUT_DIR, f"_master_{timestamp}.json")
    with open(master_path, "w", encoding="utf-8") as f:
        json.dump(all_results, f, ensure_ascii=False, indent=2)
    print(f"\n  Master file: {master_path}")


if __name__ == "__main__":
    main()