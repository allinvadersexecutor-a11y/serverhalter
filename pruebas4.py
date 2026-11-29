import math
import os
import sys
import threading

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


def contar(ids):
    r = {}
    for i in ids:
        r[i] = s.rc('clear ChemBot minecraft:disc_fragment_5[minecraft:custom_data~{chem:{id:"%s"}}] 0' % i)[:60]
    return r


def reaccion(n, gives, ids):
    s.rc("clear ChemBot")
    for g in gives:
        s.rc("execute as ChemBot run function chem:give/%s" % g)
    s.bot("wait", ticks=100)
    msgs = s.bot("chat", text="/trigger chem_react set %d" % n, wait=140)["mensajes_nuevos"]
    return {"mensajes": [x["text"] for x in msgs][-3:], "conteos": contar(ids)}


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
    st("datapacks", lambda: s.rc("datapack list"))
    st("bot_connect", lambda: m.t_bot_connect({}))
    if not m.bot_alive():
        s.out("bot_muerto", {"log": s.tail(os.path.join(m.ROOT, "bot.log"))})
        return
    st("asentar", lambda: s.bot("wait", ticks=300))
    st("survival", lambda: s.rc("gamemode survival ChemBot"))
    st("entorno_seguro", lambda: [s.rc("difficulty peaceful"), s.rc("time set day"), s.rc("kill @e[type=zombie]")])
    st("give_reactor", lambda: s.rc("execute as ChemBot run function chem:give_est/reactor"))
    st("esperar_give", lambda: s.bot("wait", ticks=100))
    pos = st("estado", lambda: s.bot("state")["resultado"])
    st("mano_reactor", lambda: s.bot("hotbar", name="ochre_froglight")["resultado"]["name"])
    if pos:
        p = pos["position"]
        x, y, z = math.floor(p["x"]) + 1, math.floor(p["y"]) - 1, math.floor(p["z"])
        st("colocar", lambda: s.bot("place", x=x, y=y, z=z))
    st("esperar_colocacion", lambda: s.bot("wait", ticks=300))
    st("r104_caliza_hcl", lambda: reaccion(104, ["c/caco3 {n:1}", "c/hcl {n:2}"], ["CaCO3", "HCl", "CaCl2", "H2O", "CO2"]))
    st("r112_mg_hcl", lambda: reaccion(112, ["e/mg {n:1}", "c/hcl {n:2}"], ["Mg", "HCl", "MgCl2", "H2"]))
    st("r116_precipitacion", lambda: reaccion(116, ["c/cacl2 {n:1}", "c/na2co3 {n:1}"], ["CaCl2", "Na2CO3", "CaCO3", "NaCl"]))
    st("r114_sodio_agua", lambda: reaccion(114, ["e/na {n:2}", "c/h2o {n:2}"], ["Na", "H2O", "NaOH", "H2"]))
    st("faltan_reactivos", lambda: reaccion(104, ["c/caco3 {n:1}"], ["CaCO3", "CaCl2"]))
    st("quepuedo_906", lambda: (s.rc("clear ChemBot"), s.rc("execute as ChemBot run function chem:give/c/caco3 {n:1}"), s.rc("execute as ChemBot run function chem:give/c/hcl {n:2}"), s.bot("wait", ticks=100), [x["text"] for x in s.bot("chat", text="/trigger chem_react set 906", wait=140)["mensajes_nuevos"]][-4:])[4])
    st("analisis_910", lambda: (s.bot("hotbar", match='"CaCO3"'), [x["text"] for x in s.bot("chat", text="/trigger chem_react set 910", wait=140)["mensajes_nuevos"]][-4:])[1])
    st("debug_999", lambda: [x["text"] for x in s.bot("chat", text="/trigger chem_react set 999", wait=140)["mensajes_nuevos"]][-8:])
    st("errores_finales", p2.errores)
    st("mem_final", s.mem)
    st("parar", lambda: m.t_stop({}))
    s.out("FIN4", {"ok": True})


if __name__ == "__main__":
    if os.environ.get("CHEM_TEST") == "1":
        threading.Thread(target=run4, daemon=True).start()
    m.serve()
