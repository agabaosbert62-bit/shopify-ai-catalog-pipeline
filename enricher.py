import os
import json
import time
import requests
import pandas as pd

if os.path.exists(".env"):
    for line in open(".env"):
        if "=" in line and not line.startswith("#"):
            k, v = line.strip().split("=", 1)
            os.environ[k.strip()] = v.strip()


def get_working_model(api_key: str) -> str:
    candidates = [
        
        
        "gemini-3-flash-preview",
        "gemini-4-hydrogen",
    ]
    headers = {
        "x-goog-api-key": api_key,
        "Content-Type": "application/json",
    }
    payload = {"contents": [{"parts": [{"text": "ping"}]}]}

    for model_name in candidates:
        url = f"https://generativelanguage.googleapis.com/v1beta/models/{model_name}:generateContent"

        try:
            resp = requests.post(url, headers=headers, json=payload, timeout=15)
            if resp.status_code == 200:
                print(f"[INFO] Connected using model: {model_name}")
                return model_name
            print(f"[WARN] {model_name} status {resp.status_code}: {resp.text[:160]}")
        except Exception as e:
            print(f"[WARN] {model_name} error: {e}")

    raise RuntimeError("No working Gemini model found. Check GEMINI_API_KEY.")


def enrich_catalog(input_xlsx: str, output_xlsx: str, sample_limit: int = 5):
    api_key = os.environ.get("GEMINI_API_KEY")
    if not api_key:
        raise ValueError("Set GEMINI_API_KEY in .env first.")

    active_model = get_working_model(api_key)
    url = f"https://generativelanguage.googleapis.com/v1beta/models/{active_model}:generateContent"

    headers = {
        "x-goog-api-key": api_key,
        "Content-Type": "application/json",
    }

    df = pd.read_excel(input_xlsx).head(sample_limit).copy()
    enriched_rows = []

    for idx, row in df.iterrows():
        prompt = (
            "Rewrite this e-commerce product for a high-converting Shopify store. "
            "Return ONLY valid JSON with keys: seo_title, seo_description, target_audience, key_feature_bullet.\n"
            f"Original Title: {row['title']}\n"
            f"Brand/Vendor: {row['vendor']}\n"
            f"Price: ${row['price']}\n"
            f"Raw Description: {str(row['raw_description'])[:600]}"
        )

        print(f"[AI] Enriching ({idx + 1}/{len(df)}): {row['title']}")
        try:
            payload = {
                "contents": [{"parts": [{"text": prompt}]}],
                "generationConfig": {"responseMimeType": "application/json"},
            }
            resp = requests.post(url, headers=headers, json=payload, timeout=20)
            resp.raise_for_status()
            raw_text = resp.json()["candidates"][0]["content"]["parts"][0]["text"]
            data = json.loads(raw_text); data = data[0] if isinstance(data, list) else data

            enriched_rows.append({
                "seo_title": data.get("seo_title", row["title"]),
                "seo_description": data.get("seo_description", ""),
                "target_audience": data.get("target_audience", ""),
                "key_feature_bullet": data.get("key_feature_bullet", ""),
            })
        except Exception as e:
            print(f"[ERROR] Row {idx} failed: {e}")
            enriched_rows.append({
                "seo_title": row["title"],
                "seo_description": "",
                "target_audience": "",
                "key_feature_bullet": "",
            })

        time.sleep(2)

    enriched_df = pd.concat([df.reset_index(drop=True), pd.DataFrame(enriched_rows)], axis=1)
    enriched_df.to_excel(output_xlsx, index=False)
    enriched_df.to_csv("ai_enriched_catalog.csv", index=False)
    print(f"[SUCCESS] Saved -> {output_xlsx} and ai_enriched_catalog.csv")


if __name__ == "__main__":
    enrich_catalog("raw_catalog.xlsx", "ai_enriched_catalog.xlsx", sample_limit=5)
