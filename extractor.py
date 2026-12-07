import re
import time
import requests
import pandas as pd
from html import unescape


def clean_html(raw_html: str) -> str:
    if not raw_html:
        return ""
    text = re.sub(r"<[^>]+>", " ", raw_html)
    text = unescape(text)
    return re.sub(r"\s+", " ", text).strip()


def scrape_shopify_store(base_url: str, max_pages: int = 3) -> pd.DataFrame:
    base_url = base_url.rstrip("/")
    headers = {
        "User-Agent": "Mozilla/5.0 (Windows NT 10.0; Win64; x64) AppleWebKit/537.36"
    }
    records = []

    for page in range(1, max_pages + 1):
        endpoint = f"{base_url}/products.json?limit=250&page={page}"
        print(f"[INFO] Fetching page {page}: {endpoint}")

        try:
            resp = requests.get(endpoint, headers=headers, timeout=15)
            resp.raise_for_status()
            products = resp.json().get("products", [])
        except Exception as e:
            print(f"[ERROR] Failed on page {page}: {e}")
            break

        if not products:
            print("[INFO] No more products found.")
            break

        for item in products:
            variants = item.get("variants", [{}])
            first_variant = variants[0] if variants else {}
            images = item.get("images", [])

            records.append({
                "product_id": item.get("id"),
                "title": item.get("title", "").strip(),
                "vendor": item.get("vendor", "").strip(),
                "product_type": item.get("product_type", "").strip(),
                "price": float(first_variant.get("price", 0.0)),
                "compare_at_price": first_variant.get("compare_at_price"),
                "sku": first_variant.get("sku") or "N/A",
                "in_stock": first_variant.get("available", False),
                "raw_description": clean_html(item.get("body_html", "")),
                "image_url": images[0].get("src") if images else "",
                "product_url": f"{base_url}/products/{item.get('handle', '')}",
            })

        time.sleep(1)

    return pd.DataFrame(records)


if __name__ == "__main__":
    # Test target: Allbirds (public Shopify store)
    TARGET_STORE = "https://allbirds.com"
    df = scrape_shopify_store(TARGET_STORE, max_pages=1)

    if not df.empty:
        df.to_csv("raw_catalog.csv", index=False)
        df.to_excel("raw_catalog.xlsx", index=False)
        print(f"[SUCCESS] Extracted {len(df)} products -> raw_catalog.xlsx")
    else:
        print("[WARN] Zero records extracted.")

