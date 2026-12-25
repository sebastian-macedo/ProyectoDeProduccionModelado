"""Simulación por eventos discretos de una línea de producción en serie.

Reglas del modelo:
- Las estaciones están en serie; cada una tiene máquinas en paralelo y una cola FIFO.
- Bloqueo después del servicio: una máquina que termina y encuentra lleno el
  almacén siguiente retiene la pieza y no trabaja hasta que haya sitio.
  Capacidad 0 significa que la pieza pasa solo si hay una máquina libre.
- Con llegadas, el almacén de la primera estación es infinito (su capacidad se
  ignora): la pieza espera fuera, no se pierde, y ya cuenta como pieza en proceso.
- Sin llegadas (None), la primera estación siempre tiene material y la pieza
  entra al sistema cuando empieza a procesarse.
- Avería: con cierta probabilidad por pieza se suma al proceso un tiempo de
  reparación exponencial.
- Los tiempos de proceso, llegada y reparación van en segundos; la duración y el
  calentamiento de la simulación, en horas.

Cada estación usa sus propios generadores aleatorios, de modo que dos escenarios
con la misma semilla comparten números aleatorios.
"""
import heapq
import math
import random
import statistics
from collections import deque
from dataclasses import dataclass
from typing import Callable

# t de Student bilateral al 95 % para 1 a 30 grados de libertad (2 a 31 réplicas).
T95 = (12.706, 4.303, 3.182, 2.776, 2.571, 2.447, 2.365, 2.306, 2.262, 2.228,
       2.201, 2.179, 2.160, 2.145, 2.131, 2.120, 2.110, 2.101, 2.093, 2.086,
       2.080, 2.074, 2.069, 2.064, 2.060, 2.056, 2.052, 2.048, 2.045, 2.042)


@dataclass
class Estacion:
    nombre: str
    proceso: Callable[[random.Random], float]  # tiempo de proceso
    maquinas: int = 1
    capacidad: int | None = None  # almacén previo; None = infinito
    p_averia: float = 0.0         # probabilidad de avería por pieza
    reparacion: float = 0.0       # tiempo medio de reparación


@dataclass
class Linea:
    estaciones: list[Estacion]
    llegadas: Callable[[random.Random], float] | None = None  # tiempo entre llegadas


def simular(linea, horas, calentamiento, semilla):
    """Una réplica. Las medidas cubren solo las `horas` posteriores al calentamiento."""
    est = linea.estaciones
    n, ultima = len(est), len(est) - 1
    inicio = calentamiento * 3600
    fin = inicio + horas * 3600

    def generador(uso):
        return random.Random(f"{semilla}/{uso}")

    azar_llegadas = generador("llegadas")
    azar_proceso = [generador(f"proceso{i}") for i in range(n)]
    azar_averia = [generador(f"averia{i}") for i in range(n)]
    azar_reparacion = [generador(f"reparacion{i}") for i in range(n)]

    libres = [e.maquinas for e in est]
    cola = [deque() for _ in est]        # cada pieza es su instante de entrada
    bloqueadas = [deque() for _ in est]  # (pieza, desde cuándo)
    ocupada, averiada, bloqueada = [0.0] * n, [0.0] * n, [0.0] * n
    eventos, orden = [], 0
    ahora = 0.0
    wip, area, ultimo_cambio = 0, 0.0, 0.0
    salidas, suma_tiempos = 0, 0.0

    def dentro(a, b):
        """Parte del intervalo [a, b] que cae en la ventana de medida."""
        return max(0.0, min(b, fin) - max(a, inicio))

    def programar(instante, estacion, pieza):
        nonlocal orden
        orden += 1
        heapq.heappush(eventos, (instante, orden, estacion, pieza))

    def cambiar_wip(delta):
        nonlocal wip, area, ultimo_cambio
        area += wip * dentro(ultimo_cambio, ahora)
        ultimo_cambio = ahora
        wip += delta

    def empezar(s, pieza):
        libres[s] -= 1
        e = est[s]
        t = e.proceso(azar_proceso[s])
        r = 0.0
        if e.p_averia and azar_averia[s].random() < e.p_averia:
            r = azar_reparacion[s].expovariate(1 / e.reparacion)
        ocupada[s] += dentro(ahora, ahora + t)
        averiada[s] += dentro(ahora + t, ahora + t + r)
        programar(ahora + t + r, s, pieza)

    def entrar_nueva():
        cambiar_wip(1)
        empezar(0, ahora)

    def entregar(pieza, s):
        if libres[s]:
            empezar(s, pieza)
        elif est[s].capacidad is None or len(cola[s]) < est[s].capacidad:
            cola[s].append(pieza)
        else:
            return False
        return True

    def desatascar(s):
        """Si hay sitio en s, avanzan las piezas retenidas en s-1 (en cascada)."""
        while s and bloqueadas[s - 1]:
            pieza, desde = bloqueadas[s - 1][0]
            if not entregar(pieza, s):
                return
            bloqueadas[s - 1].popleft()
            bloqueada[s - 1] += dentro(desde, ahora)
            liberar(s - 1)

    def liberar(s):
        libres[s] += 1
        if cola[s]:
            empezar(s, cola[s].popleft())
        elif s == 0 and linea.llegadas is None:
            entrar_nueva()
        desatascar(s)

    if linea.llegadas is None:
        for _ in range(est[0].maquinas):
            entrar_nueva()
    else:
        programar(linea.llegadas(azar_llegadas), -1, None)

    while eventos and eventos[0][0] <= fin:
        ahora, _, s, pieza = heapq.heappop(eventos)
        if s < 0:  # llegada
            cambiar_wip(1)
            if libres[0]:
                empezar(0, ahora)
            else:
                cola[0].append(ahora)
            programar(ahora + linea.llegadas(azar_llegadas), -1, None)
        elif s == ultima:
            if ahora > inicio:
                salidas += 1
                suma_tiempos += ahora - pieza
            cambiar_wip(-1)
            liberar(s)
        elif entregar(pieza, s + 1):
            liberar(s)
        else:
            bloqueadas[s].append((pieza, ahora))

    ahora = fin
    cambiar_wip(0)
    for s in range(n):
        bloqueada[s] += sum(dentro(desde, fin) for _, desde in bloqueadas[s])

    def fraccion(tiempos):
        return [x / (e.maquinas * (fin - inicio)) for x, e in zip(tiempos, est)]

    return {
        "produccion_h": salidas / horas,
        "tiempo_sistema": suma_tiempos / salidas if salidas else math.nan,
        "wip": area / (fin - inicio),
        "ocupada": fraccion(ocupada),
        "averiada": fraccion(averiada),
        "bloqueada": fraccion(bloqueada),
    }


def muestras(linea, n, horas, calentamiento, semilla):
    """Resultados de n réplicas independientes."""
    if not 2 <= n <= len(T95) + 1:
        raise ValueError(f"el número de réplicas debe estar entre 2 y {len(T95) + 1}")
    return [simular(linea, horas, calentamiento, f"{semilla}-{r}") for r in range(n)]


def intervalo(valores):
    """(media, semiancho) del intervalo de confianza del 95 %."""
    n = len(valores)
    return statistics.fmean(valores), T95[n - 2] * statistics.stdev(valores) / math.sqrt(n)


def resumir(resultados):
    resumen = {}
    for clave, valor in resultados[0].items():
        if isinstance(valor, list):  # una medida por estación
            resumen[clave] = [intervalo(c) for c in zip(*(r[clave] for r in resultados))]
        else:
            resumen[clave] = intervalo([r[clave] for r in resultados])
    return resumen


def replicar(linea, n, horas, calentamiento, semilla):
    """Media y semiancho del IC 95 % de cada medida (entre 2 y 31 réplicas)."""
    return resumir(muestras(linea, n, horas, calentamiento, semilla))


# --- Comprobaciones contra resultados teóricos -------------------------------

def exponencial(tasa):
    return lambda azar: azar.expovariate(tasa)


def constante(t):
    return lambda azar: t


def comparar(nombre, medida, teoria, tolerancia=0.02):
    """La teoría debe caer en el IC 95 %, ampliado en una tolerancia relativa.

    El margen cubre que un IC 95 % falla 1 de cada 20 veces y el sesgo residual
    de una simulación de duración finita.
    """
    media, semiancho = medida
    print(f"  {nombre}: {media:.4f} ± {semiancho:.4f} (teoría {teoria:.4f})")
    assert abs(media - teoria) <= semiancho + tolerancia * teoria, nombre


def comprobaciones():
    print("(a) M/M/1, λ=0,8 y μ=1")
    mm1 = Linea([Estacion("A", exponencial(1))], exponencial(0.8))
    r = replicar(mm1, 10, 10, 1, "a")
    comparar("utilización", r["ocupada"][0], 0.8)
    comparar("tiempo en el sistema", r["tiempo_sistema"], 1 / (1 - 0.8))

    print("(b) M/M/2, λ=1,6 y μ=1 (Erlang C)")
    lam, mu, c = 1.6, 1.0, 2
    a, rho = lam / mu, lam / (c * mu)
    cola = a**c / math.factorial(c) / (1 - rho)
    erlang_c = cola / (sum(a**k / math.factorial(k) for k in range(c)) + cola)
    r = replicar(Linea([Estacion("A", exponencial(mu), maquinas=c)], exponencial(lam)),
                 10, 10, 1, "b")
    comparar("utilización", r["ocupada"][0], rho)
    comparar("tiempo en el sistema", r["tiempo_sistema"], erlang_c / (c * mu - lam) + 1 / mu)

    print("(c) dos M/M/1 en serie, λ=0,8, μ=1 y μ=1,25")
    serie = Linea([Estacion("A", exponencial(1)), Estacion("B", exponencial(1.25))],
                  exponencial(0.8))
    r = replicar(serie, 10, 10, 1, "c")
    comparar("tiempo en el sistema", r["tiempo_sistema"], 1 / (1 - 0.8) + 1 / (1.25 - 0.8))

    print("(d) línea determinista de 2, 5 y 3 s sin almacenes intermedios")
    fija = Linea([Estacion("A", constante(2)), Estacion("B", constante(5), capacidad=0),
                  Estacion("C", constante(3), capacidad=0)])
    r = simular(fija, 1, 1, "d")
    print(f"  producción por hora: {r['produccion_h']} (teoría {3600 / 5})")
    assert r["produccion_h"] == 3600 / 5

    print("(e) ley de Little (L = λW) con almacenes finitos")
    finita = Linea([Estacion("A", exponencial(1)),
                    Estacion("B", exponencial(1.1), capacidad=2),
                    Estacion("C", exponencial(1.2), capacidad=1)], exponencial(0.6))
    r = simular(finita, 20, 1, "e")
    little = r["produccion_h"] / 3600 * r["tiempo_sistema"]
    print(f"  L medido: {r['wip']:.4f}; λW: {little:.4f}")
    assert abs(r["wip"] - little) <= 0.01 * little

    print("(f) dos estaciones exponenciales saturadas sin almacén intermedio (2/3 de μ)")
    bloqueo = Linea([Estacion("A", exponencial(1)),
                     Estacion("B", exponencial(1), capacidad=0)])
    r = replicar(bloqueo, 10, 10, 1, "f")
    comparar("producción por hora", r["produccion_h"], 2 / 3 * 3600, 0.005)

    print("(g) misma semilla, mismo resultado")
    iguales = simular(finita, 2, 1, "g") == simular(finita, 2, 1, "g")
    distintas = simular(finita, 2, 1, "g") != simular(finita, 2, 1, "otra")
    print(f"  repetible: {iguales}; otra semilla cambia el resultado: {distintas}")
    assert iguales and distintas

    print("(h) averías: proceso de 5 s, avería en el 10 % de las piezas, reparación de 10 s")
    averias = Linea([Estacion("A", constante(5), p_averia=0.1, reparacion=10)])
    r = replicar(averias, 10, 10, 1, "h")
    comparar("producción por hora", r["produccion_h"], 3600 / (5 + 0.1 * 10), 0.005)
    comparar("fracción en reparación", r["averiada"][0], 1 / 6)

    print("Todas las comprobaciones pasaron.")


if __name__ == "__main__":
    import sys
    sys.stdout.reconfigure(encoding="utf-8")
    comprobaciones()
