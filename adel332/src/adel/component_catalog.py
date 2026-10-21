from __future__ import annotations

# The catalog is deliberately data-first: the same terminal count, physical
# geometry and default values drive the editor, property inspector and Proto-bro.
COMPONENT_CATALOG={
 "ac_source":{"label":"Fuente CA","category":"Fuentes","terminals":["+","-"],"properties":{"amplitude":12,"frequency":60,"phase":0},"simulatable":True,"shape":"ac_source","physical":"Fuente senoidal ideal; amplitud pico, frecuencia y fase"},
 "battery":{"label":"Batería","category":"Fuentes","terminals":["+","-"],"properties":{"voltage":12},"simulatable":True,"shape":"battery","physical":"Fuente DC de dos terminales"},
 "voltage_source":{"label":"Fuente DC","category":"Fuentes","terminals":["+","-"],"properties":{"voltage":12},"simulatable":True,"shape":"source","physical":"Fuente ideal DC"},
 "resistor":{"label":"Resistencia","category":"Pasivos","terminals":["A","B"],"properties":{"resistance":100},"simulatable":True,"shape":"resistor","physical":"Resistencia axial"},
 "dc_motor":{"label":"Motor DC","category":"Actuadores","terminals":["+","-"],"properties":{"resistance":10},"simulatable":True,"shape":"motor","physical":"Motor DC simplificado como carga resistiva"},
 "capacitor":{"label":"Capacitor","category":"Pasivos","terminals":["A","B"],"properties":{"capacitance":1e-6,"initial_voltage":0},"simulatable":True,"shape":"capacitor","physical":"Capacitor polarizable / no polarizado según modelo"},
 "inductor":{"label":"Inductor","category":"Pasivos","terminals":["A","B"],"properties":{"inductance":1e-3,"initial_current":0},"simulatable":True,"shape":"inductor","physical":"Bobina"},
 "diode":{"label":"Diodo","category":"Semiconductores","terminals":["A","K"],"properties":{"forward_voltage":0.7,"on_resistance":1},"simulatable":True,"shape":"diode","physical":"Diodo PN, modelo de caída constante"},
 "led":{"label":"LED","category":"Semiconductores","terminals":["A","K"],"properties":{"forward_voltage":2.0,"on_resistance":20},"simulatable":True,"shape":"led","physical":"LED con caída de tensión aproximada"},
 "zener":{"label":"Diodo Zener","category":"Semiconductores","terminals":["A","K"],"properties":{"zener_voltage":5.1,"on_resistance":10},"simulatable":True,"shape":"zener","physical":"Zener, modelo educativo"},
 "switch":{"label":"Interruptor SPST","category":"Control","terminals":["A","B"],"properties":{"state":"open","on_resistance":0.01,"off_resistance":1e12},"simulatable":True,"shape":"switch","physical":"Interruptor SPST"},
 "push_button":{"label":"Pulsador","category":"Control","terminals":["A","B"],"properties":{"pressed":False,"on_resistance":0.01,"off_resistance":1e12},"simulatable":True,"shape":"button","physical":"Pulsador momentáneo"},
 "potentiometer":{"label":"Potenciómetro","category":"Pasivos","terminals":["A","W","B"],"properties":{"resistance":10000,"position":0.5},"simulatable":False,"shape":"pot","physical":"Potenciómetro de tres terminales"},
 "thermistor":{"label":"Termistor NTC","category":"Pasivos","terminals":["A","B"],"properties":{"resistance":10000,"temperature":25,"beta":3950},"simulatable":False,"shape":"thermistor","physical":"NTC educativo"},
 "ldr":{"label":"LDR","category":"Pasivos","terminals":["A","B"],"properties":{"resistance":10000,"lux":100},"simulatable":False,"shape":"ldr","physical":"Fotoresistencia"},
 "transformer":{"label":"Transformador","category":"Fuentes","terminals":["P1","P2","S1","S2"],"properties":{"ratio":1},"simulatable":False,"shape":"transformer","physical":"Dos bobinados acoplados"},
 "opamp":{"label":"Amplificador operacional","category":"Analógicos","terminals":["+","-","OUT","V+","V-"],"properties":{"gain":100000},"simulatable":False,"shape":"opamp","physical":"Op-amp ideal educativo"},
 "transistor_npn":{"label":"Transistor NPN","category":"Semiconductores","terminals":["B","C","E"],"properties":{"beta":100},"simulatable":False,"shape":"npn","physical":"BJT NPN"},
 "transistor_pnp":{"label":"Transistor PNP","category":"Semiconductores","terminals":["B","C","E"],"properties":{"beta":100},"simulatable":False,"shape":"pnp","physical":"BJT PNP"},
 "mosfet_n":{"label":"MOSFET N","category":"Semiconductores","terminals":["G","D","S"],"properties":{"threshold":2.0},"simulatable":False,"shape":"mosfet","physical":"MOSFET canal N"},
 "and_gate":{"label":"AND","category":"Digital","terminals":["A","B","Y","VCC","GND"],"properties":{"family":"ideal"},"simulatable":False,"shape":"and","physical":"Compuerta AND"},
 "or_gate":{"label":"OR","category":"Digital","terminals":["A","B","Y","VCC","GND"],"properties":{"family":"ideal"},"simulatable":False,"shape":"or","physical":"Compuerta OR"},
 "not_gate":{"label":"NOT","category":"Digital","terminals":["A","Y","VCC","GND"],"properties":{"family":"ideal"},"simulatable":False,"shape":"not","physical":"Inversor"},
 "nand_gate":{"label":"NAND","category":"Digital","terminals":["A","B","Y","VCC","GND"],"properties":{"family":"ideal"},"simulatable":False,"shape":"nand","physical":"Compuerta NAND"},
 "nor_gate":{"label":"NOR","category":"Digital","terminals":["A","B","Y","VCC","GND"],"properties":{"family":"ideal"},"simulatable":False,"shape":"nor","physical":"Compuerta NOR"},
 "xor_gate":{"label":"XOR","category":"Digital","terminals":["A","B","Y","VCC","GND"],"properties":{"family":"ideal"},"simulatable":False,"shape":"xor","physical":"Compuerta XOR"},
 "xnor_gate":{"label":"XNOR","category":"Digital","terminals":["A","B","Y","VCC","GND"],"properties":{"family":"ideal"},"simulatable":False,"shape":"xnor","physical":"Compuerta XNOR"},
 "mux":{"label":"Multiplexor 2:1","category":"Digital","terminals":["D0","D1","S","Y","VCC","GND"],"properties":{},"simulatable":False,"shape":"mux","physical":"MUX 2:1"},
 "demux":{"label":"Demultiplexor 1:2","category":"Digital","terminals":["D","S","Y0","Y1","VCC","GND"],"properties":{},"simulatable":False,"shape":"demux","physical":"DEMUX 1:2"},
 "d_flip_flop":{"label":"Flip-Flop D","category":"Digital","terminals":["D","CLK","Q","Qbar","VCC","GND"],"properties":{},"simulatable":False,"shape":"dff","physical":"Biestable tipo D"},
 "clock":{"label":"Reloj digital","category":"Digital","terminals":["OUT","GND"],"properties":{"frequency":1,"duty":0.5},"simulatable":False,"shape":"clock","physical":"Generador de reloj cuadrado"},
 "logic_probe":{"label":"Sonda lógica","category":"Instrumentos","terminals":["IN","GND"],"properties":{},"simulatable":False,"shape":"probe","physical":"Punta lógica"},
 "ground":{"label":"Tierra / GND","category":"Conexiones","terminals":["GND"],"properties":{},"simulatable":False,"shape":"ground","physical":"Referencia de potencial"},
}

def catalog_for_api(): return {k:dict(v) for k,v in COMPONENT_CATALOG.items()}
