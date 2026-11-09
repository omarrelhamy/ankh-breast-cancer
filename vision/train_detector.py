"""Stage 1: fine-tune YOLOv8 to localise lesions (single class: 'lesion')."""
import argparse
from pathlib import Path

from ultralytics import YOLO


def main():
    ap = argparse.ArgumentParser()
    ap.add_argument("--data", type=Path, default=Path("data/detector/dataset.yaml"))
    ap.add_argument("--model", default="yolov8x.pt", help="use yolov8s.pt for a quick smoke test")
    ap.add_argument("--imgsz", type=int, default=1024)
    ap.add_argument("--epochs", type=int, default=100)
    ap.add_argument("--batch", type=int, default=4, help="lower if you run out of GPU memory")
    ap.add_argument("--device", default="0", help="GPU id, or 'cpu'")
    ap.add_argument("--project", default="runs/detector")
    ap.add_argument("--name", default="yolov8x_lesion")
    ap.add_argument("--patience", type=int, default=20)
    ap.add_argument("--evaluate-test", action="store_true", help="run FINAL held-out test evaluation only after all model choices are frozen")
    a = ap.parse_args()

    model = YOLO(a.model)
    model.train(
        data=str(a.data), imgsz=a.imgsz, epochs=a.epochs, batch=a.batch, device=a.device,
        project=a.project, name=a.name, patience=a.patience, seed=42,
        # mammograms are grayscale and have a fixed orientation convention
        hsv_h=0.0, hsv_s=0.0, hsv_v=0.2, flipud=0.0, fliplr=0.5, degrees=0.0, scale=0.3,
    )
    if a.evaluate_test:
        # Evaluate the saved best checkpoint, never the in-memory last epoch.
        best_path = Path(model.trainer.best)
        if not best_path.exists():
            raise FileNotFoundError(f"Best detector checkpoint not found: {best_path}")
        best_model = YOLO(str(best_path))
        metrics = best_model.val(data=str(a.data), split="test", imgsz=a.imgsz, device=a.device, conf=0.001)
        print(f"FINAL TEST mAP@0.5: {metrics.box.map50:.4f}   precision: {metrics.box.mp:.4f}   recall: {metrics.box.mr:.4f}")
    else:
        print("Held-out test evaluation skipped. Use --evaluate-test once after finalizing the model on validation data.")


if __name__ == "__main__":
    main()
