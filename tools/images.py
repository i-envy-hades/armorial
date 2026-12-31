"""Copie dans img/c/ les images empruntées à Wikimedia Commons, pour que le site ne dépende plus de Commons pour s'afficher.

    python3 tools/images.py            télécharge les images qui manquent (rien d'autre)
    python3 tools/images.py --verifie  dit seulement lesquelles manquent (code 1 s'il en manque)
    python3 tools/images.py --orphelines   liste (sans rien effacer) les copies que plus rien n'emploie

Chaque fichier de Commons cité par les données (champs « file », « commons », « embleme » de data/*.json, figures codées dans
assets/*.js) est demandé une fois à Commons, puis enregistré en WebP sous le nom que calcule commonsImg() (assets/chrome.js) :
une partie lisible tirée du nom, puis l'empreinte FNV-1a du nom entier. Les deux calculs doivent rester identiques.
Largeur : 480 px (Commons sert de toute façon ses vignettes par paliers de 500 px), 900 px pour les grandes armes des lignées
et les miniatures de l'encyclopédie, qui s'affichent en grand. Les crédits ne changent pas : ils citent toujours la page Commons.

Demande Pillow (pip install pillow) avec la prise en charge du WebP. Poliment : trois requêtes à la fois au plus, une courte pause après chacune."""
import concurrent.futures, io, json, pathlib, re, sys, time, unicodedata, urllib.error, urllib.parse, urllib.request

ROOT = pathlib.Path(__file__).resolve().parent.parent
DOSSIER = ROOT / "img" / "c"
UA = "armorial-images/1.0 (https://github.com/i-envy-hades/armorial ; copie des images citees)"
PETITE, GRANDE = 480, 900
CLES = ("file", "commons", "embleme")


def nom_image(f):
    """le même calcul que nomImage() dans assets/chrome.js (FNV-1a sur les unités UTF-16 du nom)"""
    h = 0x811C9DC5
    u = f.encode("utf-16-le")
    for i in range(0, len(u), 2):
        h ^= u[i] | (u[i + 1] << 8)
        h = (h * 0x01000193) & 0xFFFFFFFF
    lisible = "".join(c for c in unicodedata.normalize("NFD", f) if not ("\u0300" <= c <= "\u036f")).lower()
    lisible = re.sub(r"\.[a-z0-9]+$", "", lisible)
    lisible = re.sub(r"[^a-z0-9]+", "-", lisible).strip("-")[:60].rstrip("-")
    return (lisible + "-" if lisible else "") + f"{h:08x}.webp"


def est_commons(v):
    return isinstance(v, str) and v and not v.startswith(("data/", "assets/", "img/", "http")) and re.search(r"\.(svg|png|jpe?g|gif|tiff?)$", v, re.I)


def images():
    """nom Commons -> largeur à copier"""
    vus = {}
    def ajoute(v, w):
        v = v.replace("_", " ")
        vus[v] = max(vus.get(v, 0), w)
    def parcours(o, grand=False):
        if isinstance(o, dict):
            g = grand or "ornements" in o                       # les grandes armes d'une lignée s'ouvrent en grand
            for k in CLES:
                if est_commons(o.get(k)): ajoute(o[k], GRANDE if g else PETITE)
            for v in o.values(): parcours(v)
        elif isinstance(o, list):
            for v in o: parcours(v)
    for f in sorted((ROOT / "data").rglob("*.json")):
        parcours(json.loads(f.read_text(encoding="utf-8")))
    for f in sorted((ROOT / "assets").glob("*.js")):
        t = f.read_text(encoding="utf-8")
        grand = f.name == "index.js"                             # les miniatures de l'encyclopédie (MINIA)
        for m in re.finditer(r'\b(?:file|embleme)\s*:\s*"([^"]+\.(?:svg|png|jpe?g|gif))"', t, re.I):
            ajoute(m.group(1), GRANDE if grand and m.group(1).lower().endswith((".jpg", ".jpeg")) else PETITE)
    return vus


def telecharge(nom, largeur):
    demande = 960 if largeur > 500 else 500
    u = "https://commons.wikimedia.org/wiki/Special:FilePath/" + urllib.parse.quote(nom) + f"?width={demande}"
    for essai in range(4):
        try:
            with urllib.request.urlopen(urllib.request.Request(u, headers={"User-Agent": UA}), timeout=90) as r:
                return r.read()
        except urllib.error.HTTPError as e:
            if e.code in (429, 500, 502, 503, 504) and essai < 3:
                time.sleep(5 * (essai + 1)); continue
            raise


def en_webp(octets, largeur):
    from PIL import Image
    im = Image.open(io.BytesIO(octets))
    im.load()
    if getattr(im, "n_frames", 1) > 1: im.seek(0)
    im = im.convert("RGBA") if im.mode in ("P", "PA", "LA", "RGBA", "La") or "transparency" in im.info else im.convert("RGB")
    if im.width > largeur:
        im = im.resize((largeur, round(im.height * largeur / im.width)), Image.LANCZOS)
    o = io.BytesIO()
    im.save(o, "WEBP", quality=80, method=4)
    return o.getvalue()


def main():
    tout = images()
    noms = {}
    for n in tout:
        noms.setdefault(nom_image(n), []).append(n)
    doubles = [v for v in noms.values() if len(v) > 1]
    if doubles: sys.exit(f"deux images auraient le même nom local : {doubles}")
    manquent = [n for n in sorted(tout) if not (DOSSIER / nom_image(n)).exists()]
    if "--orphelines" in sys.argv:
        for p in sorted(DOSSIER.glob("*.webp")):
            if p.name not in noms: print(p.name)
        return
    if "--verifie" in sys.argv:
        for n in manquent: print(f"manque : « {n} » ({nom_image(n)})")
        print(f"{len(tout)} images citées, {len(manquent)} manquent dans img/c/")
        sys.exit(1 if manquent else 0)
    DOSSIER.mkdir(parents=True, exist_ok=True)
    ratees = []
    def une(n):
        cible = DOSSIER / nom_image(n)
        tmp = cible.with_suffix(".tmp")
        tmp.write_bytes(en_webp(telecharge(n, tout[n]), tout[n]))
        tmp.replace(cible)                                       # jamais de copie à moitié écrite
        time.sleep(0.2)
    with concurrent.futures.ThreadPoolExecutor(3) as ex:
        futs = {ex.submit(une, n): n for n in manquent}
        for i, f in enumerate(concurrent.futures.as_completed(futs), 1):
            if f.exception():
                ratees.append(futs[f]); print(f"  échec : « {futs[f]} » ({f.exception()})", flush=True)
            if i % 100 == 0: print(f"{i}/{len(manquent)}", flush=True)
    print(f"{len(manquent) - len(ratees)} copiées, {len(ratees)} échecs, {len(tout) - len(manquent)} déjà là")
    sys.exit(1 if ratees else 0)


if __name__ == "__main__":
    main()
