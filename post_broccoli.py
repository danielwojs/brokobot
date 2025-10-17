# post_broccoli.py
import os
import requests
from bs4 import BeautifulSoup
from datetime import datetime
from PIL import Image, ImageDraw, ImageFont
import io, base64, re, time

# -----------------------
# KONFIGURACE (nastavit v GitHub secrets nebo env vars)
# -----------------------
IG_USER_ID = os.environ.get("IG_USER_ID")        # např. "1784140..."
PAGE_ACCESS_TOKEN = os.environ.get("PAGE_ACCESS_TOKEN")  # long-lived page token
GITHUB_REPO = os.environ.get("GITHUB_REPO")     # username/repo (pro úložiště obrázků)
GITHUB_TOKEN = os.environ.get("GITHUB_TOKEN")   # pro push (v Actions je to GITHUB_TOKEN)
GITHUB_BRANCH = os.environ.get("GITHUB_BRANCH", "main")
IMAGE_PREFIX = "brokolice_"

# Produktové URL (zadané)
PRODUCT_URLS = {
    "Kaufland": os.environ.get("URL_KAUFLAND"),
    "Lidl": os.environ.get("URL_LIDL"),
    "Albert": os.environ.get("URL_ALBERT") or "https://www.albert.cz/shop/Ovoce-a-zelenina/Zelenina/Kvetak-a-kostalova-zelenina/Albert-brokolice/p/20449148",
    "Penny": os.environ.get("URL_PENNY"),
    "Tesco": os.environ.get("URL_TESCO") or "https://nakup.itesco.cz/groceries/cs-CZ/products/2001012974837",
}

HEADERS = {"User-Agent": "Mozilla/5.0 (compatible)"}

WIKI_LOGOS = {
    "Kaufland": "https://upload.wikimedia.org/wikipedia/commons/6/6b/Kaufland_logo.svg",
    "Lidl": "https://upload.wikimedia.org/wikipedia/commons/4/4b/Lidl-Logo.svg",
    "Albert": "https://upload.wikimedia.org/wikipedia/commons/8/87/Albert_logo.svg",
    "Penny": "https://upload.wikimedia.org/wikipedia/commons/2/27/Penny_Market_logo.svg",
    "Tesco": "https://upload.wikimedia.org/wikipedia/commons/4/4f/Tesco_Logo.svg",
}

def parse_price_text(text):
    if not text:
        return None
    text = text.strip().replace('\\xa0',' ')
    m = re.search(r"(\\d+[\\.,]?\\d*)\\s*(Kč|kc|CZK)?", text, flags=re.IGNORECASE)
    if m:
        if "," in m.group(1):
            display = m.group(1) + " Kč"
        elif "." in m.group(1):
            display = m.group(1).replace(".",",") + " Kč"
        else:
            display = m.group(1) + " Kč"
        return display
    return None

def fetch_html(url):
    r = requests.get(url, headers=HEADERS, timeout=12)
    r.raise_for_status()
    return r.text

def cena_albert():
    name="Albert"
    url = PRODUCT_URLS.get(name)
    try:
        html = fetch_html(url)
        soup = BeautifulSoup(html, "html.parser")
        el = soup.find(lambda tag: tag.name in ["span","div"] and "Kč" in (tag.text or ""))
        price = parse_price_text(el.text if el else None)
        return (name, price or "nenalezena")
    except Exception as e:
        return (name, "chyba")

def cena_tesco():
    name="Tesco"
    url = PRODUCT_URLS.get(name)
    try:
        html = fetch_html(url)
        soup = BeautifulSoup(html, "html.parser")
        el = soup.find(class_=lambda c: c and ("product-price" in c or "price" in c or "value" in c))
        price = parse_price_text(el.text if el else None)
        return (name, price or "nenalezena")
    except Exception:
        return (name, "chyba")

def cena_from_akcniceny(shop_keyword, display_name):
    try:
        url = f"https://www.akcniceny.cz/zbozi/{shop_keyword}/zelenina/brokolice/"
        html = fetch_html(url)
        soup = BeautifulSoup(html, "html.parser")
        el = soup.find(class_=lambda c: c and "price" in c.lower())
        price = parse_price_text(el.text if el else soup.get_text())
        return (display_name, price or "nenalezena")
    except Exception:
        return (display_name, "chyba")

def cena_kaufland():
    return cena_from_akcniceny("kaufland", "Kaufland")

def cena_lidl():
    return cena_from_akcniceny("lidl", "Lidl")

def cena_penny():
    return cena_from_akcniceny("penny-market", "Penny")

# --- Image generation ---
def vytvor_obrazky(vysledky):
    images = {}
    width, height = 1080, 1080
    for shop, price in vysledky:
        im = Image.new("RGB", (width, height), (245, 255, 245))
        draw = ImageDraw.Draw(im)
        try:
            font_big = ImageFont.truetype("DejaVuSans-Bold.ttf", 72)
            font_med = ImageFont.truetype("DejaVuSans.ttf", 48)
            font_small = ImageFont.truetype("DejaVuSans.ttf", 26)
        except Exception:
            font_big = ImageFont.load_default()
            font_med = ImageFont.load_default()
            font_small = ImageFont.load_default()
        logo_url = WIKI_LOGOS.get(shop)
        if logo_url:
            try:
                r = requests.get(logo_url, timeout=10)
                if r.status_code==200:
                    logo = Image.open(io.BytesIO(r.content)).convert("RGBA")
                    max_w = 280
                    ratio = max_w / max(logo.width, 1)
                    logo = logo.resize((int(logo.width*ratio), int(logo.height*ratio)))
                    im.paste(logo, (740, 40), logo)
            except Exception:
                pass
        draw.text((50, 60), f"{shop}", fill="black", font=font_big)
        draw.text((50, 220), f"🥦  {price}", fill="black", font=font_med)
        draw.text((50, 340), "(Cena z webu / akčního agregátoru. Může se lišit podle pobočky.)", fill="black", font=font_small)
        draw.text((50, 980), datetime.now().strftime("%d. %m. %Y %H:%M"), fill="black", font=font_small)
        bio = io.BytesIO()
        im.save(bio, format="PNG")
        bio.seek(0)
        images[shop] = bio
    return images

# --- GitHub push (uložit obrázek a získat raw URL) ---
def push_image_to_github(image_bytes, filename):
    if not GITHUB_REPO or not GITHUB_TOKEN:
        print("GITHUB_REPO nebo GITHUB_TOKEN nejsou nastaveny. Obrázek ukládám lokálně.")
        path = os.path.join("/tmp", filename)
        with open(path, "wb") as f:
            f.write(image_bytes.getvalue())
        return None
    api_url = f"https://api.github.com/repos/{GITHUB_REPO}/contents/{filename}"
    headers = {"Authorization": f"token {GITHUB_TOKEN}", "Accept": "application/vnd.github+json"}
    b64 = base64.b64encode(image_bytes.getvalue()).decode("utf-8")
    r = requests.get(api_url, headers=headers)
    sha = None
    if r.status_code == 200:
        try:
            sha = r.json().get("sha")
        except Exception:
            sha = None
    payload = {"message": f"Auto-update {filename} - {datetime.now().isoformat()}","content": b64,"branch": GITHUB_BRANCH}
    if sha:
        payload["sha"] = sha
    r2 = requests.put(api_url, headers=headers, json=payload, timeout=30)
    if r2.status_code in (200,201):
        return f"https://raw.githubusercontent.com/{GITHUB_REPO}/{GITHUB_BRANCH}/{filename}"
    else:
        print("GitHub push error:", r2.status_code, r2.text)
        return None

# --- Instagram publish (carousel) ---
def publish_carousel(image_urls, caption):
    if not image_urls:
        print("Žádné obrázky k publikaci.")
        return False, None
    containers = []
    for img_url in image_urls:
        create_url = f"https://graph.facebook.com/v17.0/{IG_USER_ID}/media"
        params = {"image_url": img_url, "is_carousel_item": True, "access_token": PAGE_ACCESS_TOKEN}
        r = requests.post(create_url, data=params)
        if r.status_code != 200:
            print("Create container error:", r.status_code, r.text)
            return False, None
        containers.append(r.json().get("id"))
        time.sleep(0.5)
    create_parent = f"https://graph.facebook.com/v17.0/{IG_USER_ID}/media"
    children_param = ",".join(containers)
    params_parent = {"access_token": PAGE_ACCESS_TOKEN, "children": children_param, "caption": caption}
    r_parent = requests.post(create_parent, data=params_parent)
    if r_parent.status_code != 200:
        print("Create parent container error:", r_parent.status_code, r_parent.text)
        return False, None
    parent_id = r_parent.json().get("id")
    publish_url = f"https://graph.facebook.com/v17.0/{IG_USER_ID}/media_publish"
    r_pub = requests.post(publish_url, data={"creation_id": parent_id, "access_token": PAGE_ACCESS_TOKEN})
    if r_pub.status_code == 200:
        return True, parent_id
    else:
        print("Publish error:", r_pub.status_code, r_pub.text)
        return False, None

# --- Upload story ---
def upload_story(image_url, story_text):
    create_url = f"https://graph.facebook.com/v17.0/{IG_USER_ID}/media"
    params = {"image_url": image_url, "is_story": True, "access_token": PAGE_ACCESS_TOKEN}
    r = requests.post(create_url, data=params)
    if r.status_code != 200:
        print("Create story container error:", r.status_code, r.text)
        return False
    container_id = r.json().get("id")
    publish_url = f"https://graph.facebook.com/v17.0/{IG_USER_ID}/media_publish"
    r2 = requests.post(publish_url, data={"creation_id": container_id, "access_token": PAGE_ACCESS_TOKEN})
    if r2.status_code == 200:
        print("Story published:", r2.json())
        return True
    else:
        print("Story publish error:", r2.status_code, r2.text)
        return False

# --- Main flow ---
def main():
    funcs = [cena_kaufland, cena_lidl, cena_albert, cena_penny, cena_tesco]
    vys = [f() for f in funcs]
    numeric = []
    for shop, price in vys:
        m = re.search(r"(\\d+[\\.,]?\\d*)", price or "")
        if m:
            try:
                v = float(m.group(1).replace(',', '.'))
                numeric.append((shop, v))
            except:
                pass
    if numeric:
        cheapest = min(numeric, key=lambda x: x[1])[0]
        vys_sorted = sorted(vys, key=lambda x: 0 if x[0]==cheapest else 1)
    else:
        cheapest = None
        vys_sorted = vys
    images = vytvor_obrazky(vys_sorted)
    image_urls = []
    first_image_url = None
    for shop, bio in images.items():
        filename = f"{IMAGE_PREFIX}{shop.replace(' ','_')}.png"
        raw = push_image_to_github(bio, filename)
        if raw:
            image_urls.append(raw)
            if not first_image_url:
                first_image_url = raw
        else:
            print("Obrázek pro", shop, "nenahrán na GitHub (lokální fallback).")
    lines = [f"🥦 Aktuální ceny brokolice pro {datetime.now().strftime('%d. %m. %Y')}!"]
    if cheapest:
        lines.append(f"Brokolici za nejnižší cenu dnes nabízí: {cheapest} 🥦")
    lines.append("")
    for shop, price in vys:
        lines.append(f"{shop}: {price}")
    lines.append("\nZdroj: weby obchodů / akční agregátory. Ceny se mohou lišit podle pobočky.")
    caption = "\n".join(lines)
    ok, parent_id = publish_carousel(image_urls, caption)
    if ok:
        print("Carousel publikován (parent id):", parent_id)
        story_text = ""
        if cheapest:
            cp = next((p for s,p in vys if s==cheapest), None)
            if cp:
                story_text = f"🥦 Nejlevnější brokolici dnes najdeš v {cheapest} — {cp}!\\nPodívej se na dnešní srovnání 👇"
            else:
                story_text = f"🥦 Nejlevnější brokolici dnes najdeš v {cheapest}!\\nPodívej se na dnešní srovnání 👇"
        else:
            story_text = "🥦 Aktuální ceny brokolice dnes!\\nPodívej se na dnešní srovnání 👇"
        if first_image_url and IG_USER_ID and PAGE_ACCESS_TOKEN:
            s_ok = upload_story(first_image_url, story_text)
            if s_ok:
                print("Story publikována.")
            else:
                print("Publikace story selhala.")
        else:
            print("Není dostupný image_url nebo přístupové údaje pro story.")
    else:
        print("Publikace carouselu selhala. Caption:")
        print(caption)

if __name__ == '__main__':
    main()
