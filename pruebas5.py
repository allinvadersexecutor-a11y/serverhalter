import math
import os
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
import estaciones as es
import pruebas2 as p2
import pruebas4 as p4


def mejorar_world5():
    d = os.path.join(m.ROOT, "world", "datapacks")
    res = []
    for f in sorted(os.listdir(d)):
        if f.endswith(".zip") and f.startswith("chem"):
            src = os.path.join(d, f)
            t1, t2, t3, t4 = src + ".1", src + ".2", src + ".3", src + ".4"
            a = rx.anadir_reacciones(src, t1)
            b = es.anadir_estaciones(t1, t2)
            c = mj.mejorar(t2, t3)
            e = mj2.mejorar2(t3, t4)
            os.replace(t4, src)
            for t in (t1, t2, t3):
                os.remove(t)
            res.append([f, len(a), len(b), c, e])
    return res


def colocar(match, dx, dz, pos):
    p = pos["position"]
    s.bot("hotbar", match=match)
    x, y, z = math.floor(p["x"]) + dx, math.floor(p["y"]) - 1, math.floor(p["z"]) + dz
    s.bot("place", x=x, y=y, z=z)
    time.sleep(10)
    return [x, y, z]


def probar(n, est, titulo, reac, prod, gas, dh, esp):
    p4.rcr("effect give ChemBot minecraft:instant_health 1 10")
    p4.rcr("effect clear ChemBot minecraft:weakness")
    p4.rcr("scoreboard players set ChemBot chem_e %d" % (3000 if dh > 0 else 0))
    p4.rcr("clear ChemBot")
    for i, c in reac:
        p4.rcr("execute as ChemBot run function chem:give/%s/%s {n:%d}" % (esp[i]["tipo"], esp[i]["stem"], c))
    time.sleep(5)
    desde = p4.seq_actual()
    p4.disparar(n)
    if gas or (dh < 0 and abs(dh) > 3000):
        time.sleep(5)
        p4.disparar(n)
    time.sleep(12)
    got = {i: p4.contar_n(i) for i in sorted(set([a for a, _ in reac] + [a for a, _ in prod]))}
    ok = all(got[i] == 0 for i, _ in reac) and all(got[i] == c for i, c in prod)
    msg = [x for x in p4.mensajes(desde) if "ΔH" in x or "Faltan" in x or "Peligro" in x or "endotérmica" in x]
    p4.rcr("kill @e[type=marker,tag=chemx9a41_gas]")
    return {"n": n, "est": est, "ok": ok, "conteos": got, "mensaje": [x[:130] for x in msg][-2:]}


def diag():
    j = m.proc
    return {"vivo": m.running(), "retorno": (j.poll() if j else None), "mem": s.mem(), "stdout": s.tail(os.path.join(m.ROOT, "stdout.txt"), 600), "log": s.tail(os.path.join(m.ROOT, "logs", "latest.log"), 900)}


def run5():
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
    st("pipeline", mejorar_world5)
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
    st("survival", lambda: p4.rcr("gamemode survival ChemBot"))
    st("entorno_seguro", lambda: [p4.rcr("difficulty peaceful"), p4.rcr("time set day"), p4.rcr("kill @e[type=zombie]"), p4.rcr("effect give ChemBot minecraft:resistance 99999 4 true"), p4.rcr("item replace entity ChemBot armor.head with minecraft:leather_helmet")])
    for est in ("horno", "electrolizador", "celda"):
        st("give_" + est, lambda est=est: p4.rcr("execute as ChemBot run function chem:give_est/%s" % est))
    time.sleep(6)
    pos = st("estado", lambda: s.bot("state")["resultado"])
    if pos:
        for est, dx, dz in (("horno", 1, 0), ("electrolizador", -1, 0), ("celda", 0, 1)):
            st("colocar_" + est, lambda est=est, dx=dx, dz=dz: colocar(est, dx, dz, pos))
    st("entidades", p2.cerca)
    st("diag_tras_estaciones", diag)
    d = os.path.join(m.ROOT, "world", "datapacks")
    zp = os.path.join(d, sorted(f for f in os.listdir(d) if f.startswith("chem") and f.endswith(".zip"))[0])
    with zipfile.ZipFile(zp) as z:
        esp = rx.leer_especies({n: z.read(n) for n in z.namelist() if n.startswith(rx.FN + "give/")})
    resumen = []
    for off, (est, titulo, reac, prod, cat, gas) in enumerate(es.NUEVAS2):
        n = es.PRIMERA2 + off
        if not m.running():
            s.out("servidor_muerto_en_reaccion", {"n": n})
            break
        dh = rx.delta(esp, reac, prod)
        r = st("reaccion_%d" % n, lambda n=n, est=est, titulo=titulo, reac=reac, prod=prod, gas=gas, dh=dh: probar(n, est, titulo, reac, prod, gas, dh, esp))
        resumen.append([n, est, bool(r and r["ok"])])
        if r is None:
            st("diag_fallo_%d" % n, diag)
    s.out("RESUMEN", resumen)
    st("debug_999", lambda: p4.disparar_y_leer(999))
    st("errores_finales", p2.errores)
    st("mem_final", s.mem)
    st("parar", lambda: m.t_stop({}))
    s.out("FIN5", {"ok": True})


if __name__ == "__main__":
    if os.environ.get("CHEM_TEST") == "1":
        threading.Thread(target=run5, daemon=True).start()
    m.serve()
