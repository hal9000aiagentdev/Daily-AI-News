#!/usr/bin/env python3
"""Crea notizie.json dai dati scaricati dal database della pagina.

Uso: python3 -I strumenti/genera_notizie.py --news N --sintesi S --fonti F --config C [--uscita notizie.json]

Ogni ingresso è un file (JSON, oppure un documento JSON per riga) o una cartella
con più file, per esempio uno per documento o uno per pagina di risultati. Nel risultato finiscono SOLO i campi elencati qui
sotto: ogni altra cosa viene scartata, perché questa repo è pubblica.
Se qualcosa non torna lo script si ferma e non tocca il file esistente.
"""
import argparse, json, os, pathlib, sys

CAMPI_NEWS = ["id", "title", "url", "source", "date", "category", "impact", "judgment",
              "summary", "breaking", "related", "addedAt"]
CAMPI_SINTESI = ["id", "text", "origin", "sources"]
CAMPI_FONTE = ["name", "kind"]
VIETATI = {"inbox", "paper", "note", "users", "data"}


def stop(msg):
    sys.exit("ERRORE: " + msg + " notizie.json non è stato modificato.")


def documenti(valore, id_file=None):
    """Riporta ogni formato di scaricamento a un elenco di documenti con il loro id."""
    if isinstance(valore, list):
        return [d for v in valore for d in documenti(v)]
    if not isinstance(valore, dict):
        return []
    for chiave in ("documents", "docs"):
        if isinstance(valore.get(chiave), list):
            return documenti(valore[chiave])
    if isinstance(valore.get("data"), dict):
        return [{"id": valore.get("id") or id_file, **valore["data"]}]
    return [{"id": id_file, **valore}]


def leggi(percorso):
    p = pathlib.Path(percorso)
    if not p.exists():
        stop(f"non trovo {p}.")
    if p.stem.lower() in VIETATI:
        stop(f"{p.name} non può essere esportato.")
    tutti = []
    for f in sorted(x for x in p.rglob("*") if x.is_file()) if p.is_dir() else [p]:
        testo = f.read_text(encoding="utf-8")
        try:
            tutti += documenti(json.loads(testo), f.stem)
        except json.JSONDecodeError:
            try:
                for riga in testo.splitlines():
                    if riga.strip():
                        tutti += documenti(json.loads(riga))
            except json.JSONDecodeError as e:
                stop(f"{f.name} non è JSON valido ({e}).")
    return tutti


def solo(doc, campi):
    return {c: doc[c] for c in campi if c in doc}


def main():
    a = argparse.ArgumentParser()
    for n in ("news", "sintesi", "fonti", "config"):
        a.add_argument("--" + n, required=True)
    a.add_argument("--uscita", default=str(pathlib.Path(__file__).resolve().parent.parent / "notizie.json"))
    a = a.parse_args()

    news = {}
    for d in leggi(a.news):
        if not (d.get("id") and d.get("title") and d.get("date")):
            stop(f"notizia incompleta: {d.get('id')}.")
        if not str(d.get("url", "")).startswith("https://"):
            stop(f"link non https nella notizia {d['id']}.")
        news[d["id"]] = solo(d, CAMPI_NEWS)
    if not news:
        stop("nessuna notizia letta.")

    sintesi = []
    for d in leggi(a.sintesi):
        if d.get("text") and d.get("id") in news:
            s = solo(d, CAMPI_SINTESI)
            s["sources"] = [solo(f, ["title", "url"]) for f in d.get("sources") or []]
            sintesi.append(s)

    fonti = [solo(d, CAMPI_FONTE) for d in leggi(a.fonti) if d.get("name") and d.get("enabled") is not False]
    config = next((d for d in leggi(a.config) if d.get("siteName") or d.get("categories")), None)
    if not fonti or not config:
        stop("mancano le fonti o la configurazione.")

    uscita = pathlib.Path(a.uscita)
    if uscita.exists():
        prima = len(json.loads(uscita.read_text(encoding="utf-8")).get("news", []))
        if len(news) < prima * 0.9:
            stop(f"le notizie sono scese da {prima} a {len(news)}: lettura incompleta?")

    riga = lambda v: json.dumps(v, ensure_ascii=False, separators=(",", ":"))
    elenco = lambda l: "[\n" + ",\n".join(map(riga, l)) + "\n]"
    ordinate = sorted(news.values(), key=lambda n: n["id"])
    ordinate.sort(key=lambda n: n["date"], reverse=True)
    testo = ('{\n"siteName":' + riga(config.get("siteName") or "Daily AI News")
             + ',\n"categories":' + riga(config.get("categories") or [])
             + ',\n"fonti":' + elenco(sorted(fonti, key=lambda f: f["name"]))
             + ',\n"sintesi":' + elenco(sorted(sintesi, key=lambda s: s["id"]))
             + ',\n"news":' + elenco(ordinate) + "\n}\n")
    json.loads(testo)
    tmp = uscita.with_suffix(".tmp")
    tmp.write_text(testo, encoding="utf-8")
    os.replace(tmp, uscita)
    print(f"OK: {len(news)} notizie, {len(sintesi)} sintesi, {len(fonti)} fonti -> {uscita}")


if __name__ == "__main__":
    main()
