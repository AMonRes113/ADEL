from __future__ import annotations

class MotorSimbolico:

    @staticmethod
    def resolver_electricidad(V=None, R=None, I=None, P=None):

        resultado = {}

        if V is None and I is not None and R is not None:
            V = I * R
        if I is None and V is not None and R not in (None, 0):
            I = V / R
        if R is None and V is not None and I not in (None, 0):
            R = V / I
        if P is None and V is not None and I is not None:
            P = V * I

        if V is not None:
            resultado["V"] = V
        if R is not None:
            resultado["R"] = R
        if I is not None:
            resultado["I"] = I
        if P is not None:
            resultado["P"] = P

        return resultado

    @staticmethod
    def diagnosticar(V, R, I=None, P=None):

        resultado = MotorSimbolico.resolver_electricidad(V=V, R=R, I=I, P=P)
        R = resultado.get("R", R)
        P = resultado.get("P", P)

        if R is not None and R < 2:
            return {"falla": "CORTO", "confianza": 0.99, "datos": resultado}
        if P is not None and P > 25:
            return {"falla": "POTENCIA_ALTA", "confianza": 0.90, "datos": resultado}

        return {"falla": "NORMAL", "confianza": 0.95, "datos": resultado}


class CalculadoraError(Exception):
    pass

