from __future__ import annotations

import importlib.machinery
import importlib.util
import json
import sys
import tempfile
from pathlib import Path

import numpy as np

ROOT = Path(__file__).resolve().parent
sys.path.insert(0, str(ROOT.parent))


def cargar_original():
    path = ROOT.parent / "ajolote_original" / "Pasted text(2).txt"
    loader = importlib.machinery.SourceFileLoader("ajolote_original_test", str(path))
    spec = importlib.util.spec_from_loader(loader.name, loader)
    mod = importlib.util.module_from_spec(spec)
    loader.exec_module(mod)
    return mod


def assert_array(a, b, label):
    assert np.array_equal(a, b), label


def assert_same_json_ignoring_volatile(a, b, label):
    def clean(x):
        if isinstance(x, dict):
            return {k: clean(v) for k, v in x.items() if k not in {"timestamp", "created"}}
        if isinstance(x, list):
            return [clean(v) for v in x]
        return x
    assert clean(a) == clean(b), label


def main():
    original = cargar_original()
    from ajolote_v7_segmentado.core.ajolote_core import AjoloteCore

    a = original.AjoloteCore()
    b = AjoloteCore()

    # Initialization / vector invariants.
    assert a.cfg == b.cfg
    for i, (la, lb) in enumerate(zip(a.brain.layers, b.brain.layers)):
        assert_array(la.W, lb.W, f"brain W {i}")
        assert_array(la.b, lb.b, f"brain b {i}")
    assert_array(a.router.W1, b.router.W1, "router W1")
    assert_array(a.router.W2, b.router.W2, "router W2")

    entradas = [
        "hola",
        "2+2",
        "calcula 10*3",
        "recuerda esto",
        {"V": 10, "R": 100},
        [1, 2, 3],
        7.5,
        "Ley de Ohm y corriente",
    ]
    for entrada in entradas:
        assert_array(a.codificador.codificar(entrada), b.codificador.codificar(entrada), f"vector {entrada!r}")
        pa, pb = a.pensar(entrada), b.pensar(entrada)
        assert pa["task"] == pb["task"]
        assert pa["confidence"] == pb["confidence"]

    # Deterministic engines.
    assert a.motor.resolver_electricidad(V=12, R=6) == b.motor.resolver_electricidad(V=12, R=6)
    assert a.motor.resolver_electricidad(I=2, R=5) == b.motor.resolver_electricidad(I=2, R=5)
    assert a.motor.diagnosticar(5, 1) == b.motor.diagnosticar(5, 1)
    assert str(a._matematica_rapida("2+2")) == str(b._matematica_rapida("2+2"))

    # Learning trajectory.
    ra = a.aprender("prueba", "salida", tarea="lenguaje")
    rb = b.aprender("prueba", "salida", tarea="lenguaje")
    assert ra == rb
    for i, (la, lb) in enumerate(zip(a.brain.layers, b.brain.layers)):
        assert_array(la.W, lb.W, f"trained brain W {i}")
        assert_array(la.b, lb.b, f"trained brain b {i}")
    assert_array(a.router.W1, b.router.W1, "trained router W1")
    assert_array(a.router.W2, b.router.W2, "trained router W2")

    # Persistence, ignoring wall-clock fields.
    with tempfile.TemporaryDirectory() as da, tempfile.TemporaryDirectory() as db:
        a.guardar(da)
        b.guardar(db)
        for rel in [
            "brain/model.json",
            "brain/router.json",
            "memory/episodic.json",
            "memory/semantic.json",
            "memory/vocab.json",
            "state.json",
        ]:
            with open(Path(da) / rel, encoding="utf-8") as fa, open(Path(db) / rel, encoding="utf-8") as fb:
                assert_same_json_ignoring_volatile(json.load(fa), json.load(fb), f"persist {rel}")

    print("AJOLOTE V7 SEGMENTADO: EQUIVALENCIA FUNCIONAL BASE OK")
    print("- dimensiones y pesos iniciales: OK")
    print("- encoder/vector 128D: OK")
    print("- router y reglas: OK")
    print("- memoria y motores deterministas: OK")
    print("- aprendizaje Brain/Router: OK")
    print("- persistencia estructural: OK")


if __name__ == "__main__":
    main()
