import pygame
import random
import math

# --- CONFIGURACIÓN GENERAL ---
ANCHO, ALTO = 800, 660
TAM_CELDA = 40
FPS = 60

# Parámetros Evolutivos
TAM_POBLACION = 60
MAX_PASOS = 90
MAX_GENERACIONES = 100    # Límite máximo de generaciones
TASA_MUTACION = 0.12
FUERZA_MUTACION = 0.6
ENERGIA_INICIAL = 38      # No alcanza hasta la salida sin recoger al menos 1 recurso 'R'
RECARGA_ENERGIA = 28

# Colores (RGB)
FONDO = (16, 18, 26)
BLANCO = (240, 244, 248)
GRIS_MURO = (58, 64, 82)
ROJO_TRAMPA = (230, 55, 70)
VERDE_META = (45, 215, 120)
AMARILLO_RECURSO = (255, 210, 45)
CIAN_AGENTE = (0, 200, 255)
NARANJA_ENERGIA = (255, 125, 40)
MORADO_ELITE = (205, 85, 255)

# --- LABERINTO ---
# S = Inicio, E = Salida, # = Muro, T = Trampa, R = Recurso, . = Camino libre
MAPA = [
    "####################",
    "#S.......#....T....#",
    "#..####..#..#####..#",
    "#..#R....#.........#",
    "#..#.#########.###.#",
    "#........T.....#...#",
    "######.#######.#.###",
    "#......#R......#...#",
    "#.######.#########.#",
    "#........#....T....#",
    "#.######.#.#######.#",
    "#......#.......R...#",
    "#.####.###########.#",
    "#..........T......E#",
    "####################"
]

FILAS = len(MAPA)
COLUMNAS = len(MAPA[0])
MOVIMIENTOS = [(0, -1), (0, 1), (-1, 0), (1, 0)]  # Arriba, Abajo, Izquierda, Derecha


def encontrar_posicion(caracter):
    for f in range(FILAS):
        for c in range(COLUMNAS):
            if MAPA[f][c] == caracter:
                return (c, f)
    return (1, 1)


POS_INICIO = encontrar_posicion('S')
POS_META = encontrar_posicion('E')


class Agente:
    """
    Agente con sensores de entorno y cerebro lineal (9 entradas -> 4 salidas).
    Su ADN son los 36 pesos sinápticos que determinan cómo reacciona a lo que ve.
    """
    NUM_ENTRADAS = 9
    NUM_SALIDAS = 4

    def __init__(self, idx, pesos=None):
        self.idx = idx
        self.x, self.y = POS_INICIO
        self.offset_x = (idx % 5 - 2) * 3
        self.offset_y = ((idx // 5) % 5 - 2) * 3
        self.vis_x = float(self.x * TAM_CELDA + TAM_CELDA // 2 + self.offset_x)
        self.vis_y = float(self.y * TAM_CELDA + TAM_CELDA // 2 + self.offset_y)
        self.estela = []

        self.energia = ENERGIA_INICIAL
        self.vivo = True
        self.llego = False
        self.pasos_dados = 0
        self.recursos_recogidos = set()
        self.visitadas = {POS_INICIO: 1}
        self.fitness = 0.0
        self.es_elite = (idx < 4)

        # Genotipo: matriz de pesos [4 salidas][9 entradas]
        if pesos is not None:
            self.pesos = [fila[:] for fila in pesos]
        else:
            self.pesos = [
                [random.uniform(-1.0, 1.0) for _ in range(self.NUM_ENTRADAS)]
                for _ in range(self.NUM_SALIDAS)
            ]

    def percibir_entorno(self):
        """
        Sensores del personaje:
        - [0..3]: Peligro inmediato en Arriba, Abajo, Izq, Der (-1 si hay muro o trampa, +1 si hay recurso o meta, 0 libre)
        - [4..5]: Dirección normalizada hacia la meta (dx, dy)
        - [6..7]: Dirección hacia el recurso 'R' más cercano disponible (dx, dy)
        - [8]:    Nivel de energía normalizado (0.0 a 1.0)
        """
        sensores = []
        for dx, dy in MOVIMIENTOS:
            nx, ny = self.x + dx, self.y + dy
            celda = MAPA[ny][nx]
            if celda == '#' or celda == 'T':
                sensores.append(-1.0)
            elif celda == 'E' or (celda == 'R' and (nx, ny) not in self.recursos_recogidos):
                sensores.append(1.0)
            else:
                # Penaliza levemente casillas ya visitadas para fomentar exploración
                visitas = self.visitadas.get((nx, ny), 0)
                sensores.append(-0.25 * min(visitas, 3))

        # Vector hacia la salida E
        dist_meta = math.hypot(POS_META[0] - self.x, POS_META[1] - self.y) + 0.001
        sensores.append((POS_META[0] - self.x) / dist_meta)
        sensores.append((POS_META[1] - self.y) / dist_meta)

        # Vector hacia el recurso R más cercano no recogido
        mejor_r = None
        menor_dist = 999.0
        for f in range(FILAS):
            for c in range(COLUMNAS):
                if MAPA[f][c] == 'R' and (c, f) not in self.recursos_recogidos:
                    d = math.hypot(c - self.x, f - self.y)
                    if d < menor_dist:
                        menor_dist = d
                        mejor_r = (c, f)

        if mejor_r is not None:
            sensores.append((mejor_r[0] - self.x) / (menor_dist + 0.001))
            sensores.append((mejor_r[1] - self.y) / (menor_dist + 0.001))
        else:
            sensores.extend([0.0, 0.0])

        # Nivel de energía actual
        sensores.append(min(1.0, self.energia / float(ENERGIA_INICIAL)))
        return sensores

    def decidir_movimiento(self):
        entradas = self.percibir_entorno()
        puntajes_accion = []

        for salida in range(self.NUM_SALIDAS):
            suma = sum(self.pesos[salida][i] * entradas[i] for i in range(self.NUM_ENTRADAS))
            puntajes_accion.append(suma)

        # Elegir la dirección con mayor activación neuronal
        return puntajes_accion.index(max(puntajes_accion))

    def mover(self):
        if not self.vivo or self.llego:
            return

        if self.pasos_dados >= MAX_PASOS or self.energia <= 0:
            self.vivo = False
            return

        accion = self.decidir_movimiento()
        dx, dy = MOVIMIENTOS[accion]
        nuevo_x = self.x + dx
        nuevo_y = self.y + dy

        self.pasos_dados += 1
        self.energia -= 1

        celda = MAPA[nuevo_y][nuevo_x]
        if celda != '#':
            self.x = nuevo_x
            self.y = nuevo_y
            self.visitadas[(self.x, self.y)] = self.visitadas.get((self.x, self.y), 0) + 1

            if celda == 'T':
                self.vivo = False
            elif celda == 'R' and (self.x, self.y) not in self.recursos_recogidos:
                self.energia += RECARGA_ENERGIA
                self.recursos_recogidos.add((self.x, self.y))
            elif celda == 'E':
                self.llego = True

    def actualizar_visual(self):
        objetivo_x = self.x * TAM_CELDA + TAM_CELDA // 2 + self.offset_x
        objetivo_y = self.y * TAM_CELDA + TAM_CELDA // 2 + self.offset_y
        self.vis_x += (objetivo_x - self.vis_x) * 0.35
        self.vis_y += (objetivo_y - self.vis_y) * 0.35

        if self.vivo and not self.llego:
            self.estela.append((int(self.vis_x), int(self.vis_y)))
            if len(self.estela) > 6:
                self.estela.pop(0)
        elif self.estela:
            self.estela.pop(0)

    def calcular_fitness(self):
        dist_manhattan = abs(POS_META[0] - self.x) + abs(POS_META[1] - self.y)
        dist_euclidiana = math.hypot(POS_META[0] - self.x, POS_META[1] - self.y)
        distancia = (dist_manhattan + dist_euclidiana) / 2.0

        # Premia acercarse a la salida, explorar casillas nuevas y recoger energía
        puntaje = (1.0 / (distancia + 1.0)) ** 2
        puntaje += len(self.visitadas) * 0.005
        puntaje += len(self.recursos_recogidos) * 0.12

        # Penalización fuerte por caer en trampa
        if not self.vivo and MAPA[self.y][self.x] == 'T':
            puntaje *= 0.25

        # Gran recompensa por completar el laberinto
        if self.llego:
            puntaje += 10.0 + (MAX_PASOS - self.pasos_dados) * 0.1

        self.fitness = puntaje
        return self.fitness


def evolucionar(poblacion):
    for agente in poblacion:
        agente.calcular_fitness()

    poblacion.sort(key=lambda a: a.fitness, reverse=True)
    mejor_fit = poblacion[0].fitness
    hubo_exito = any(a.llego for a in poblacion)

    nueva_poblacion = []

    # Elitismo: conservar los 4 mejores cerebros intactos
    for i in range(4):
        nueva_poblacion.append(Agente(i, pesos=poblacion[i].pesos))

    # Selección de los mejores padres y cruce de pesos neuronales
    padres_aptos = poblacion[:TAM_POBLACION // 2]
    pesos_sel = [max(a.fitness, 0.0001) for a in padres_aptos]

    while len(nueva_poblacion) < TAM_POBLACION:
        idx = len(nueva_poblacion)
        p1, p2 = random.choices(padres_aptos, weights=pesos_sel, k=2)

        pesos_hijo = []
        for f in range(Agente.NUM_SALIDAS):
            fila_pesos = []
            for c in range(Agente.NUM_ENTRADAS):
                gen = p1.pesos[f][c] if random.random() < 0.5 else p2.pesos[f][c]
                if random.random() < TASA_MUTACION:
                    gen += random.gauss(0, FUERZA_MUTACION)
                    gen = max(-2.0, min(2.0, gen))
                fila_pesos.append(gen)
            pesos_hijo.append(fila_pesos)

        nueva_poblacion.append(Agente(idx, pesos=pesos_hijo))

    return nueva_poblacion, mejor_fit, hubo_exito


def dibujar_mapa(pantalla, ticks):
    pulso = int(math.sin(ticks * 0.008) * 2)
    for f in range(FILAS):
        for c in range(COLUMNAS):
            rect = pygame.Rect(c * TAM_CELDA, f * TAM_CELDA, TAM_CELDA, TAM_CELDA)
            celda = MAPA[f][c]

            if celda == '#':
                pygame.draw.rect(pantalla, GRIS_MURO, rect)
            elif celda == 'T':
                pygame.draw.rect(pantalla, ROJO_TRAMPA, rect.inflate(-10 + pulso, -10 + pulso), border_radius=4)
            elif celda == 'R':
                pygame.draw.circle(pantalla, AMARILLO_RECURSO, rect.center, 7 + pulso // 2)
            elif celda == 'E':
                pygame.draw.rect(pantalla, VERDE_META, rect.inflate(-4, -4), border_radius=6)

            pygame.draw.rect(pantalla, (30, 33, 46), rect, 1)


def main():
    pygame.init()
    pantalla = pygame.display.set_mode((ANCHO, ALTO))
    pygame.display.set_caption("Neuroevolución en Laberinto - Agentes con Sensores")
    reloj = pygame.time.Clock()
    fuente = pygame.font.SysFont("Consolas", 17)

    poblacion = [Agente(i) for i in range(TAM_POBLACION)]
    generacion = 1
    mejor_fitness_historico = 0.0
    exitos = 0

    velocidad = 1
    frame_contador = 0
    pausado = False
    finalizado = False

    ejecutando = True
    while ejecutando:
        ticks = pygame.time.get_ticks()

        for evento in pygame.event.get():
            if evento.type == pygame.QUIT:
                ejecutando = False
            elif evento.type == pygame.KEYDOWN:
                if evento.key == pygame.K_SPACE and not finalizado:
                    pausado = not pausado
                elif evento.key == pygame.K_1:
                    velocidad = 1
                elif evento.key == pygame.K_2:
                    velocidad = 5
                elif evento.key == pygame.K_3:
                    velocidad = 15

        if not pausado and not finalizado:
            pasos_frame = 1 if velocidad == 1 else velocidad
            avanzar = True

            if velocidad == 1:
                frame_contador += 1
                if frame_contador < 4:
                    avanzar = False
                else:
                    frame_contador = 0

            if avanzar:
                for _ in range(pasos_frame):
                    activos = False
                    for agente in poblacion:
                        if agente.vivo and not agente.llego:
                            agente.mover()
                            activos = True

                    if not activos:
                        for agente in poblacion:
                            agente.calcular_fitness()
                        mejor_fit = max(a.fitness for a in poblacion)
                        if mejor_fit > mejor_fitness_historico:
                            mejor_fitness_historico = mejor_fit
                        if any(a.llego for a in poblacion):
                            exitos += 1

                        if generacion >= MAX_GENERACIONES:
                            finalizado = True
                        else:
                            poblacion, _, _ = evolucionar(poblacion)
                            generacion += 1
                        break

            for agente in poblacion:
                agente.actualizar_visual()

        # --- RENDERIZADO ---
        pantalla.fill(FONDO)
        dibujar_mapa(pantalla, ticks)

        for agente in poblacion:
            if not agente.vivo:
                color = (80, 85, 100)
                radio = 4
            elif agente.llego:
                color = VERDE_META
                radio = 7
            elif agente.es_elite:
                color = MORADO_ELITE
                radio = 6
            else:
                color = CIAN_AGENTE if agente.energia > 12 else NARANJA_ENERGIA
                radio = 5

            if agente.vivo and len(agente.estela) > 1:
                pygame.draw.lines(pantalla, color, False, agente.estela, 2)

            pygame.draw.circle(pantalla, color, (int(agente.vis_x), int(agente.vis_y)), radio)

        vivos = sum(1 for a in poblacion if a.vivo and not a.llego)
        if finalizado:
            estado = " [LÍMITE ALCANZADO]"
        elif pausado:
            estado = " [PAUSA]"
        else:
            estado = ""

        texto1 = fuente.render(
            f"Generación: {generacion}/{MAX_GENERACIONES} | Activos: {vivos}/{TAM_POBLACION} | Mejor Fitness: {mejor_fitness_historico:.2f}{estado}",
            True, BLANCO
        )
        texto2 = fuente.render(
            f"Gen. con éxito: {exitos} | Velocidad [1, 2, 3]: {velocidad}x | [Espacio]: Pausa",
            True, AMARILLO_RECURSO
        )
        pantalla.blit(texto1, (15, FILAS * TAM_CELDA + 8))
        pantalla.blit(texto2, (15, FILAS * TAM_CELDA + 32))

        pygame.display.flip()
        reloj.tick(FPS)

    pygame.quit()


if __name__ == "__main__":
    main()