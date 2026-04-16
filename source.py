# ============================================================
# Updated build_ticker_catalog based on actual SSE JS source
# ============================================================

QUERY_URL = "https://query.sse.com.cn/commonQuery.do"
SOA_QUERY_URL = "https://query.sse.com.cn/commonSoaQuery.do"
SSE_QUERY_URL = "https://query.sse.com.cn/sseQuery/commonQuery.do"
ANNOUNCEMENT_URL = "https://query.sse.com.cn/security/stock/queryCompanyBulletinNew.do"

from datetime import datetime
TODAY = datetime.now().strftime("%Y-%m-%d")
TODAY_COMPACT = datetime.now().strftime("%Y%m%d")


def detect_board(code: str) -> str:
    """688xxx → STAR, else → MAIN"""
    return "STAR" if code.startswith("688") else "MAIN"


def build_ticker_catalog(code: str) -> dict:
    board = detect_board(code)
    is_star = board == "STAR"
    list_board = "2" if is_star else "1"
    is_star_flag = "1" if is_star else "0"

    catalog = {

        # ── 01 公司概况 ──────────────────────────────────────
        "01_公司概况": {
            "url": QUERY_URL,
            "paginated": False,
            "result_key": "result",
            "params": {
                "jsonCallBack": "callback",
                "isPagination": "false",
                "sqlId": "COMMON_SSE_CP_GPJCTPZ_GPLB_GPGK_GSGK_C",
                "COMPANY_CODE": code,
            }
        },

        # ── 02 股票类型 ─────────────────────────────────────
        "02_股票类型": {
            "url": QUERY_URL,
            "paginated": False,
            "result_key": "result",
            "params": {
                "jsonCallBack": "callback",
                "isPagination": "false",
                "sqlId": "COMMON_SSE_ZQLX_C",
                "SEC_CODE": code,
            }
        },

        # ── 03 成交统计(日) ──────────────────────────────────
        "03_成交统计_日": {
            "url": QUERY_URL,
            "paginated": False,
            "result_key": "result",
            "params": {
                "jsonCallBack": "callback",
                "isPagination": "false",
                "sqlId": "COMMON_SSE_CP_GPJCTPZ_GPLB_CJGK_MRGK_C",
                "SEC_CODE": code,
                "TX_DATE": "",  # empty = latest
            }
        },

        # ── 04 融资融券 ─────────────────────────────────────
        "04_融资融券": {
            "url": SOA_QUERY_URL,  # ← commonSoaQuery!
            "paginated": True,
            "result_key": "result",
            "params": {
                "jsonCallBack": "callback",
                "isPagination": "true",
                "pageHelp.pageSize": "25",
                "pageHelp.pageCount": "50",
                "pageHelp.pageNo": "1",
                "pageHelp.beginPage": "1",
                "pageHelp.cacheSize": "1",
                "pageHelp.endPage": "6",
                "sqlId": "RZRQ_MX_INFO",
                "preStockCode": code,
                "beginDate": "",
                "endDate": "",
            }
        },

        # ── 05 大宗交易 ─────────────────────────────────────
        "05_大宗交易": {
            "url": QUERY_URL,
            "paginated": True,
            "result_key": "result",
            "params": {
                "jsonCallBack": "callback",
                "isPagination": "true",
                "pageHelp.pageSize": "25",
                "pageHelp.pageNo": "1",
                "pageHelp.beginPage": "1",
                "pageHelp.endPage": "5",
                "pageHelp.cacheSize": "1",
                "sqlId": "COMMON_SSE_XXPL_JYXXPL_DZJYXX_L_1",
                "stockId": code,
                "startDate": "",
                "endDate": "",
            }
        },

        # ── 06 交易信息公开 ──────────────────────────────────
        # ⬇️ THIS IS THE ONE THAT WAS BROKEN — different by board!
        "06_交易信息公开": {
            "url": SOA_QUERY_URL if not is_star else QUERY_URL,
            "paginated": True,
            "result_key": "result",
            "params": (
                # 主板
                {
                    "jsonCallBack": "callback",
                    "isPagination": "true",
                    "pageHelp.pageSize": "20",
                    "pageHelp.pageCount": "5",
                    "pageHelp.pageNo": "1",
                    "pageHelp.beginPage": "1",
                    "pageHelp.cacheSize": "1",
                    "pageHelp.endPage": "5",
                    "token": "QUERY",
                    "sqlId": "JYGKXX_ZL",
                    "secCode": code,
                    "branchName": "",
                    "refType": "",
                    "tradeDateStart": "2017-01-01",
                    "tradeDateEnd": TODAY,
                } if not is_star else
                # 科创板
                {
                    "jsonCallBack": "callback",
                    "isPagination": "true",
                    "pageHelp.pageSize": "20",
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
            ),
        },

        # ── 07 公司公告 ─────────────────────────────────────
        "07_公司公告": {
            "url": ANNOUNCEMENT_URL,
            "paginated": True,
            "result_key": "result",
            "params": {
                "jsonCallBack": "callback",
                "isPagination": "true",
                "pageHelp.pageSize": "25",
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
        },

        # ── 08 监管措施 ─────────────────────────────────────
        "08_监管措施": {
            "url": SOA_QUERY_URL,
            "paginated": True,
            "result_key": "result",
            "params": {
                "jsonCallBack": "callback",
                "isPagination": "true",
                "pageHelp.pageSize": "15",
                "pageHelp.pageNo": "1",
                "pageHelp.beginPage": "1",
                "pageHelp.cacheSize": "1",
                "pageHelp.endPage": "5",
                "sqlId": "BS_KCB_GGLL_NEW",
                "siteId": "28",
                "channelId": "10007,10008,10009,10010",
                "order": "createTime|desc,stockcode|asc",
                "stockcode": code,
                "extGGLX": "",
                "extGGDL": "",
                "extWTFL": "",
                "extTeacher": "",
                "type": "",
                "createTime": "",
                "createTimeEnd": "",
            }
        },

        # ── 09 监管问询 ─────────────────────────────────────
        "09_监管问询": {
            "url": SOA_QUERY_URL,
            "paginated": True,
            "result_key": "result",
            "params": {
                "jsonCallBack": "callback",
                "isPagination": "true",
                "pageHelp.pageSize": "15",
                "pageHelp.pageNo": "1",
                "pageHelp.beginPage": "1",
                "pageHelp.cacheSize": "1",
                "pageHelp.endPage": "5",
                "sqlId": "BS_KCB_GGLL_NEW",
                "siteId": "28",
                "channelId": "10743,10744,10012",
                "order": "createTime|desc,stockcode|asc",
                "stockcode": code,
                "extGGLX": "",
                "extGGDL": "",
                "extWTFL": "",
                "extTeacher": "",
                "type": "",
                "createTime": "",
                "createTimeEnd": "",
            }
        },

        # ── 10 股本结构 ─────────────────────────────────────
        "10_股本结构": {
            "url": QUERY_URL,
            "paginated": False,
            "result_key": "result",
            "params": {
                "jsonCallBack": "callback",
                "isPagination": "false",
                "sqlId": "COMMON_SSE_CP_GPJCTPZ_GPLB_GPGK_GBJG_C",
                "COMPANY_CODE": code,
            }
        },

        # ── 11 十大股东 ─────────────────────────────────────
        "11_十大股东": {
            "url": SOA_QUERY_URL,  # ← commonSoaQuery!
            "paginated": False,
            "result_key": "result",
            "params": {
                "jsonCallBack": "callback",
                "isPagination": "false",
                "sqlId": "COMMON_SSE_PL_XBRL_TOP10SHAREHOLDERS",
                "stockId": code,
            }
        },

        # ── 12 筹资-首发/增发 ───────────────────────────────
        "12_筹资_首发增发": {
            "url": QUERY_URL,
            "paginated": False,
            "result_key": "result",
            "params": {
                "jsonCallBack": "callback",
                "isPagination": "false",
                "sqlId": "COMMON_SSE_CP_GPJCTPZ_GPLB_CZQK_AGKCBZFSF_S",
                "COMPANY_CODE": code,
                "ISS_FLAG": "1,2",
                "LIST_BOARD": list_board,
                "type": "inParams",
            }
        },

        # ── 13 筹资-配股 ────────────────────────────────────
        "13_筹资_配股": {
            "url": QUERY_URL,
            "paginated": False,
            "result_key": "result",
            "params": {
                "jsonCallBack": "callback",
                "isPagination": "false",
                "sqlId": "COMMON_SSE_CP_GPJCTPZ_GPLB_CZQK_AGKCBPG_S",
                "COMPANY_CODE": code,
                "LIST_BOARD": list_board,
            }
        },

        # ── 14 筹资-首日表现 ────────────────────────────────
        "14_首日表现": {
            "url": QUERY_URL,
            "paginated": True,
            "result_key": "result",
            "params": {
                "jsonCallBack": "callback",
                "isPagination": "true",
                "sqlId": "COMMON_SSE_SJ_GPSJ_SRBX_L",
                "COMPANY_CODE": code,
                "START_DATE": "",
                "END_DATE": "",
            }
        },

        # ── 15 利润分配-分红 ────────────────────────────────
        "15_利润分配_分红": {
            "url": QUERY_URL,
            "paginated": True,
            "result_key": "result",
            "params": {
                "jsonCallBack": "callback",
                "isPagination": "true",
                "pageHelp.pageSize": "25",
                "pageHelp.pageNo": "1",
                "pageHelp.beginPage": "1",
                "pageHelp.cacheSize": "1",
                "pageHelp.endPage": "1",
                "sqlId": "COMMON_SSE_CP_GPJCTPZ_GPLB_LRFP_FH_L",
                "COMPANY_CODE": code,
                "IS_STAR": is_star_flag,
                "CONDITION_ZBA": "1" if not is_star else "",
                "CONDITION_ZBB": "",
            }
        },

        # ── 16 利润分配-送股 ────────────────────────────────
        "16_利润分配_送股": {
            "url": QUERY_URL,
            "paginated": True,
            "result_key": "result",
            "params": {
                "jsonCallBack": "callback",
                "isPagination": "true",
                "pageHelp.pageSize": "25",
                "pageHelp.pageNo": "1",
                "pageHelp.beginPage": "1",
                "pageHelp.cacheSize": "1",
                "pageHelp.endPage": "1",
                "sqlId": "COMMON_SSE_CP_GPJCTPZ_GPLB_LRFP_SG_L",
                "COMPANY_CODE": code,
                "IS_STAR": is_star_flag,
            }
        },
    }

    return catalog