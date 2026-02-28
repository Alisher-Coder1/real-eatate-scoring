import requests
from bs4 import BeautifulSoup
from urllib.parse import urljoin

BASE_URL = "https://somon.tj"
LIST_URL = "https://somon.tj/nedvizhimost/prodazha-ofisov-i-pomeshenij/"

def get_listing_links():
    headers = {
        "User-Agent": "Mozilla/5.0"
    }

    resp = requests.get(LIST_URL, headers=headers, timeout=20)
    resp.raise_for_status()

    soup = BeautifulSoup(resp.text, "html.parser")

    links = set()

    for a in soup.select("a[href^='/adv/']"):
        href = a.get("href")
        full_url = urljoin(BASE_URL, href)
        links.add(full_url.split("?")[0])

    return sorted(links)


if name == "main":
    links = get_listing_links()
    print("Found:", len(links))
    for l in links[:20]:
        print(l)