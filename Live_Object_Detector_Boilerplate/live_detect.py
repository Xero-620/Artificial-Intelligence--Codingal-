import json
import os
import cv2
import numpy as np

MIN_SCORE = 0.5
SIZE = 640
STRIDES = [8, 16, 32]
FONT = cv2.FONT_HERSHEY_SIMPLEX

BASE_DIR = os.path.dirname(os.path.abspath(__file__))
labels_path = os.path.join(BASE_DIR, "labels.json")

with open(labels_path, encoding="utf-8") as file:
    coco = json.load(file)["coco"]

NAMES = [coco[key] for key in sorted(coco, key=int)]

model_path = os.path.join(BASE_DIR, "detector.onnx")

print("Model path:", model_path)
print("Model exists:", os.path.exists(model_path))
print("Model size:", os.path.getsize(model_path), "bytes")

net = cv2.dnn.readNetFromONNX(model_path)