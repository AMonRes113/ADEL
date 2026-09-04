import numpy as np


# ============================================================
# FUNCIONES DE ACTIVACIÓN
# ============================================================

def sigmoid(x):
    return 1 / (1 + np.exp(-np.clip(x, -500, 500)))


def sigmoid_derivada(x):
    return x * (1 - x)


# ============================================================
# RED NEURONAL
# ============================================================

class RedNeuronal:
    """Red neuronal pequeña para diagnóstico eléctrico."""

    def __init__(self, entradas=4, ocultas=8, salidas=4):
        self.entradas = entradas
        self.ocultas = ocultas
        self.salidas = salidas

        self.pesos1 = np.random.randn(
            entradas,
            ocultas
        ) * 0.5

        self.sesgo1 = np.zeros((1, ocultas))

        self.pesos2 = np.random.randn(
            ocultas,
            salidas
        ) * 0.5

        self.sesgo2 = np.zeros((1, salidas))

    def forward(self, X):

        self.z1 = np.dot(X, self.pesos1) + self.sesgo1
        self.a1 = sigmoid(self.z1)

        self.z2 = np.dot(self.a1, self.pesos2) + self.sesgo2
        self.a2 = sigmoid(self.z2)

        return self.a2

    def entrenar(
        self,
        X,
        y,
        epocas=10000,
        lr=0.1
    ):

        for epoca in range(epocas):

            salida = self.forward(X)

            error = y - salida

            # Backpropagation
            ajuste2 = (
                error *
                sigmoid_derivada(salida)
            )

            ajuste1 = (
                np.dot(
                    ajuste2,
                    self.pesos2.T
                )
                *
                sigmoid_derivada(self.a1)
            )

            self.pesos2 += (
                np.dot(self.a1.T, ajuste2)
                * lr
            )

            self.sesgo2 += (
                np.sum(ajuste2, axis=0, keepdims=True)
                * lr
            )

            self.pesos1 += (
                np.dot(X.T, ajuste1)
                * lr
            )

            self.sesgo1 += (
                np.sum(ajuste1, axis=0, keepdims=True)
                * lr
            )

            if epoca % 1000 == 0:
                error_medio = np.mean(
                    np.abs(error)
                )

                print(
                    f"Época {epoca:5d} | "
                    f"Error: {error_medio:.6f}"
                )

    def predecir(self, X):

        salida = self.forward(X)

        return salida


# ============================================================
# CREACIÓN DE DATOS ELÉCTRICOS
# ============================================================

def crear_datos():

    X = []
    y = []

    # --------------------------------------------------------
    # NORMAL
    # --------------------------------------------------------

    for _ in range(1000):

        voltage = np.random.uniform(5, 24)
        resistance = np.random.uniform(50, 1000)

        current = voltage / resistance
        power = voltage * current

        X.append([
            voltage / 24,
            resistance / 1000,
            current / 0.5,
            power / 10
        ])

        y.append([1, 0, 0, 0])

    # --------------------------------------------------------
    # CORRIENTE ALTA
    # --------------------------------------------------------

    for _ in range(1000):

        voltage = np.random.uniform(5, 24)
        resistance = np.random.uniform(1, 30)

        current = voltage / resistance
        power = voltage * current

        X.append([
            voltage / 24,
            resistance / 1000,
            current / 20,
            power / 500
        ])

        y.append([0, 1, 0, 0])

    # --------------------------------------------------------
    # POTENCIA ALTA
    # --------------------------------------------------------

    for _ in range(1000):

        voltage = np.random.uniform(15, 24)
        resistance = np.random.uniform(1, 100)

        current = voltage / resistance
        power = voltage * current

        X.append([
            voltage / 24,
            resistance / 1000,
            current / 20,
            power / 500
        ])

        y.append([0, 0, 1, 0])

    # --------------------------------------------------------
    # RESISTENCIA MUY BAJA
    # --------------------------------------------------------

    for _ in range(1000):

        voltage = np.random.uniform(5, 24)
        resistance = np.random.uniform(0.1, 2)

        current = voltage / resistance
        power = voltage * current

        X.append([
            voltage / 24,
            resistance / 1000,
            current / 100,
            power / 2500
        ])

        y.append([0, 0, 0, 1])

    return (
        np.array(X, dtype=float),
        np.array(y, dtype=float)
    )


# ============================================================
# ENTRENAMIENTO
# ============================================================

if __name__ == "__main__":

    print("=" * 60)
    print("              ADEL - ENTRENAMIENTO")
    print("              ASISTENTE ELÉCTRICO")
    print("=" * 60)

    np.random.seed(1)

    X, y = crear_datos()

    red = RedNeuronal()

    print("\nDatos de entrenamiento:")
    print(f"Entradas: {len(X)}")
    print("Características: V, R, I, P")
    print("Clases: 4")

    print("\nEntrenando red...\n")

    red.entrenar(
        X,
        y,
        epocas=15000,
        lr=0.1
    )

    # ========================================================
    # GUARDAR RED
    # ========================================================

    np.savez(
        "src/red_neuronal/cerebro_assistant.npz",
        pesos1=red.pesos1,
        sesgo1=red.sesgo1,
        pesos2=red.pesos2,
        sesgo2=red.sesgo2
    )

    print("\n" + "=" * 60)
    print("              RED ENTRENADA")
    print("=" * 60)

    print("\nPesos guardados en:")
    print("src/red_neuronal/cerebro_assistant.npz")

    # ========================================================
    # PRUEBA
    # ========================================================

    pruebas = np.array([
        [12 / 24, 100 / 1000, 0.12 / 0.5, 1.44 / 10],
        [12 / 24, 5 / 1000, 12 / 20, 28.8 / 500],
        [24 / 24, 10 / 1000, 2.4 / 20, 57.6 / 500],
        [12 / 24, 1 / 1000, 12 / 100, 144 / 2500]
    ])

    nombres = [
        "NORMAL",
        "CORRIENTE ALTA",
        "POTENCIA ALTA",
        "RESISTENCIA MUY BAJA"
    ]

    print("\nPRUEBAS:")

    predicciones = red.predecir(pruebas)

    for i, prediccion in enumerate(predicciones):

        clase = np.argmax(prediccion)

        print(
            f"\nPrueba {i + 1}:"
        )

        print(
            f"  Diagnóstico: {nombres[clase]}"
        )

        print(
            f"  Confianza: "
            f"{prediccion[clase] * 100:.2f}%"
        )