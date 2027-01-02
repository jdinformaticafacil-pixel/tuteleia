"""Competiciones SECUNDARIAS desde ESPN (sin clave, no es un servicio oficial). La fuente principal es football-data.org.
Si algo de aquí falla, se omite la competición y no afecta a las demás."""
import datetime as dt, json, urllib.request

BASE = "https://site.api.espn.com/apis/"
COMPETICIONES = [("uefa.europa", "Europa", "Europa League"), ("uefa.europa.conf", "Europa", "Conference League"),
                 ("esp.copa_del_rey", "España", "Copa del Rey")]

def pide(ruta):
    req = urllib.request.Request(BASE + ruta, headers={"User-Agent": "TuTele-IA/1.0"})
    with urllib.request.urlopen(req, timeout=30) as r:
        return json.load(r)

def equipo(c):
    t = c.get("team") or {}
    return t.get("shortDisplayName") or t.get("displayName") or "Por decidir"

def partidos(d):
    out = []
    for e in d.get("events", []):
        comp = e["competitions"][0]
        lados = {c.get("homeAway"): c for c in comp.get("competitors", [])}
        if "home" not in lados or "away" not in lados: continue
        estado = (e.get("status") or comp.get("status") or {}).get("type") or {}
        nombre, fase = estado.get("name", ""), estado.get("state", "pre")
        if "POSTPONED" in nombre or "CANCEL" in nombre: situacion = "POSTPONED"
        else: situacion = {"post": "FINISHED", "in": "IN_PLAY"}.get(fase, "TIMED")
        goles = lambda c: int(c["score"]) if fase != "pre" and str(c.get("score", "")).isdigit() else None
        fecha = e["date"].replace("Z", "")
        if len(fecha) == 16: fecha += ":00"
        out.append({"t": fecha + "Z", "l": equipo(lados["home"]), "v": equipo(lados["away"]), "e": situacion,
                    "gl": goles(lados["home"]), "gv": goles(lados["away"])})
    return sorted(out, key=lambda p: p["t"])

def tabla(d):
    out = []
    grupos = d.get("children", [])
    for g in grupos:
        for f in (g.get("standings") or {}).get("entries", []):
            s = {x.get("name"): x.get("value") for x in f.get("stats", [])}
            n = lambda k: int(s.get(k) or 0)
            out.append({"p": n("rank"), "n": equipo(f), "j": n("gamesPlayed"), "g": n("wins"), "e": n("ties"), "d": n("losses"),
                        "dg": n("pointDifferential"), "pts": n("points"), "grupo": g.get("name", "") if len(grupos) > 1 else ""})
    return sorted(out, key=lambda f: (f["grupo"], f["p"]))

def calendario(slug, hoy):
    """Prueba varias formas de pedir las fechas: el servicio no admite las mismas en todas las competiciones."""
    ruta = "site/v2/sports/soccer/%s/scoreboard" % slug
    ini, fin = hoy - dt.timedelta(days=4), hoy + dt.timedelta(days=30)
    meses = sorted({(ini + dt.timedelta(days=i)).strftime("%Y%m") for i in range((fin - ini).days + 1)})
    for forma, consultas in (("rango", ["?dates=%s-%s" % (ini.strftime("%Y%m%d"), fin.strftime("%Y%m%d"))]),
                             ("meses", ["?dates=" + m for m in meses]), ("actual", [""])):
        hallados, errores = [], 0
        for q in consultas:
            try: hallados += partidos(pide(ruta + q))
            except Exception as e:
                errores += 1
                print(slug, forma, q, getattr(e, "code", type(e).__name__))
        desde = ini.isoformat()
        hallados = sorted({(p["t"], p["l"], p["v"]): p for p in hallados if p["t"][:10] >= desde}.values(), key=lambda p: p["t"])
        if hallados or not errores: print(slug, "forma:", forma); return hallados
    return []

def competiciones():
    hoy = dt.date.today()
    out = []
    for slug, pais, nombre in COMPETICIONES:
        liga = {"id": slug, "pais": pais, "nombre": nombre, "secundaria": True, "partidos": [], "tabla": []}
        try: liga["partidos"] = calendario(slug, hoy)
        except Exception as e: print(slug, "partidos", type(e).__name__)
        try: liga["tabla"] = tabla(pide("v2/sports/soccer/%s/standings" % slug))
        except Exception as e: print(slug, "tabla", type(e).__name__, getattr(e, "code", ""))
        print("secundaria", slug, "partidos:", len(liga["partidos"]), "tabla:", len(liga["tabla"]))
        if liga["partidos"] or liga["tabla"]: out.append(liga)
    return out
