"""Download the public medicine list used for name suggestions (32 MB). The app works without it."""
import hashlib
import urllib.request
from pathlib import Path

URL = ("https://raw.githubusercontent.com/junioralive/Indian-Medicine-Dataset/7c06a889dc949d3b6a9be28c448f4aa1e7a2848f/"
       "DATA/indian_medicine_data.csv")
SHA256 = "c9de0182474f652b7790a85bf534d0df9bd814575fcbda7109696d0fb3bec042"
OUT = Path(__file__).resolve().parent.parent / "data" / "medicines" / "indian_medicine_data.csv"

if __name__ == "__main__":
    with urllib.request.urlopen(URL, timeout=60) as r:
        data = r.read()
    if hashlib.sha256(data).hexdigest() != SHA256:
        raise SystemExit("The downloaded list is not the version that was tested. Nothing was saved.")
    OUT.parent.mkdir(parents=True, exist_ok=True)
    OUT.write_bytes(data)
    print("Saved", OUT)
