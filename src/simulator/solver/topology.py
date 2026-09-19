
class Serie:
    """Representa elementos conectados en serie."""

    def __init__(self, *elementos):
        if not elementos:
            raise ValueError(
                "Una estructura en serie necesita al menos un elemento."
            )

        self.elementos = list(elementos)

    def resistencia_equivalente(self):
        """Calcula la resistencia equivalente de la estructura."""

        total = 0.0

        for elemento in self.elementos:
            if hasattr(elemento, "resistencia_equivalente"):
                total += elemento.resistencia_equivalente()

            elif hasattr(elemento, "resistance"):
                total += elemento.resistance

            else:
                raise TypeError(
                    "El elemento no tiene una resistencia válida."
                )

        return total

    def __repr__(self):
        return f"Serie({', '.join(map(str, self.elementos))})"


class Paralelo:
    """Representa elementos conectados en paralelo."""

    def __init__(self, *elementos):
        if not elementos:
            raise ValueError(
                "Una estructura en paralelo necesita al menos un elemento."
            )

        self.elementos = list(elementos)

    def resistencia_equivalente(self):
        """Calcula la resistencia equivalente de la estructura."""

        inversa_total = 0.0

        for elemento in self.elementos:
            if hasattr(elemento, "resistencia_equivalente"):
                resistencia = elemento.resistencia_equivalente()

            elif hasattr(elemento, "resistance"):
                resistencia = elemento.resistance

            else:
                raise TypeError(
                    "El elemento no tiene una resistencia válida."
                )

            if resistencia <= 0:
                raise ValueError(
                    "La resistencia debe ser mayor que 0 Ω."
                )

            inversa_total += 1 / resistencia

        return 1 / inversa_total

    def __repr__(self):
        return f"Paralelo({', '.join(map(str, self.elementos))})"

