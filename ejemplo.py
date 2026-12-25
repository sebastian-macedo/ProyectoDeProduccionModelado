"""Caso de ejemplo: una embotelladora de agua.

LA EMPRESA ES FICTICIA Y TODOS LOS PARÁMETROS SON SUPUESTOS: no hay datos de
ninguna planta real detrás de estos números.

Unidad de la simulación: una caja de 12 botellas. Todos los tiempos son por caja.
"""
import sys
from dataclasses import replace

from linea import Estacion, Linea, intervalo, muestras, resumir

REPLICAS, HORAS, CALENTAMIENTO, SEMILLA = 30, 8, 1, 2024

# nombre: (mínimo, moda, máximo en segundos, máquinas, almacén previo,
#          probabilidad de avería por caja, reparación media en segundos)
# La primera estación siempre tiene material, así que no usa almacén previo.
DATOS = {
    "Lavado":     (16, 18, 20, 1, None, 0.00, 0),
    "Llenado":    (34, 38, 42, 2, 10, 0.00, 0),
    "Tapado":     (14, 16, 18, 1, 10, 0.08, 60),
    "Etiquetado": (15, 17, 19, 1, 10, 0.02, 40),
    "Empaque":    (16, 17, 18, 1, 10, 0.00, 0),
}
MEDIA = {nombre: sum(d[:3]) / 3 for nombre, d in DATOS.items()}


def estacion(nombre):
    minimo, moda, maximo, maquinas, capacidad, p, reparacion = DATOS[nombre]
    return Estacion(nombre, lambda azar: azar.triangular(minimo, maximo, moda),
                    maquinas, capacidad, p, reparacion)


def una_maquina_mas(linea, i):
    estaciones = list(linea.estaciones)
    estaciones[i] = replace(estaciones[i], maquinas=estaciones[i].maquinas + 1)
    return Linea(estaciones)


def almacenes_dobles(linea):
    return Linea([replace(e, capacidad=e.capacidad and 2 * e.capacidad)
                  for e in linea.estaciones])


def limitante(resumen):
    """Índice de la estación con más tiempo ocupada, contando las averías."""
    carga = [o[0] + a[0] for o, a in zip(resumen["ocupada"], resumen["averiada"])]
    return carga.index(max(carga))


def simular_escenario(linea):
    return muestras(linea, REPLICAS, HORAS, CALENTAMIENTO, SEMILLA)


def main():
    nombres = list(DATOS)
    actual = Linea([estacion(n) for n in nombres])
    base = simular_escenario(actual)
    resumen_base = resumir(base)
    cuello = limitante(resumen_base)
    # La que "parece" el cuello: la de mayor tiempo medio por caja (sin ser la real).
    aparente = max((i for i in range(len(nombres)) if i != cuello),
                   key=lambda i: MEDIA[nombres[i]])

    escenarios = [
        ("Actual", base),
        (f"+1 máquina en {nombres[cuello]}", simular_escenario(una_maquina_mas(actual, cuello))),
        (f"+1 máquina en {nombres[aparente]}",
         simular_escenario(una_maquina_mas(actual, aparente))),
        ("Almacenes al doble", simular_escenario(almacenes_dobles(actual))),
    ]
    resumenes = [resumir(r) for _, r in escenarios]

    print("EMBOTELLADORA FICTICIA - PARÁMETROS SUPUESTOS (no son datos reales)")
    print(f"Unidad: caja de 12 botellas. {REPLICAS} réplicas de {HORAS} h "
          f"(calentamiento {CALENTAMIENTO} h). Valores: media ± IC 95 %.\n")
    print(f"{'Escenario':<28}{'Cajas/hora':>16}{'En sistema (s)':>18}{'WIP (cajas)':>16}")
    for (nombre, _), r in zip(escenarios, resumenes):
        celdas = [f"{m:.1f} ± {s:.1f}" for m, s in
                  (r["produccion_h"], r["tiempo_sistema"], r["wip"])]
        print(f"{nombre:<28}{celdas[0]:>16}{celdas[1]:>18}{celdas[2]:>16}")

    print("\nEscenario actual, uso del tiempo por estación:")
    print(f"{'Estación':<12}{'Máq.':>5}{'Media (s)':>11}{'Procesando':>12}"
          f"{'Averiada':>10}{'Bloqueada':>11}{'Proc.+aver.':>13}")
    for i, nombre in enumerate(nombres):
        o, a, b = (resumen_base[k][i][0] for k in ("ocupada", "averiada", "bloqueada"))
        print(f"{nombre:<12}{actual.estaciones[i].maquinas:>5}{MEDIA[nombre]:>11.1f}"
              f"{o:>12.1%}{a:>10.1%}{b:>11.1%}{o + a:>13.1%}")

    # Con números aleatorios comunes se comparan las diferencias réplica a réplica.
    cambios = []
    print("\nConclusiones (calculadas a partir de los resultados):")
    print(f"- La estación limitante es {nombres[cuello]} (la más ocupada contando averías). "
          f"La de mayor tiempo medio por caja es {max(MEDIA, key=MEDIA.get)}.")
    for (nombre, resultados), resumen in zip(escenarios[1:], resumenes[1:]):
        media, semi = intervalo([r["produccion_h"] - b["produccion_h"]
                                 for r, b in zip(resultados, base)])
        relativo = media / resumen_base["produccion_h"][0]
        if abs(media) <= semi:
            veredicto = "no hay diferencia significativa"
        else:
            veredicto = "mejora" if media > 0 else "empeora"
        print(f"- {nombre}: {media:+.1f} ± {semi:.1f} cajas/h ({relativo:+.1%}), {veredicto}.")
        cambios.append((media, semi, nombre, resumen))

    media, semi, nombre, resumen = max(cambios, key=lambda c: c[0])
    if media > semi:
        print(f"- La mejor opción por producción es «{nombre}»; después de aplicarla, "
              f"la estación limitante pasa a ser {nombres[limitante(resumen)]}.")
    else:
        print("- Ninguna opción aumenta la producción de forma significativa.")


if __name__ == "__main__":
    sys.stdout.reconfigure(encoding="utf-8")
    main()
