import requests
import json
import os
import time
from datetime import datetime

OUTPUT_DIR = "sse_data"
os.makedirs(OUTPUT_DIR, exist_ok=True)

SESSION = requests.Session()
SESSION.headers.update({
    "User-Agent": "Mozilla/5.0 (Windows NT 10.0; Win64; x64) AppleWebKit/537.36 "
                  "(KHTML, like Gecko) Chrome/131.0.0.0 Safari/537.36",
    "Referer": "https://www.sse.com.cn/",
    "Accept": "*/*",
    "Accept-Language": "zh-CN,zh;q=0.9,en;q=0.8",
})

COMPANY_CODE = "688568"
TODAY = datetime.now().strftime("%Y%m%d")

# ============================================================
# All discovered API endpoints mapped to their function
# ============================================================
API_CATALOG = {
    # ---- 公司概况 (Company Overview) ----
    "01_公司概况": {
        "url": "https://query.sse.com.cn/commonQuery.do",
        "params": {
            "jsonCallBack": "callback",
            "isPagination": "false",
            "sqlId": "COMMON_SSE_CP_GPJCTPZ_GPLB_GPGK_GSGK_C",
            "COMPANY_CODE": COMPANY_CODE,
        }
    },

    # ---- 证券类型 (Security Type) ----
    "02_证券类型": {
        "url": "https://query.sse.com.cn/commonQuery.do",
        "params": {
            "jsonCallBack": "callback",
            "isPagination": "false",
            "sqlId": "COMMON_SSE_ZQLX_C",
            "SEC_CODE": COMPANY_CODE,
        }
    },

    # ---- 实时行情快照 (Real-time Quote Snapshot) ----
    "03_实时行情快照": {
        "url": f"https://yunhq.sse.com.cn:32042/v1/sh1/snap/{COMPANY_CODE}",
        "params": {
            "callback": "callback",
            "select": "name,last,chg_rate,change,amount,volume,open,prev_close,"
                      "ask,bid,high,low,tradephase,turnover_ratio,totalValue,"
                      "amp_rate,circulating,up_limit,down_limit,fp_volume,"
                      "fp_amount,cpxxprodusta,cpxxlmttype,fp_phase",
        }
    },

    # ---- 成交概况 (Trading Summary - Daily) ----
    "04_成交概况_每日": {
        "url": "https://query.sse.com.cn/commonQuery.do",
        "params": {
            "jsonCallBack": "callback",
            "sqlId": "COMMON_SSE_CP_GPJCTPZ_GPLB_CJGK_MRGK_C",
            "SEC_CODE": COMPANY_CODE,
        }
    },

    # ---- 融资融券汇总 (Margin Trading Summary) ----
    "05_融资融券_汇总": {
        "url": "https://query.sse.com.cn/commonSoaQuery.do",
        "params": {
            "jsonCallBack": "callback",
            "isPagination": "true",
            "sqlId": "RZRQ_HZ_INFO",
            "pageHelp.pageSize": "100",
        }
    },

    # ---- 融资融券明细 (Margin Trading Detail) ----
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
            "preStockCode": COMPANY_CODE,
        }
    },

    # ---- 大宗交易 (Block Trading) ----
    "07_大宗交易": {
        "url": "https://query.sse.com.cn/commonQuery.do",
        "params": {
            "jsonCallBack": "callback",
            "isPagination": "true",
            "pageHelp.pageSize": "5",
            "pageHelp.pageNo:": "1",
            "pageHelp.beginPage": "1",
            "pageHelp.endPage": "1",
            "pageHelp.cacheSize": "1",
            "sqlId": "COMMON_SSE_XXPL_JYXXPL_DZJYXX_L_1",
            "stockId": COMPANY_CODE,
            "pageHelp.pageNo": "1",
        }
    },

    # ---- 交易信息公开 (Trading Info Disclosure) ----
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
            "secCode": COMPANY_CODE,
        }
    },

    # ---- 股本结构 (Share Structure) ----
    "09_股本结构": {
        "url": "https://query.sse.com.cn/commonQuery.do",
        "params": {
            "jsonCallBack": "callback",
            "isPagination": "false",
            "sqlId": "COMMON_SSE_CP_GPJCTPZ_GPLB_GPGK_GBJG_C",
            "COMPANY_CODE": COMPANY_CODE,
        }
    },

    # ---- 前十大股东 (Top 10 Shareholders) ----
    "10_前十大股东": {
        "url": "https://query.sse.com.cn/commonSoaQuery.do",
        "params": {
            "jsonCallBack": "callback",
            "isPagination": "false",
            "sqlId": "COMMON_SSE_PL_XBRL_TOP10SHAREHOLDERS",
            "stockId": COMPANY_CODE,
        }
    },

    # ---- 筹资情况 - 科创板增发/首发 (Financing - IPO/SEO) ----
    "11_筹资情况_增发首发": {
        "url": "https://query.sse.com.cn/commonQuery.do",
        "params": {
            "jsonCallBack": "callback",
            "isPagination": "false",
            "ISS_FLAG": "1,2",
            "sqlId": "COMMON_SSE_CP_GPJCTPZ_GPLB_CZQK_AGKCBZFSF_S",
            "COMPANY_CODE": COMPANY_CODE,
            "LIST_BOARD": "2",
            "type": "inParams",
        }
    },

    # ---- 筹资情况 - 配股 (Financing - Rights Issue) ----
    "12_筹资情况_配股": {
        "url": "https://query.sse.com.cn/commonQuery.do",
        "params": {
            "jsonCallBack": "callback",
            "isPagination": "false",
            "sqlId": "COMMON_SSE_CP_GPJCTPZ_GPLB_CZQK_AGKCBPG_S",
            "COMPANY_CODE": COMPANY_CODE,
            "LIST_BOARD": "2",
        }
    },

    # ---- 利润分配 - 分红 (Dividend) ----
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
            "COMPANY_CODE": COMPANY_CODE,
        }
    },

    # ---- 利润分配 - 送股 (Bonus Shares) ----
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
            "COMPANY_CODE": COMPANY_CODE,
            "IS_STAR": "1",
        }
    },

    # ---- 公司日历 (Company Calendar) ----
    "15_公司日历": {
        "url": "https://query.sse.com.cn/commonQuery.do",
        "params": {
            "jsonCallBack": "callback",
            "isPagination": "true",
            "sqlId": "COMMON_SSE_SJ_GPSJ_SRBX_L",
            "COMPANY_CODE": COMPANY_CODE,
        }
    },

    # ---- 公司公告 (Company Announcements) ----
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
            "SECURITY_CODE": COMPANY_CODE,
        }
    },

    # ---- 相关公告 - 监管 (Regulatory Announcements) ----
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
            "stockcode": COMPANY_CODE,
        }
    },

    # ---- 相关公告 - 公司信息 (Company Info Announcements) ----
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
            "stockcode": COMPANY_CODE,
        }
    },

    # ---- 分时线 (Intraday Line) ----
    "19_分时行情": {
        "url": f"https://yunhq.sse.com.cn:32042/v1/sh1/line/{COMPANY_CODE}",
        "params": {
            "callback": "callback",
            "select": "time,price,volume,avg_price,amount,highest,lowest",
        }
    },
}


def parse_jsonp(text):
    """Parse JSONP response like callback({...}) into a Python dict."""
    try:
        start = text.index("(") + 1
        end = text.rindex(")")
        return json.loads(text[start:end])
    except (ValueError, json.JSONDecodeError):
        return {"_raw": text}


def fetch_all():
    timestamp = datetime.now().strftime("%Y%m%d_%H%M%S")
    results = {}

    for name, api in API_CATALOG.items():
        print(f"\n{'='*60}")
        print(f"Fetching: {name}")
        print(f"  URL: {api['url']}")
        print(f"  sqlId: {api['params'].get('sqlId', 'N/A')}")

        try:
            # Add a cache-busting timestamp param
            params = {**api["params"], "_": str(int(time.time() * 1000))}

            resp = SESSION.get(api["url"], params=params, timeout=15)
            print(f"  Status: {resp.status_code}")

            if resp.status_code == 200:
                data = parse_jsonp(resp.text)

                # Check for API-level errors
                if isinstance(data, dict):
                    if data.get("success") == "false" or data.get("error"):
                        print(f"  ⚠ API Error: {data.get('error', data.get('errorMsg', 'Unknown'))}")
                    else:
                        # Count result rows
                        result = data.get("result", data.get("data", []))
                        if isinstance(result, list):
                            print(f"  ✓ Got {len(result)} records")
                        else:
                            print(f"  ✓ Got data")

                results[name] = data

                # Save individual response
                file_path = os.path.join(OUTPUT_DIR, f"{name}.json")
                with open(file_path, "w", encoding="utf-8") as f:
                    json.dump(data, f, ensure_ascii=False, indent=2)
                print(f"  Saved: {file_path}")
            else:
                print(f"  ✗ HTTP Error: {resp.status_code}")
                results[name] = {"_error": resp.status_code, "_body": resp.text[:500]}

        except Exception as e:
            print(f"  ✗ Exception: {e}")
            results[name] = {"_exception": str(e)}

        # Be polite to the server
        time.sleep(0.5)

    # Save combined results
    combined_path = os.path.join(OUTPUT_DIR, f"_all_data_{timestamp}.json")
    with open(combined_path, "w", encoding="utf-8") as f:
        json.dump(results, f, ensure_ascii=False, indent=2)
    print(f"\n{'='*60}")
    print(f"All data saved to: {combined_path}")

    # Print summary
    print(f"\n{'='*60}")
    print("SUMMARY:")
    print(f"{'='*60}")
    for name, data in results.items():
        if isinstance(data, dict) and ("_error" in data or "_exception" in data):
            print(f"  ✗ {name}: FAILED")
        elif isinstance(data, dict) and data.get("success") == "false":
            print(f"  ⚠ {name}: API ERROR")
        else:
            print(f"  ✓ {name}: OK")


if __name__ == "__main__":
    fetch_all()