import json
import os
from datetime import datetime
from urllib.parse import urlparse, parse_qs
from playwright.sync_api import sync_playwright

TARGET_URL = "https://www.sse.com.cn/assortment/stock/list/info/company/index.shtml?COMPANY_CODE=688568"
OUTPUT_DIR = "sse_api_logs"

# Tabs to click through to trigger all API calls
TABS = [
    "行情指标",
    "行情走势",
    "成交统计",
    "融资融券统计",
    "大宗交易统计",
    "交易信息公开",
    "公司公告",
    "股本结构",
    "股本变动及原因",
    "前十大股东",
    "筹资情况",
    "利润分配",
    "公司日历",
]

def main():
    os.makedirs(OUTPUT_DIR, exist_ok=True)
    captured_requests = []

    with sync_playwright() as p:
        browser = p.chromium.launch(headless=False)  # Set True for headless
        context = browser.new_context()
        page = context.new_page()

        # ---- Intercept all responses ----
        def handle_response(response):
            url = response.url
            # Only capture API/data calls, skip static assets
            if any(ext in url for ext in [".js", ".css", ".png", ".jpg", ".gif", ".ico", ".woff", ".svg"]):
                return
            # Focus on query/data endpoints
            if "query.sse.com.cn" in url or "yunhq.sse.com.cn" in url or ".do" in url or "api" in url.lower():
                try:
                    body = response.text()
                except:
                    body = "<unable to read body>"

                parsed = urlparse(url)
                params = parse_qs(parsed.query)

                entry = {
                    "timestamp": datetime.now().isoformat(),
                    "url": url,
                    "base_url": f"{parsed.scheme}://{parsed.netloc}{parsed.path}",
                    "params": params,
                    "status": response.status,
                    "content_type": response.headers.get("content-type", ""),
                    "body_preview": body[:2000] if body else "",
                    "body_full": body,
                }
                captured_requests.append(entry)
                print(f"[CAPTURED] {response.status} | {parsed.path} | params: {list(params.keys())}")

        page.on("response", handle_response)

        # ---- Load the page ----
        print(f"Loading: {TARGET_URL}")
        page.goto(TARGET_URL, wait_until="networkidle")
        page.wait_for_timeout(3000)
        print(f"Page loaded. Captured {len(captured_requests)} API calls so far.\n")

        # ---- Click through each tab ----
        for tab_name in TABS:
            print(f"--- Clicking tab: {tab_name} ---")
            try:
                # Try multiple selector strategies
                tab = page.locator(f"text='{tab_name}'").first
                if tab.is_visible():
                    tab.click()
                    page.wait_for_timeout(3000)  # Wait for API response
                    print(f"    OK. Total captured: {len(captured_requests)}")
                else:
                    print(f"    Tab not visible, skipping.")
            except Exception as e:
                print(f"    Failed to click: {e}")

        # ---- Also check for sub-tabs ----
        # e.g. 筹资情况 has sub-tabs: A首次发行, A增发, etc.
        sub_tabs = [
            "A首次发行", "A增发", "A配股",
            "科创板首次发行", "科创板增发", "科创板配股",
            "首日表现",
            "分红", "送股",
        ]
        for tab_name in sub_tabs:
            print(f"--- Clicking sub-tab: {tab_name} ---")
            try:
                tab = page.locator(f"text='{tab_name}'").first
                if tab.is_visible():
                    tab.click()
                    page.wait_for_timeout(2000)
                    print(f"    OK. Total captured: {len(captured_requests)}")
                else:
                    print(f"    Not visible, skipping.")
            except Exception as e:
                print(f"    Failed: {e}")

        browser.close()

    # ---- Save results ----
    print(f"\n{'='*60}")
    print(f"Total API calls captured: {len(captured_requests)}")

    # 1. Save full log as JSON
    full_log_path = os.path.join(OUTPUT_DIR, "full_api_log.json")
    with open(full_log_path, "w", encoding="utf-8") as f:
        json.dump(captured_requests, f, ensure_ascii=False, indent=2)
    print(f"Full log saved to: {full_log_path}")

    # 2. Save a summary (without response bodies)
    summary_path = os.path.join(OUTPUT_DIR, "api_summary.json")
    summary = []
    for req in captured_requests:
        summary.append({
            "base_url": req["base_url"],
            "params": req["params"],
            "status": req["status"],
            "content_type": req["content_type"],
            "body_preview": req["body_preview"][:500],
        })
    with open(summary_path, "w", encoding="utf-8") as f:
        json.dump(summary, f, ensure_ascii=False, indent=2)
    print(f"Summary saved to: {summary_path}")

    # 3. Save each unique API endpoint's response separately
    seen_urls = set()
    for i, req in enumerate(captured_requests):
        base = req["base_url"]
        if base not in seen_urls:
            seen_urls.add(base)
            safe_name = base.replace("https://", "").replace("http://", "").replace("/", "_").replace("?", "_")
            file_path = os.path.join(OUTPUT_DIR, f"{i:03d}_{safe_name[:80]}.txt")
            with open(file_path, "w", encoding="utf-8") as f:
                f.write(f"URL: {req['url']}\n")
                f.write(f"Params: {json.dumps(req['params'], ensure_ascii=False)}\n")
                f.write(f"Status: {req['status']}\n")
                f.write(f"Content-Type: {req['content_type']}\n")
                f.write(f"{'='*60}\n")
                f.write(req.get("body_full", ""))
            print(f"  Saved: {file_path}")

    # 4. Print quick reference of all discovered endpoints
    print(f"\n{'='*60}")
    print("DISCOVERED API ENDPOINTS:")
    print(f"{'='*60}")
    for req in captured_requests:
        print(f"  {req['base_url']}")
        for k, v in req["params"].items():
            print(f"    {k} = {v}")
        print()


if __name__ == "__main__":
    main()