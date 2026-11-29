import json
import re
import sys
import zipfile
from decimal import Decimal, ROUND_HALF_EVEN

FN = "data/chem/function/"
MENOS = "\u2212"


def j(x):
    return json.dumps(x, ensure_ascii=False, separators=(",", ":"))


def sel(i):
    return "minecraft:disc_fragment_5[minecraft:custom_data~{chem:{id:\"%s\"}}]" % i


def leer_especies(files):
    esp = {}
    for ruta, data in files.items():
        mm = re.match(re.escape(FN) + r"give/([ce])/(.+)\.mcfunction$", ruta)
        if not mm:
            continue
        t = data.decode("utf-8")
        ident = re.search(r'custom_data=\{chem:\{(?:[^}]*?)id:"([^"]+)"', t)
        nombre = re.search(r'custom_name=\{"text":"([^"]+)"', t)
        if not (ident and nombre):
            continue
        textos = re.findall(r'\{"text":"([^"]*)"', t)
        formula = next((x[len("Fórmula: "):] for x in textos if x.startswith("Fórmula: ")), ident.group(1))
        masa = next((float(re.search(r"([\d.]+)", x).group(1)) for x in textos if x.startswith("Masa molar")), None)
        comp = next((x[len("Composición: "):] for x in textos if x.startswith("Composición: ")), None)
        hl = next((x for x in textos if x.startswith("ΔHf°")), None)
        hm = re.search(r"([\u2212+\-]?\d+(?:\.\d+)?)\s*kJ", hl) if hl else None
        hf = float(hm.group(1).replace(MENOS, "-")) if hm else (None if hl else 0.0)
        giveline = t.split("\n")[0]
        if giveline.startswith("$"):
            giveline = giveline[1:]
        esp[ident.group(1)] = {"id": ident.group(1), "tipo": mm.group(1), "stem": mm.group(2), "nombre": re.sub(r"\s*\([^)]*\)\s*$", "", nombre.group(1)), "formula": formula, "masa": masa, "comp": comp, "hf": hf, "give": giveline}
    return esp


def masa_atomica(esp):
    return {k: v["masa"] for k, v in esp.items() if v["tipo"] == "e"}


def masa_de(esp, ident, atom):
    e = esp[ident]
    if e["tipo"] == "e":
        return e["masa"]
    tot = 0.0
    for parte in e["comp"].split(" + "):
        mm = re.match(r"(\d+)?\s*(\w+)", parte.strip())
        tot += int(mm.group(1) or 1) * atom[mm.group(2)]
    return tot


def ecuacion(esp, lado):
    return " + ".join((str(c) + " " if c > 1 else "") + esp[i]["formula"] for i, c in lado)


def delta(esp, reac, prod):
    for i, c in reac + prod:
        assert esp[i]["hf"] is not None, i
    s = sum(c * esp[i]["hf"] for i, c in prod) - sum(c * esp[i]["hf"] for i, c in reac)
    return round(s, 1)


def fmt_dh(d):
    return ("%s%.1f" % (MENOS if d < 0 else "+", abs(d)))


def gen(esp, n, titulo, reac, prod):
    k = "%03d" % n
    atom = masa_atomica(esp)
    dh = delta(esp, reac, prod)
    D = int(Decimal(str(abs(dh))).quantize(Decimal("1"), rounding=ROUND_HALF_EVEN))
    eq = ecuacion(esp, reac) + " \u2192 " + ecuacion(esp, prod)
    cab = "[Chem] "
    pre = ["", {"text": cab, "color": "aqua"}]
    r = []
    r.append("execute unless entity @e[type=interaction,tag=chemx9a41_reactor,distance=..6] run return run tellraw @s " + j(pre + [{"text": "Necesitas estar a menos de 6 bloques de: Reactor químico.", "color": "red"}]))
    for i, c in reac:
        r.append("execute store result score @s chem_t run clear @s %s 0" % sel(i))
        r.append("execute unless score @s chem_t matches %d.. run return run tellraw @s %s" % (c, j(pre + [{"text": "Faltan reactivos: necesitas %d mol de %s (tienes " % (c, esp[i]["formula"]), "color": "red"}, {"score": {"name": "@s", "objective": "chem_t"}, "color": "yellow"}, {"text": ").", "color": "red"}])))
    r += ["scoreboard players set @s chem_u 0", "scoreboard players operation @s chem_t = @s chem_e", "scoreboard players add @s chem_t %d" % D,
          "execute if score @s chem_t matches 3001.. run scoreboard players set @s chem_u 1",
          "execute if score @s chem_u matches 1 unless score @s chem_w matches %d run return run function chem:aviso/%s" % (n, k),
          "execute if score @s chem_u matches 1 run scoreboard players set @s chem_b 0", "scoreboard players set @s chem_w 0", "scoreboard players add @s chem_n 1"]
    for i, c in reac:
        r.append("clear @s %s %d" % (sel(i), c))
    for i, c in prod:
        r.append(esp[i]["give"].replace("$(n)", str(c)))
    r += ["scoreboard players add @s chem_e %d" % D, "function chem:calor",
          "execute if score @s chem_n matches 1 run tellraw @s " + j(pre + [{"text": titulo + ": ", "color": "green", "bold": True}, {"text": eq, "color": "white"}, {"text": "  \u0394H = %s kJ (exotérmica)" % fmt_dh(dh), "color": "gold"}]),
          "execute if score @s chem_n matches 1 run particle minecraft:flame ~ ~1 ~ 0.3 0.4 0.3 0.02 12",
          "execute if score @s chem_n matches 1 run playsound minecraft:block.fire.extinguish player @s ~ ~ ~ 0.4 1.2",
          "execute if score @s chem_b matches 1.. run return run function chem:rep/%s" % k, "function chem:lote_fin", ""]
    c_ = ["execute unless entity @e[type=interaction,tag=chemx9a41_reactor,distance=..6] run return 0", "scoreboard players set @s chem_u 0"]
    for i, c in reac:
        c_.append("execute if items entity @s weapon.mainhand %s run scoreboard players set @s chem_u 1" % sel(i))
    c_.append("execute if score @s chem_h matches 1 unless score @s chem_u matches 1 run return 0")
    for i, c in reac:
        c_.append("execute store result score @s chem_t run clear @s %s 0" % sel(i))
        c_.append("execute unless score @s chem_t matches %d.. run return 0" % c)
    c_ += ["return 1", ""]
    rep = ["scoreboard players remove @s chem_b 1", "scoreboard players set @s chem_h 0", "execute if function chem:c/%s run return run function chem:r/%s" % (k, k), "function chem:lote_fin", ""]
    av = ["function chem:lote_fin", "scoreboard players set @s chem_w %d" % n, "scoreboard players set @s chem_wt 100", "tellraw @s " + j(pre + [{"text": "\u26a0 Peligro: puede subir tu reserva por encima de 3000 kJ y quemarte (+%d kJ). Haz clic otra vez en 5 segundos para confirmar." % D, "color": "gold", "bold": True}]), ""]
    masa = sum(c * masa_de(esp, i, atom) for i, c in reac)
    an = ["scoreboard players set @s chem_h 0"]
    for i, c in reac:
        an.append("execute if items entity @s weapon.mainhand %s run scoreboard players set @s chem_h 1" % sel(i))
    an += ["execute unless score @s chem_h matches 1 run return 0", "scoreboard players set @s chem_u 9999"]
    for i, c in reac:
        an.append("execute store result score @s chem_c run clear @s %s 0" % sel(i))
        an.append("scoreboard players operation @s chem_t = @s chem_c")
        if c > 1:
            an.append("scoreboard players operation @s chem_t /= #%d chemx9a41_v" % c)
        an.append("scoreboard players operation @s chem_u < @s chem_t")
    an.append("execute unless score @s chem_u matches 1.. run return 0")
    an.append("tellraw @s " + j(pre + [{"text": eq + "  ", "color": "white"}, {"text": "\u00b7 veces posibles: \u00d7", "color": "gray"}, {"score": {"name": "@s", "objective": "chem_u"}, "color": "yellow"}, {"text": "  \u00b7 masa por vez: %s g (reactivos = productos)" % ("%.3f" % masa).rstrip("0").rstrip("."), "color": "gray"}]))
    for i, c in reac:
        an.append("execute store result score @s chem_c run clear @s %s 0" % sel(i))
        an.append("scoreboard players operation @s chem_t = @s chem_c")
        if c > 1:
            an.append("scoreboard players operation @s chem_t /= #%d chemx9a41_v" % c)
        an.append("execute if score @s chem_t = @s chem_u run tellraw @s " + j(["", {"text": "      limita: ", "color": "gold"}, {"text": esp[i]["nombre"] + " ", "color": "white"}, {"text": "(tienes ", "color": "gray"}, {"score": {"name": "@s", "objective": "chem_c"}, "color": "yellow"}, {"text": ", hacen falta %d por vez)" % c, "color": "gray"}]))
    an += ["scoreboard players add @s chem_n 1", ""]
    cat = "tellraw @s " + j(["", {"text": "[%d] " % n, "color": "gray", "hover_event": {"action": "show_text", "value": {"text": "%s\nΔH = %s kJ\nEstación: Reactor químico" % (titulo, fmt_dh(dh))}}, "click_event": {"action": "run_command", "command": "/trigger chem_react set %d" % n}}, {"text": eq, "color": "white", "hover_event": {"action": "show_text", "value": {"text": "Clic para ejecutar (debes tener los reactivos)"}}, "click_event": {"action": "run_command", "command": "/trigger chem_react set %d" % n}}, {"text": "  %s kJ" % fmt_dh(dh), "color": "gold"}])
    return {"r/%s" % k: "\n".join(r), "c/%s" % k: "\n".join(c_), "rep/%s" % k: "\n".join(rep), "aviso/%s" % k: "\n".join(av), "an/%s" % k: "\n".join(an), "cat": cat, "dh": dh}


def spec_existente(files, esp, n):
    k = "%03d" % n
    t = files[FN + "r/%s.mcfunction" % k].decode("utf-8").split("\n")
    reac = []
    for l in t:
        mm = re.match(r'clear @s minecraft:disc_fragment_5\[minecraft:custom_data~\{chem:\{id:"([^"]+)"\}\}\] (\d+)$', l)
        if mm:
            reac.append((mm.group(1), int(mm.group(2))))
    prod = []
    for l in t:
        if l.startswith("give @s"):
            ident = re.search(r'custom_data=\{chem:\{(?:[^}]*?)id:"([^"]+)"', l).group(1)
            prod.append((ident, int(l.rsplit("] ", 1)[1])))
    titulo = None
    for l in t:
        if "chem_n matches 1 run tellraw @s" in l:
            a = json.loads(l.split("run tellraw @s ", 1)[1])
            if len(a) >= 4 and "\u2192" in a[3].get("text", ""):
                titulo = a[2]["text"].rstrip(": ")
                break
    return titulo, reac, prod


NUEVAS = [
    ("Caliza + ácido clorhídrico", [("CaCO3", 1), ("HCl", 2)], [("CaCl2", 1), ("H2O", 1), ("CO2", 1)]),
    ("Carbonato de sodio + ácido clorhídrico", [("Na2CO3", 1), ("HCl", 2)], [("NaCl", 2), ("H2O", 1), ("CO2", 1)]),
    ("Bicarbonato + ácido clorhídrico", [("NaHCO3", 1), ("HCl", 1)], [("NaCl", 1), ("H2O", 1), ("CO2", 1)]),
    ("Neutralización de la cal apagada", [("Ca(OH)2", 1), ("HCl", 2)], [("CaCl2", 1), ("H2O", 2)]),
    ("Óxido de cobre + ácido clorhídrico", [("CuO", 1), ("HCl", 2)], [("CuCl2", 1), ("H2O", 1)]),
    ("Óxido de zinc + ácido clorhídrico", [("ZnO", 1), ("HCl", 2)], [("ZnCl2", 1), ("H2O", 1)]),
    ("Herrumbre + ácido clorhídrico", [("Fe2O3", 1), ("HCl", 6)], [("FeCl3", 2), ("H2O", 3)]),
    ("Magnesia + ácido clorhídrico", [("MgO", 1), ("HCl", 2)], [("MgCl2", 1), ("H2O", 1)]),
    ("Magnesio + ácido clorhídrico", [("Mg", 1), ("HCl", 2)], [("MgCl2", 1), ("H2", 1)]),
    ("Calcio + ácido clorhídrico", [("Ca", 1), ("HCl", 2)], [("CaCl2", 1), ("H2", 1)]),
    ("Sodio + agua", [("Na", 2), ("H2O", 2)], [("NaOH", 2), ("H2", 1)]),
    ("Óxido de sodio + agua", [("Na2O", 1), ("H2O", 1)], [("NaOH", 2)]),
    ("Precipitación del carbonato de calcio", [("CaCl2", 1), ("Na2CO3", 1)], [("CaCO3", 1), ("NaCl", 2)]),
]
PRIMERA = 104


def atomos(esp, i):
    e = esp[i]
    if e["tipo"] == "e":
        return {i: 1}
    r = {}
    for parte in e["comp"].split(" + "):
        mm = re.match(r"(\d+)?\s*(\w+)", parte.strip())
        r[mm.group(2)] = r.get(mm.group(2), 0) + int(mm.group(1) or 1)
    return r


def lado(esp, ls):
    t = {}
    for i, c in ls:
        for a, k in atomos(esp, i).items():
            t[a] = t.get(a, 0) + k * c
    return t


def insertar_despues(files, ruta, patron, nuevas):
    L = files[ruta].decode("utf-8").split("\n")
    k = max(n for n, l in enumerate(L) if patron in l)
    L[k + 1:k + 1] = nuevas
    files[ruta] = "\n".join(L).encode("utf-8")


def anadir_reacciones(src, dst):
    with zipfile.ZipFile(src) as z:
        orden = [i.filename for i in z.infolist() if not i.is_dir()]
        files = {n: z.read(n) for n in orden}
    esp = leer_especies(files)
    nuevos_auto, nuevos_disp, nuevos_an, nuevos_cat = [], [], [], []
    res = []
    for off, (titulo, reac, prod) in enumerate(NUEVAS):
        n = PRIMERA + off
        k = "%03d" % n
        assert FN + "r/%s.mcfunction" % k not in files, k
        assert lado(esp, reac) == lado(esp, prod), (titulo, lado(esp, reac), lado(esp, prod))
        g = gen(esp, n, titulo, reac, prod)
        for clave in ("r", "c", "rep", "aviso", "an"):
            files[FN + "%s/%s.mcfunction" % (clave, k)] = (g["%s/%s" % (clave, k)] + ("" if g["%s/%s" % (clave, k)].endswith("\n") else "")).encode("utf-8")
        nuevos_auto.append("execute if function chem:c/%s run return run function chem:r/%s" % (k, k))
        nuevos_disp.append("execute if score @s chem_react matches %d run function chem:r/%s" % (n, k))
        nuevos_an.append("function chem:an/%s" % k)
        nuevos_cat.append(g["cat"])
        res.append([n, titulo, g["dh"]])
    insertar_despues(files, FN + "auto.mcfunction", "function chem:r/103", nuevos_auto)
    insertar_despues(files, FN + "dispatch.mcfunction", "matches 103 run function chem:r/103", nuevos_disp)
    insertar_despues(files, FN + "analisis.mcfunction", "function chem:an/103", nuevos_an)
    insertar_despues(files, FN + "catalog.mcfunction", '"[103] "', nuevos_cat)
    d = files[FN + "debug.mcfunction"].decode("utf-8")
    assert "reacciones: 103" in d
    files[FN + "debug.mcfunction"] = d.replace("reacciones: 103", "reacciones: %d" % (PRIMERA - 1 + len(NUEVAS))).encode("utf-8")
    nuevos = [n for n in files if n not in orden]
    with zipfile.ZipFile(dst, "w", zipfile.ZIP_DEFLATED) as zo:
        for n in orden + sorted(nuevos):
            zo.writestr(n, files[n])
    return res
