import json
import sys
from model_inference import load_models, infer_image_path

if len(sys.argv) != 2:
    print("Usage: python test_image.py /path/to/image.jpg")
    raise SystemExit(2)

models = load_models()
result = infer_image_path(sys.argv[1], models)
print(json.dumps(result, indent=2, ensure_ascii=False))
