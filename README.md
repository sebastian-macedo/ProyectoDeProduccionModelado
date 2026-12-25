# Simulación de una línea de producción

Simulador de eventos discretos para una línea en serie. Sirve para encontrar la estación que limita la producción y comparar mejoras antes de invertir en ellas. Está escrito en Python y no necesita instalar nada.

Cada estación puede tener varias máquinas, un almacén previo limitado y averías. Si el almacén siguiente está lleno, la máquina se queda bloqueada hasta que haya sitio.

## Ejemplo: una embotelladora ficticia

La empresa y todos sus parámetros son supuestos; no hay datos de una planta real.

| Escenario | Cajas por hora | Tiempo en el sistema | Cajas en proceso |
|---|---|---|---|
| Actual | 173,7 ± 1,8 | 494 s | 23,8 |
| **Una máquina más en Tapado** | **189,5 ± 0,2** | **349 s** | **18,4** |
| Una máquina más en Llenado | 175,2 ± 2,0 | 551 s | 26,8 |
| Almacenes al doble | 175,6 ± 1,9 | 871 s | 42,6 |

Son medias de 30 réplicas de 8 horas, con intervalo de confianza del 95 %.

Llenado parece el problema, porque es la estación que más tarda por caja (38 s). Pero la que limita es Tapado: sus averías la mantienen ocupada el 98,6 % del tiempo. Agregar una máquina ahí sube la producción 9,1 %; agregarla en Llenado, solo 0,8 %.

## Cómo ejecutarlo

Requiere Python 3.10 o posterior.

```bash
python linea.py     # comprobaciones contra la teoría
python ejemplo.py   # los cuatro escenarios de la tabla
```

Para simular otra línea, cambia la tabla `DATOS` de `ejemplo.py`.

## Cómo se comprobó

| Caso | Simulado | Teoría |
|---|---|---|
| Una máquina (M/M/1), tiempo en el sistema | 5,01 ± 0,19 | 5,00 |
| Dos máquinas en paralelo (M/M/2) | 2,78 ± 0,06 | 2,78 |
| Dos estaciones en serie | 7,18 ± 0,14 | 7,22 |
| Dos estaciones sin almacén intermedio, piezas por hora | 2401 ± 7 | 2400 |
| Línea sin variabilidad, piezas por hora | 720 | 720 |

También se verifican la ley de Little, el efecto de las averías y que la misma semilla dé siempre el mismo resultado.

## Límites

- La línea es en serie: no admite rutas alternativas, reprocesos ni piezas de varios tipos.
- Las averías dependen de cada pieza, no del reloj.
- No simula turnos, cambios de formato ni personal.

## Origen

El repositorio nació en 2022 como trabajo en grupo del curso de Modelado y Simulación (UNSAAC). Entonces reunía notas sobre herramientas como ProModel, pero no llegó a tener un modelo. El simulador se agregó en diciembre de 2026. Las notas originales siguen en el historial de commits.
