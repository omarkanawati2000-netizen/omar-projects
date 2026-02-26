"""Deploy to Netlify via API."""
import requests, json, hashlib, os

TOKEN = "nfc_j1xx9qfWJBaAKgSuNMd79HqEqfjjSkoE350e"
API = "https://api.netlify.com/api/v1"
headers = {"Authorization": f"Bearer {TOKEN}", "Content-Type": "application/json"}

# Create site
print("Creating site...")
resp = requests.post(f"{API}/sites", headers=headers, json={"name": "pulse-kinetic"})
if resp.status_code == 422:  # name taken
    resp = requests.post(f"{API}/sites", headers=headers, json={})
site = resp.json()
site_id = site["id"]
site_url = site.get("ssl_url") or site.get("url")
print(f"Site created: {site_url} (ID: {site_id})")

# Read file and compute hash
file_path = "index.html"
with open(file_path, "rb") as f:
    content = f.read()
file_hash = hashlib.sha1(content).hexdigest()

# Create deploy with file digest
print("Deploying...")
deploy_resp = requests.post(
    f"{API}/sites/{site_id}/deploys",
    headers=headers,
    json={"files": {"/index.html": file_hash}}
)
deploy = deploy_resp.json()
deploy_id = deploy["id"]

# Upload the file
required = deploy.get("required", [])
if file_hash in required:
    upload_headers = {"Authorization": f"Bearer {TOKEN}", "Content-Type": "application/octet-stream"}
    upload_resp = requests.put(
        f"{API}/deploys/{deploy_id}/files/index.html",
        headers=upload_headers,
        data=content
    )
    print(f"File uploaded: {upload_resp.status_code}")

# Get final URL
final = requests.get(f"{API}/sites/{site_id}", headers=headers).json()
print(f"\n✅ LIVE AT: {final.get('ssl_url') or final.get('url')}")
