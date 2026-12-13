import json
import re
from decimal import Decimal, ROUND_HALF_EVEN

import reacciones as R

j = R.j
sel = R.sel
EST = {"reactor": "Reactor químico", "horno": "Horno de alta temperatura", "electrolizador": "Electrolizador", "celda": "Celda galvánica"}
GASES = {}


def cargar_gases(tx):
    for ruta, t in tx.items():
        if not re.match(re.escape(R.FN) + r"r/\d+\.mcfunction$", ruta):
            continue
        g = re.search(r"gas_(\w+)\"", t.replace("\\\"", "\""))
        mm = re.search(r"chem_u (\d+)\nexecute if predicate chem:cielo", t)
        nm = re.search(r"Gas t\u00f3xico liberado: ([^.]+)\.", t)
        if g and mm and nm:
            GASES[g.group(1)] = (nm.group(1), int(mm.group(1)))


def redondeo(x):
    return int(Decimal(str(abs(x))).quantize(Decimal("1"), rounding=ROUND_HALF_EVEN))


def gen2(esp, n, titulo, reac, prod, est, cat=None, gas=None):
    k = "%03d" % n
    atom = R.masa_atomica(esp)
    dh = R.delta(esp, reac, prod)
    D = redondeo(dh)
    exo = dh < 0
    eq = R.ecuacion(esp, reac) + " \u2192 " + R.ecuacion(esp, prod)
    pre = ["", {"text": "[Chem] ", "color": "aqua"}]
    nombre = EST[est]
    r = []
    r.append("execute unless entity @e[type=interaction,tag=chemx9a41_%s,distance=..6] run return run tellraw @s %s" % (est, j(pre + [{"text": "Necesitas estar a menos de 6 bloques de: %s." % nombre, "color": "red"}])))
    for i, c in reac:
        r.append("execute store result score @s chem_t run clear @s %s 0" % sel(i))
        r.append("execute unless score @s chem_t matches %d.. run return run tellraw @s %s" % (c, j(pre + [{"text": "Faltan reactivos: necesitas %d mol de %s (tienes " % (c, esp[i]["formula"]), "color": "red"}, {"score": {"name": "@s", "objective": "chem_t"}, "color": "yellow"}, {"text": ").", "color": "red"}])))
    endo_msg = "execute if score @s chem_e < @s chem_c run return run tellraw @s " + j(pre + [{"text": "Reacción endotérmica: necesitas ", "color": "red"}, {"score": {"name": "@s", "objective": "chem_c"}, "color": "yellow"}, {"text": " kJ almacenados (tienes ", "color": "red"}, {"score": {"name": "@s", "objective": "chem_e"}, "color": "yellow"}, {"text": " kJ).", "color": "red"}])
    Dred = None
    if est == "celda":
        r += ["scoreboard players set @s chem_w 0", "scoreboard players add @s chem_n 1"]
    elif exo:
        r += ["scoreboard players set @s chem_u 0"] + (["scoreboard players set @s chem_u 1"] if gas else []) + ["scoreboard players operation @s chem_t = @s chem_e", "scoreboard players add @s chem_t %d" % D, "execute if score @s chem_t matches 3001.. run scoreboard players set @s chem_u 1",
              "execute if score @s chem_u matches 1 unless score @s chem_w matches %d run return run function chem:aviso/%s" % (n, k), "execute if score @s chem_u matches 1 run scoreboard players set @s chem_b 0", "scoreboard players set @s chem_w 0", "scoreboard players add @s chem_n 1"]
    else:
        r.append("scoreboard players set @s chem_c %d" % D)
        if cat:
            Dred = redondeo(Decimal(str(abs(dh))) * Decimal(str(cat[1])))
            r.append("execute store result score @s chem_t run clear @s %s 0" % sel(cat[0]))
            r.append("execute if score @s chem_t matches 1.. run scoreboard players set @s chem_c %d" % Dred)
        r.append(endo_msg)
        if gas:
            r += ["scoreboard players set @s chem_u 0", "scoreboard players set @s chem_u 1", "execute if score @s chem_u matches 1 unless score @s chem_w matches %d run return run function chem:aviso/%s" % (n, k), "execute if score @s chem_u matches 1 run scoreboard players set @s chem_b 0"]
        r += ["scoreboard players set @s chem_w 0", "scoreboard players add @s chem_n 1"]
    for i, c in reac:
        r.append("clear @s %s %d" % (sel(i), c))
    for i, c in prod:
        r.append(esp[i]["give"].replace("$(n)", str(c)))
    if gas:
        gn = GASES[gas][0]
        dur = 100 + 40 * next((c for i, c in prod if i.lower() == gas), 1)
        r += ["scoreboard players set @s chem_u %d" % dur, "execute if predicate chem:cielo run scoreboard players operation @s chem_u /= #2 chemx9a41_v", 'summon marker ~ ~ ~ {Tags:["chemx9a41_gas","chemx9a41_gas_%s","chemx9a41_new"]}' % gas,
              "scoreboard players operation @e[type=marker,tag=chemx9a41_new,limit=1] chem_gt = @s chem_u", "tag @e[type=marker,tag=chemx9a41_new] remove chemx9a41_new",
              "execute if score @s chem_n matches 1 run tellraw @s " + j(pre + [{"text": "\u2623 Gas t\u00f3xico liberado: %s. Al\u00e9jate o sal a cielo abierto." % gn, "color": "dark_green", "bold": True}])]
    if est == "celda":
        r += ["scoreboard players add @s chem_e %d" % D, "execute if score @s chem_e matches 3001.. run scoreboard players set @s chem_e 3000"]
    elif exo:
        r += ["scoreboard players add @s chem_e %d" % D, "function chem:calor"]
    else:
        r.append("scoreboard players operation @s chem_e -= @s chem_c")
    tipo = "exotérmica" if exo else "endotérmica"
    part = "minecraft:flame ~ ~1 ~ 0.3 0.4 0.3 0.02 12" if exo else "minecraft:snowflake ~ ~1 ~ 0.3 0.4 0.3 0.02 12"
    snd = "minecraft:block.fire.extinguish player @s ~ ~ ~ 0.4 1.2" if exo else "minecraft:block.powder_snow.step player @s ~ ~ ~ 0.6 0.8"
    r += ["execute if score @s chem_n matches 1 run tellraw @s " + j(pre + [{"text": titulo + ": ", "color": "green", "bold": True}, {"text": eq, "color": "white"}, {"text": "  \u0394H = %s kJ (%s)" % (R.fmt_dh(dh), tipo), "color": "gold"}]),
          "execute if score @s chem_n matches 1 run particle " + part, "execute if score @s chem_n matches 1 run playsound " + snd,
          "execute if score @s chem_b matches 1.. run return run function chem:rep/%s" % k, "function chem:lote_fin", ""]
    c_ = ["execute unless entity @e[type=interaction,tag=chemx9a41_%s,distance=..6] run return 0" % est, "scoreboard players set @s chem_u 0"]
    for i, c in reac:
        c_.append("execute if items entity @s weapon.mainhand %s run scoreboard players set @s chem_u 1" % sel(i))
    c_.append("execute if score @s chem_h matches 1 unless score @s chem_u matches 1 run return 0")
    for i, c in reac:
        c_.append("execute store result score @s chem_t run clear @s %s 0" % sel(i))
        c_.append("execute unless score @s chem_t matches %d.. run return 0" % c)
    if not exo and est != "celda":
        if cat:
            c_ += ["execute store result score @s chem_t run clear @s %s 0" % sel(cat[0]), "scoreboard players set @s chem_c %d" % D, "execute if score @s chem_t matches 1.. run scoreboard players set @s chem_c %d" % Dred]
        else:
            c_.append("scoreboard players set @s chem_c %d" % D)
        c_.append("execute if score @s chem_e < @s chem_c run return 0")
    c_ += ["return 1", ""]
    rep = ["scoreboard players remove @s chem_b 1", "scoreboard players set @s chem_h 0", "execute if function chem:c/%s run return run function chem:r/%s" % (k, k), "function chem:lote_fin", ""]
    if gas and exo:
        txt = "\u26a0 Peligro: libera gas t\u00f3xico (%s) y puede subir tu reserva por encima de 3000 kJ y quemarte (+%d kJ). Haz clic otra vez en 5 segundos para confirmar." % (GASES[gas][0], D)
    elif gas:
        txt = "\u26a0 Peligro: libera gas t\u00f3xico (%s). Haz clic otra vez en 5 segundos para confirmar." % GASES[gas][0]
    else:
        txt = "\u26a0 Peligro: puede subir tu reserva por encima de 3000 kJ y quemarte (+%d kJ). Haz clic otra vez en 5 segundos para confirmar." % D
    av = ["function chem:lote_fin", "scoreboard players set @s chem_w %d" % n, "scoreboard players set @s chem_wt 100", "tellraw @s " + j(pre + [{"text": txt, "color": "gold", "bold": True}]), ""] if (gas or (exo and est != "celda")) else None
    masa = sum(c * R.masa_de(esp, i, atom) for i, c in reac)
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
    extra = ("\nCatalizador opcional: %s (%s), ahorra %d %% de energía (no se gasta)" % (esp[cat[0]]["nombre"], cat[0], round((1 - cat[1]) * 100))) if cat else ""
    catl = "tellraw @s " + j(["", {"text": "[%d] " % n, "color": "gray", "hover_event": {"action": "show_text", "value": {"text": "%s\nΔH = %s kJ\nEstación: %s%s" % (titulo, R.fmt_dh(dh), nombre, extra)}}, "click_event": {"action": "run_command", "command": "/trigger chem_react set %d" % n}}, {"text": eq, "color": "white", "hover_event": {"action": "show_text", "value": {"text": "Clic para ejecutar (debes tener los reactivos)"}}, "click_event": {"action": "run_command", "command": "/trigger chem_react set %d" % n}}, {"text": "  %s kJ" % R.fmt_dh(dh), "color": "gold"}])
    out = {"r/%s" % k: "\n".join(r), "c/%s" % k: "\n".join(c_), "rep/%s" % k: "\n".join(rep), "an/%s" % k: "\n".join(an), "cat": catl, "dh": dh}
    if av:
        out["aviso/%s" % k] = "\n".join(av)
    return out


FE = ("Fe", 0.8)
NUEVAS2 = [
    ("horno", "Reducción del óxido de cobre con CO", [("CuO", 1), ("CO", 1)], [("Cu", 1), ("CO2", 1)], None, None),
    ("horno", "Reducción de la magnetita con CO", [("Fe3O4", 1), ("CO", 4)], [("Fe", 3), ("CO2", 4)], None, None),
    ("horno", "Reducción del hierro con hidrógeno", [("Fe2O3", 1), ("H2", 3)], [("Fe", 2), ("H2O", 3)], None, None),
    ("horno", "Reducción de la magnetita con hidrógeno", [("Fe3O4", 1), ("H2", 4)], [("Fe", 3), ("H2O", 4)], None, None),
    ("horno", "Fundición del cobre con carbón", [("CuO", 2), ("C", 1)], [("Cu", 2), ("CO2", 1)], None, None),
    ("horno", "Reducción del óxido de zinc con carbón", [("ZnO", 1), ("C", 1)], [("Zn", 1), ("CO", 1)], None, "co"),
    ("horno", "Magnesio ardiendo en CO₂", [("Mg", 2), ("CO2", 1)], [("MgO", 2), ("C", 1)], None, None),
    ("horno", "Reducción de la sílice con magnesio", [("Mg", 2), ("SiO2", 1)], [("MgO", 2), ("Si", 1)], None, None),
    ("horno", "Termita de cobre", [("CuO", 3), ("Al", 2)], [("Al2O3", 1), ("Cu", 3)], None, None),
    ("horno", "Termita de magnetita", [("Al", 8), ("Fe3O4", 3)], [("Al2O3", 4), ("Fe", 9)], None, None),
    ("horno", "Deshidratación de la cal apagada", [("Ca(OH)2", 1)], [("CaO", 1), ("H2O", 1)], None, None),
    ("horno", "Descomposición del óxido de mercurio", [("HgO", 2)], [("Hg", 2), ("O2", 1)], None, None),
    ("electrolizador", "Electrólisis de KCl fundido", [("KCl", 2)], [("K", 2), ("Cl2", 1)], FE, "cl2"),
    ("electrolizador", "Electrólisis de CaCl2 fundido", [("CaCl2", 1)], [("Ca", 1), ("Cl2", 1)], FE, "cl2"),
    ("electrolizador", "Electrólisis de ZnCl2 fundido", [("ZnCl2", 1)], [("Zn", 1), ("Cl2", 1)], FE, "cl2"),
    ("electrolizador", "Electrólisis de CuCl2 fundido", [("CuCl2", 1)], [("Cu", 1), ("Cl2", 1)], FE, "cl2"),
    ("electrolizador", "Electrólisis de FeCl2 fundido", [("FeCl2", 1)], [("Fe", 1), ("Cl2", 1)], FE, "cl2"),
    ("electrolizador", "Electrólisis del ácido clorhídrico", [("HCl", 2)], [("H2", 1), ("Cl2", 1)], FE, "cl2"),
    ("electrolizador", "Electrólisis de LiF fundido", [("LiF", 2)], [("Li", 2), ("F2", 1)], FE, "f2"),
    ("electrolizador", "Electrólisis de NaF fundido", [("NaF", 2)], [("Na", 2), ("F2", 1)], FE, "f2"),
    ("electrolizador", "Electrólisis del bromuro de hidrógeno", [("HBr", 2)], [("H2", 1), ("Br2", 1)], FE, "br2"),
    ("celda", "Pila: el zinc desplaza al cobre (cloruro)", [("Zn", 1), ("CuCl2", 1)], [("ZnCl2", 1), ("Cu", 1)], None, None),
    ("celda", "Pila: el hierro desplaza al cobre (cloruro)", [("Fe", 1), ("CuCl2", 1)], [("FeCl2", 1), ("Cu", 1)], None, None),
    ("celda", "Pila: el magnesio desplaza al cobre", [("Mg", 1), ("CuCl2", 1)], [("MgCl2", 1), ("Cu", 1)], None, None),
    ("celda", "Pila: el magnesio desplaza al zinc", [("Mg", 1), ("ZnCl2", 1)], [("MgCl2", 1), ("Zn", 1)], None, None),
    ("celda", "Pila: el zinc desplaza al hierro", [("Zn", 1), ("FeCl2", 1)], [("ZnCl2", 1), ("Fe", 1)], None, None),
    ("celda", "Pila: el magnesio desplaza al hierro", [("Mg", 1), ("FeCl2", 1)], [("MgCl2", 1), ("Fe", 1)], None, None),
    ("celda", "Pila: el aluminio desplaza al cobre", [("Al", 2), ("CuCl2", 3)], [("AlCl3", 2), ("Cu", 3)], None, None),
    ("celda", "Pila: el cobre reduce el hierro(III)", [("Cu", 1), ("FeCl3", 2)], [("CuCl2", 1), ("FeCl2", 2)], None, None),
    ("celda", "Pila: el hierro reduce el hierro(III)", [("Fe", 1), ("FeCl3", 2)], [("FeCl2", 3)], None, None),
]
PRIMERA2 = 117


def anadir_estaciones(src, dst):
    import zipfile
    with zipfile.ZipFile(src) as z:
        orden = [i.filename for i in z.infolist() if not i.is_dir()]
        files = {n: z.read(n) for n in orden}
    tx = {k: v.decode("utf-8") for k, v in files.items() if k.endswith((".mcfunction", ".json"))}
    esp = R.leer_especies(files)
    cargar_gases(tx)
    auto, disp, anl, catl = [], [], [], []
    res = []
    for off, (est, titulo, reac, prod, cat, gas) in enumerate(NUEVAS2):
        n = PRIMERA2 + off
        k = "%03d" % n
        assert R.FN + "r/%s.mcfunction" % k not in files, k
        assert R.lado(esp, reac) == R.lado(esp, prod), (titulo, R.lado(esp, reac), R.lado(esp, prod))
        g = gen2(esp, n, titulo, reac, prod, est, cat, gas)
        for clave in ("r", "c", "rep", "aviso", "an"):
            c = g.get("%s/%s" % (clave, k))
            if c is not None:
                files[R.FN + "%s/%s.mcfunction" % (clave, k)] = c.encode("utf-8")
        auto.append("execute if function chem:c/%s run return run function chem:r/%s" % (k, k))
        disp.append("execute if score @s chem_react matches %d run function chem:r/%s" % (n, k))
        anl.append("function chem:an/%s" % k)
        catl.append(g["cat"])
        res.append([n, est, titulo, g["dh"]])
    ult = PRIMERA2 - 1
    R.insertar_despues(files, R.FN + "auto.mcfunction", "function chem:r/%d" % ult, auto)
    R.insertar_despues(files, R.FN + "dispatch.mcfunction", "matches %d run function chem:r/%d" % (ult, ult), disp)
    R.insertar_despues(files, R.FN + "analisis.mcfunction", "function chem:an/%d" % ult, anl)
    R.insertar_despues(files, R.FN + "catalog.mcfunction", '"[%d] "' % ult, catl)
    d = files[R.FN + "debug.mcfunction"].decode("utf-8")
    assert "reacciones: %d" % ult in d
    files[R.FN + "debug.mcfunction"] = d.replace("reacciones: %d" % ult, "reacciones: %d" % (ult + len(NUEVAS2))).encode("utf-8")
    nuevos = [n for n in files if n not in orden]
    with zipfile.ZipFile(dst, "w", zipfile.ZIP_DEFLATED) as zo:
        for n in orden + sorted(nuevos):
            zo.writestr(n, files[n])
    return res
