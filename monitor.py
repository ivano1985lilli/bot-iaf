import json, os, re, sys, time
import requests
from bs4 import BeautifulSoup

URL = "https://www.iafstore.com/it/last-minute"
STATO = "stato.json"
TOKEN = os.environ["TELEGRAM_TOKEN"]
CHAT_ID = os.environ["TELEGRAM_CHAT_ID"]

# Facoltativo: metti delle parole per ricevere avvisi solo su certi prodotti,
# es. ["proteine", "omega", "yamamoto"]. Lascia vuoto [] per ricevere tutto.
PAROLE_CHIAVE = []


def invia(testo):
    r = requests.post(
        f"https://api.telegram.org/bot{TOKEN}/sendMessage",
        data={"chat_id": CHAT_ID, "text": testo, "disable_web_page_preview": "true"},
        timeout=30,
    )
    r.raise_for_status()
    time.sleep(1)


def prezzo_num(s):
    m = re.search(r"\d+(?:[.,]\d+)*", s or "")
    if not m:
        return None
    return float(m.group().replace(".", "").replace(",", "."))


def leggi_prodotti():
    r = requests.get(
        URL,
        headers={
            "User-Agent": "Mozilla/5.0 (Windows NT 10.0; Win64; x64) AppleWebKit/537.36 "
                          "(KHTML, like Gecko) Chrome/131.0 Safari/537.36",
            "Accept-Language": "it-IT,it;q=0.9",
        },
        timeout=30,
    )
    r.raise_for_status()
    soup = BeautifulSoup(r.text, "html.parser")
    schede = soup.select("li.product-item") or soup.select(".product-item-info")
    prodotti = {}
    for card in schede:
        link = card.select_one("a.product-item-link")
        if not link or not link.get("href"):
            continue
        url = link["href"].split("?")[0]
        nome = " ".join(link.get_text().split())
        el = (card.select_one("[data-price-type='finalPrice'] .price")
              or card.select_one(".special-price .price")
              or card.select_one(".price"))
        prezzo = el.get_text(strip=True) if el else "?"
        testo = card.get_text(" ", strip=True).lower()
        disponibile = "non disponibile" not in testo
        prodotti[url] = {"nome": nome, "prezzo": prezzo, "disponibile": disponibile}
    return prodotti


def interessa(nome):
    if not PAROLE_CHIAVE:
        return True
    return any(p.lower() in nome.lower() for p in PAROLE_CHIAVE)


def main():
    attuali = leggi_prodotti()
    if not attuali:
        sys.exit("Nessun prodotto trovato: la pagina potrebbe essere cambiata "
                 "o il sito ha bloccato la richiesta.")

    try:
        with open(STATO, encoding="utf-8") as f:
            precedenti = json.load(f)
    except FileNotFoundError:
        precedenti = None

    if precedenti is None:
        invia(f"✅ Bot attivo! Monitoro la sezione Last Minute di IAF Store "
              f"({len(attuali)} prodotti al momento).\n{URL}")
    else:
        for url, p in attuali.items():
            if not interessa(p["nome"]):
                continue
            old = precedenti.get(url)
            if old is None:
                invia(f"🆕 NUOVO IN LAST MINUTE\n{p['nome']}\n💶 {p['prezzo']}\n{url}")
                continue
            nuovo, vecchio = prezzo_num(p["prezzo"]), prezzo_num(old["prezzo"])
            if nuovo and vecchio and nuovo < vecchio:
                invia(f"📉 PREZZO SCESO\n{p['nome']}\n{old['prezzo']} → {p['prezzo']}\n{url}")
            if p["disponibile"] and not old.get("disponibile", True):
                invia(f"✅ DI NUOVO DISPONIBILE\n{p['nome']}\n💶 {p['prezzo']}\n{url}")

    with open(STATO, "w", encoding="utf-8") as f:
        json.dump(attuali, f, ensure_ascii=False, indent=2)


if __name__ == "__main__":
    main()
