from pathlib import Path
import sys
ROOT=Path(__file__).resolve().parents[2]
if str(ROOT) not in sys.path: sys.path.insert(0,str(ROOT))
from src.assistant.ajolote_v7.config import cargar_config
from src.adel.classifier import NeuralIntentClassifier
from src.adel.classifier_dataset import SAMPLES

if __name__ == '__main__':
    clf=NeuralIntentClassifier(ROOT/'ajolote_core'/'brain'/'router_classifier.json')
    for text,task in SAMPLES: clf.add(text,task)
    print(clf.train(epochs=300,lr=0.03))
