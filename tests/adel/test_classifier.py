from src.adel.classifier import NeuralIntentClassifier
from src.adel.classifier_dataset import SAMPLES

def test_neural_classifier_learns_training_examples(tmp_path):
    clf=NeuralIntentClassifier(tmp_path/'router.json',threshold=.65)
    for text,task in SAMPLES: clf.add(text,task)
    metrics=clf.train(epochs=300,lr=.03)
    assert metrics['samples']==len(SAMPLES)
    assert metrics['loss'] < 1.0
    for text,task in SAMPLES[:12]:
        assert clf.predict(text)['task']==task
