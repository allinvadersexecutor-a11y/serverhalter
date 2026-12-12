import math
import os
import re
import sys
import threading
import time
import zipfile

sys.path.insert(0, os.path.dirname(os.path.abspath(__file__)))
import selftest as s
import chem_mcp as m
import mejoras as mj
import mejoras2 as mj2
import reacciones as rx
import pruebas2 as p2


def mejorar_world4():
    d = os.path.join(m.ROOT, "world", "datapacks")
    res = []
    for f in sorted(os.listdir(d)):
        if f.endswith(".zip") and f.startswith("chem"):
            src = os.path.join(d, f)
            t1, t2, t3 = src + ".1", src + ".2", src + ".3"
            a = rx.anadir_reacciones(src, t1)
            b = mj.mejorar(t1, t2)
            c = mj2.mejorar2(t2, t3)
            os.replace(t3, src)
            os.remove(t1)
            os.remove(t2)
            res.append([f, len(a), b, c])
    return res


def rcr(cmd):
    last = None
    for _ in range(8):
        try:
            return m.rcon([cmd])[0]["out"]
        except Exception as e:
            last = e
            time.sleep(4)
    raise last


def contar_n(i):
    t = rcr('clear ChemBot minecraft:disc_fragment_5[minecraft:custom_data~{chem:{id:"%s"}}] 0' % i)
    mm = re.search(r"Found (\d+)", t)
    return int(mm.group(1)) if mm else 0


def seq_actual():
    return s.bot("messages", since=0)["resultado"]["seq"]


def mensajes(desde):
    return [x["text"] for x in s.bot("messages", since=desde)["resultado"]["messages"]]


def disparar(n):
    try:
        s.bot("chat", text="/trigger chem_react set %d" % n, wait=1)
    except Exception:
        pass


def disparar_y_leer(n):
    desde = seq_actual()
    disparar(n)
    time.sleep(12)
    return mensajes(desde)[-6:]


def reaccion_n(n, titulo, reac, prod, esp):
    rcr("clear ChemBot")
    for i, c in reac:
        rcr("execute as ChemBot run function chem:give/%s/%s {n:%d}" % (esp[i]["tipo"], esp[i]["stem"], c))
    time.sleep(5)
    desde = seq_actual()
    disparar(n)
    time.sleep(12)
    got = {i: contar_n(i) for i in sorted(set([a for a, _ in reac] + [a for a, _ in prod]))}
    ok = all(got[i] == 0 for i, _ in reac) and all(got[i] == c for i, c in prod)
    msg = [x for x in mensajes(desde) if "ΔH" in x or "Faltan" in x or "Peligro" in x]
    return {"n": n, "titulo": titulo, "ok": ok, "conteos": got, "mensaje": msg[-1][:150] if msg else None}


def run4():
    st = s.step
    st("mem_inicio", s.mem)
    best = s.find_world()
    jar = st("descarga_jar", lambda: m.fetch_jar("1.21.6"))
    if not jar:
        return
    st("setup", lambda: m.t_setup({"server_jar": jar, "properties": {"view-distance": 2, "simulation-distance": 2}}))
    if best:
        st("extraer_mundo", lambda: s.extract_world(best))
    st("rebase", s.rebase_world)
    st("reacciones_y_mejoras", mejorar_world4)
    st("start", lambda: m.t_start({"timeout": 400}))
    if not m.running():
        s.out("servidor_muerto", {"stdout": s.tail(os.path.join(m.ROOT, "stdout.txt"))})
        return
    st("errores_de_carga", p2.errores)
    st("bot_connect", lambda: m.t_bot_connect({}))
    if not m.bot_alive():
        s.out("bot_muerto", {"log": s.tail(os.path.join(m.ROOT, "bot.log"))})
        return
    time.sleep(15)
    st("survival", lambda: rcr("gamemode survival ChemBot"))
    st("entorno_seguro", lambda: [rcr("difficulty peaceful"), rcr("time set day"), rcr("kill @e[type=zombie]")])
    st("give_reactor", lambda: rcr("execute as ChemBot run function chem:give_est/reactor"))
    time.sleep(6)
    pos = st("estado", lambda: s.bot("state")["resultado"])
    st("mano_reactor", lambda: s.bot("hotbar", name="ochre_froglight")["resultado"]["name"])
    if pos:
        p = pos["position"]
        x, y, z = math.floor(p["x"]) + 1, math.floor(p["y"]) - 1, math.floor(p["z"])
        st("colocar", lambda: s.bot("place", x=x, y=y, z=z))
    time.sleep(15)
    d = os.path.join(m.ROOT, "world", "datapacks")
    zp = os.path.join(d, sorted(f for f in os.listdir(d) if f.startswith("chem") and f.endswith(".zip"))[0])
    with zipfile.ZipFile(zp) as z:
        esp = rx.leer_especies({n: z.read(n) for n in z.namelist() if n.startswith(rx.FN + "give/")})
    resumen = []
    for off, (titulo, reac, prod) in enumerate(rx.NUEVAS):
        r = st("reaccion_%d" % (rx.PRIMERA + off), lambda off=off, titulo=titulo, reac=reac, prod=prod: reaccion_n(rx.PRIMERA + off, titulo, reac, prod, esp))
        resumen.append([rx.PRIMERA + off, bool(r and r["ok"])])
    s.out("RESUMEN", resumen)
    st("quepuedo_906", lambda: (rcr("clear ChemBot"), rcr("execute as ChemBot run function chem:give/c/caco3 {n:1}"), rcr("execute as ChemBot run function chem:give/c/hcl {n:2}"), time.sleep(5), disparar_y_leer(906))[4])
    st("errores_finales", p2.errores)
    st("mem_final", s.mem)
    st("parar", lambda: m.t_stop({}))
    s.out("FIN4", {"ok": True})


if __name__ == "__main__":
    if os.environ.get("CHEM_TEST") == "1":
        threading.Thread(target=run4, daemon=True).start()
    m.serve()
