"""Dataset auditable para el clasificador de intención de Ajolote.
Cada clase tiene ejemplos de lenguaje natural, no respuestas fabricadas.
"""
BASE={
"matematica":["calcula {}","resuelve {}","cuánto da {}","haz la operación {}","necesito resolver {}","simplifica {}","factoriza {}","deriva {}","integra {}","ayúdame con la ecuación {}","qué resultado da {}","puedes despejar {}"],
"electronica":["qué corriente circula en el circuito","calcula la resistencia equivalente","qué voltaje hay en R1","analiza este circuito","resuelve la ley de ohm","cuánta potencia consume la resistencia","por qué se calienta la resistencia","diagnostica esta conexión","qué pasa si aumento la resistencia","calcula la corriente de la batería","explica el voltaje del circuito","simula este circuito"],
"lenguaje":["hola ajolote","buenos días","explícame esto con palabras sencillas","qué significa esta palabra","ayúdame a redactar una explicación","cómo se dice esto","corrige mi texto","explícame el concepto","puedes hablar conmigo","qué quiere decir esta frase","dame una definición","resume esta idea"],
"memoria":["qué recuerdas de mi proyecto","recuerda este dato","qué te dije antes","acuérdate de esto","qué sabes de esta conversación","recupera lo que hablamos","qué guardaste sobre el proyecto","recuerdas mi última pregunta","dime lo que recuerdas","usa la memoria","qué aprendiste de esta sesión","recupera ese recuerdo"],
"creatividad":["inventa un circuito educativo","dame una idea para el laboratorio","diseña un reto de electrónica","imagina una interfaz nueva","crea una práctica de laboratorio","propón un experimento","inventa una forma de enseñar ohm","diseña un desafío","dame ideas para ADEL","crea una actividad","imagina una función nueva","propón una mejora creativa"],
"general":["qué es un transistor","ayúdame con mi tarea","explícame cómo funciona","qué diferencia hay entre estos conceptos","necesito información sobre electrónica","qué debería estudiar","cómo puedo aprender esto","dame una explicación","tengo una duda","qué significa este resultado","puedes ayudarme","quiero entender este tema"]}
EXPRESSIONS=["12 por 4","2x+3=7","25% de 80","100/4","3*(8+2)"]
SAMPLES=[]
for task,templates in BASE.items():
    for i,t in enumerate(templates):
        text=t.format(EXPRESSIONS[i%len(EXPRESSIONS)]) if "{}" in t else t
        SAMPLES.append((text,task))
