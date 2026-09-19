from __future__ import annotations

import re
from typing import Any
from ..utils import _sin_tildes
from .electrico import CalculadoraError

try:
    import sympy as sp
except ImportError:
    sp = None

class MotorAlgebraico:
    """Motor matemático determinista V6.

    Separa el razonamiento simbólico del LLM: aritmética, álgebra,
    ecuaciones, simplificación, factorización, derivadas e integrales
    no dependen de la capacidad matemática del modelo generativo.
    """

    FUNCIONES = {
        "sqrt": lambda x: sp.sqrt(x),
        "abs": lambda x: sp.Abs(x),
        "sin": lambda x: sp.sin(x),
        "cos": lambda x: sp.cos(x),
        "tan": lambda x: sp.tan(x),
        "log": lambda x: sp.log(x),
        "ln": lambda x: sp.log(x),
        "exp": lambda x: sp.exp(x),
        "pi": sp.pi if sp is not None else None,
        "e": sp.E if sp is not None else None,
    }

    @staticmethod
    def _normalizar(texto: str) -> str:
        t = _sin_tildes(texto.strip().lower())
        t = t.replace("×", "*").replace("÷", "/").replace("−", "-")
        t = t.replace("^", "**")
        t = re.sub(r"\bpor\b", "*", t)
        t = re.sub(r"(?<=\d)\s*[xX]\s*(?=\d|\()", "*", t)
        t = t.replace(",", ".")
        return t

    @classmethod
    def evaluar(cls, expresion: str):
        if sp is None:
            raise CalculadoraError("SymPy no está instalado")
        t = cls._normalizar(expresion)
        t = re.sub(r"^(cuanto es|calcula|resultado de)\s*", "", t)
        try:
            expr = sp.sympify(t, locals=cls.FUNCIONES)
            if expr.free_symbols:
                return sp.simplify(expr)
            return sp.N(expr, 12)
        except Exception as e:
            raise CalculadoraError(f"Expresión inválida: {e}") from e

    @classmethod
    def resolver_ecuacion(cls, texto: str):
        if sp is None:
            raise CalculadoraError("SymPy no está instalado")
        t = cls._normalizar(texto)
        t = re.sub(r"^(resuelve|resolver|soluciona|solucionar|calcula|encuentra)\s*", "", t)
        m = re.match(r"(.+?)\s*=\s*(.+)$", t)
        if not m:
            raise CalculadoraError("No encontré una ecuación con '='")
        izq, der = m.groups()
        nombres = sorted(set(re.findall(r"\b[a-zA-Z_]\w*\b", t)) - set(cls.FUNCIONES))
        if not nombres:
            raise CalculadoraError("No encontré una variable")
        simbolos = {n: sp.Symbol(n) for n in nombres}
        try:
            ecuacion = sp.Eq(sp.sympify(izq, locals={**cls.FUNCIONES, **simbolos}),
                             sp.sympify(der, locals={**cls.FUNCIONES, **simbolos}))
            soluciones = sp.solve(ecuacion, list(simbolos.values()), dict=True)
            return {str(k): sp.simplify(v) for sol in soluciones for k, v in sol.items()}
        except Exception as e:
            raise CalculadoraError(f"No pude resolver la ecuación: {e}") from e

    @classmethod
    def operar(cls, texto: str):
        if sp is None:
            raise CalculadoraError("Instala SymPy con: pip install sympy")
        t = cls._normalizar(texto)
        # Ecuación
        if "=" in t and not re.search(r"\b(es igual a)\b", t):
            return {"tipo": "ecuacion", "resultado": cls.resolver_ecuacion(t)}
        if re.search(r"\b(deriva|derivada|derivar)\b", t):
            expr = re.sub(r".*?\b(deriva|derivada|derivar)\b\s*(de)?\s*", "", t)
            var = sp.Symbol("x")
            return {"tipo": "derivada", "resultado": sp.simplify(sp.diff(sp.sympify(expr, locals=cls.FUNCIONES), var))}
        if re.search(r"\b(integra|integral|integrar)\b", t):
            expr = re.sub(r".*?\b(integra|integral|integrar)\b\s*(de)?\s*", "", t)
            var = sp.Symbol("x")
            return {"tipo": "integral", "resultado": sp.integrate(sp.sympify(expr, locals=cls.FUNCIONES), var)}
        if re.search(r"\b(factoriza|factorizar|factorizacion)\b", t):
            expr = re.sub(r".*?\b(factoriza|factorizar|factorizacion)\b\s*", "", t)
            return {"tipo": "factorizacion", "resultado": sp.factor(sp.sympify(expr, locals=cls.FUNCIONES))}
        if re.search(r"\b(simplifica|simplificar|simplificacion)\b", t):
            expr = re.sub(r".*?\b(simplifica|simplificar|simplificacion)\b\s*", "", t)
            return {"tipo": "simplificacion", "resultado": sp.simplify(sp.sympify(expr, locals=cls.FUNCIONES))}
        return {"tipo": "aritmetica", "resultado": cls.evaluar(t)}


class Calculadora:
    """Compatibilidad con la API anterior, ahora delegando en SymPy."""
    @classmethod
    def evaluar(cls, expresion: str):
        resultado = MotorAlgebraico.operar(expresion)
        return resultado["resultado"]

