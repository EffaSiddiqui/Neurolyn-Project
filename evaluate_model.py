import os
import numpy as np
from sklearn.metrics import accuracy_score, classification_report, confusion_matrix


def evaluate_speech_model():
    print("📊 --- Neurolyn Speech Model Evaluation Engine ---")

    # 1. Ground Truth (Asli Clinical Diagnosis)
    # 1 = Autism Symptom Present, 0 = Neurotypical / Normal
    y_true = [1, 0, 1, 1, 0, 0, 1, 0, 1, 0]

    # 2. Aapke Model Ki Predictions
    # (Abhi testing ke liye hum dummy data daal rahe hain, baad mein aap isme real predictions loop krwa skti hain)
    y_pred = [1, 0, 0, 1, 0, 1, 1, 0, 1, 0]

    # Metrics Calculation
    accuracy = accuracy_score(y_true, y_pred)
    matrix = confusion_matrix(y_true, y_pred)
    report = classification_report(y_true, y_pred, target_names=["Normal/Neurotypical", "Autism Symptoms"])

    print(f"\n🚀 Overall Model Accuracy: {accuracy * 100:.2f}%")

    print("\n🧩 Confusion Matrix:")
    print(matrix)
    print("   (True Negative | False Positive)")
    print("   (False Negative | True Positive)")

    print("\n📊 Detailed Clinical Metrics:")
    print(report)


if __name__ == "__main__":
    evaluate_speech_model()