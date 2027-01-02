"""Descarga partidos y clasificaciones de football-data.org y deja futbol.json para la app."""
import http.client, io, urllib.error, json, os, sys, time, urllib.request, datetime as dt

import re
_bruto = os.environ.get("FOOTBALL_KEY", "")
_hex = re.search(r"(?<![0-9a-fA-F])[0-9a-fA-F]{32}(?![0-9a-fA-F])", _bruto)
KEY = _hex.group(0) if _hex else _bruto.strip()
# Solo la forma, nunca el contenido (el registro es público)
print("Clave guardada:", len(_bruto), "caracteres;", "tiene forma de clave" if _hex else "NO tiene forma de clave (deben ser 32 letras y números)")
COMPETICIONES = [("PD", "España", "Primera División"), ("PL", "Inglaterra", "Premier League"), ("ELC", "Inglaterra", "Championship"),
                 ("SA", "Italia", "Serie A"), ("BL1", "Alemania", "Bundesliga"), ("FL1", "Francia", "Ligue 1"),
                 ("DED", "Países Bajos", "Eredivisie"), ("PPL", "Portugal", "Primeira Liga"), ("BSA", "Brasil", "Série A"),
                 ("CL", "Europa", "Champions League")]

def pide(ruta):
    time.sleep(7)  # el plan gratuito admite 10 consultas por minuto
    # http.client respeta las mayúsculas de la cabecera; urllib las cambiaba
    c = http.client.HTTPSConnection("api.football-data.org", timeout=30)
    try:
        c.request("GET", "/v4" + ruta, headers={"X-Auth-Token": KEY, "User-Agent": "TuTele-IA/1.0", "Accept": "application/json"})
        r = c.getresponse()
        cuerpo = r.read()
        if r.status != 200:
            raise urllib.error.HTTPError(ruta, r.status, r.reason, r.headers, io.BytesIO(cuerpo))
        return json.loads(cuerpo)
    finally:
        c.close()

def equipo(t): return t.get("shortName") or t.get("name") or "Por decidir"

def partidos(d):
    out = []
    for m in d.get("matches", []):
        s = (m.get("score") or {}).get("fullTime") or {}
        out.append({"t": m["utcDate"], "l": equipo(m["homeTeam"]), "v": equipo(m["awayTeam"]), "e": m.get("status", ""),
                    "gl": s.get("home"), "gv": s.get("away")})
    return out

def tabla(d):
    out = []
    for s in d.get("standings", []):
        if s.get("type") != "TOTAL": continue
        for f in s.get("table", []):
            out.append({"p": f["position"], "n": equipo(f["team"]), "j": f["playedGames"], "g": f["won"], "e": f["draw"],
                        "d": f["lost"], "dg": f["goalDifference"], "pts": f["points"], "grupo": s.get("group") or ""})
    return out

def main():
    if not KEY: sys.exit("Falta el secreto FOOTBALL_KEY")
    hoy = dt.date.today()
    rango = "?dateFrom=%s&dateTo=%s" % (hoy - dt.timedelta(days=4), hoy + dt.timedelta(days=30))
    ligas, fallos = [], 0
    try:  # la copia anterior: si hoy falla una consulta, no se pierde lo que ya había
        with urllib.request.urlopen("https://raw.githubusercontent.com/%s/datos/futbol.json" % os.environ.get("GITHUB_REPOSITORY", ""), timeout=20) as r:
            antes = {l["id"]: l for l in json.load(r)["ligas"]}
    except Exception: antes = {}
    for code, pais, nombre in COMPETICIONES:
        liga = {"id": code, "pais": pais, "nombre": nombre, "partidos": [], "tabla": []}
        for clave, ruta, lee in (("partidos", "/matches" + rango, partidos), ("tabla", "/standings", tabla)):
            try: liga[clave] = lee(pide("/competitions/" + code + ruta))
            except Exception as e:
                liga[clave] = antes.get(code, {}).get(clave, [])
                fallos += 1
                motivo = e.read().decode("utf-8", "replace")[:200] if hasattr(e, "read") else str(e)[:200]
                print(code, clave, type(e).__name__, getattr(e, "code", ""), motivo.replace(KEY, "***"))
                if getattr(e, "code", 0) in (400, 401) and "token" in motivo.lower(): sys.exit("La clave FOOTBALL_KEY no es válida")
        ligas.append(liga)
    if fallos > len(COMPETICIONES): sys.exit("Demasiados fallos: se deja el archivo anterior")
    principales = sum(len(l["partidos"]) for l in ligas)
    try:  # las secundarias van siempre detrás y nunca tumban la tarea
        import extra
        ligas += extra.competiciones()
    except Exception as e: print("secundarias", type(e).__name__)
    json.dump({"actualizado": dt.datetime.now(dt.timezone.utc).strftime("%Y-%m-%dT%H:%M:%SZ"),
               "credito": "Football data provided by the Football-Data.org API", "ligas": ligas},
              open("futbol.json", "w", encoding="utf-8"), ensure_ascii=False, separators=(",", ":"))
    print("principales:", principales, "· partidos:", sum(len(l["partidos"]) for l in ligas), "filas:", sum(len(l["tabla"]) for l in ligas))

main()
