import requests, hashlib, time

TOKEN = "nfc_j1xx9qfWJBaAKgSuNMd79HqEqfjjSkoE350e"
SITE_ID = "8c56ca69-07b7-4ca2-b200-8ee1b1587bb3"
h = {"Authorization": f"Bearer {TOKEN}"}

with open("index.html", "rb") as f:
    data = f.read()
sha = hashlib.sha1(data).hexdigest()

r = requests.post(
    f"https://api.netlify.com/api/v1/sites/{SITE_ID}/deploys",
    headers={**h, "Content-Type": "application/json"},
    json={"files": {"/index.html": sha}}
)
d = r.json()
deploy_id = d["id"]

r2 = requests.put(
    f"https://api.netlify.com/api/v1/deploys/{deploy_id}/files/index.html",
    headers={**h, "Content-Type": "application/octet-stream"},
    data=data
)
print(f"Upload: {r2.status_code}")

time.sleep(3)
r3 = requests.get(f"https://api.netlify.com/api/v1/deploys/{deploy_id}", headers=h)
state = r3.json().get("state", "unknown")
print(f"State: {state}")
print("https://pulse-kinetic.netlify.app")
