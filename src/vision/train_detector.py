"""Stage 1: fine-tune YOLOv8 to localise lesions (one class, or mass + calcification)."""
import argparse
import os
import time
from pathlib import Path

from ultralytics import YOLO
from ultralytics.utils import YAML


STOP_MARKER = "STOPPED_FOR_TIME"


def time_guard(budget_hours, run_dir, start=None, clock=time.monotonic, stop=None):
    """Return an on_model_save callback that ends the process once the budget is spent.

    It fires right after Ultralytics writes weights/last.pt for an epoch, so that
    checkpoint still holds the optimizer state and can be resumed in a new session
    (Kaggle stops sessions after 12 hours). Ultralytics' own `time=` option instead
    finishes training and strips the optimizer, which cannot be resumed.
    """
    start = clock() if start is None else start
    stop = stop or (lambda: os._exit(0))

    def callback(trainer):
        elapsed = (clock() - start) / 3600
        if elapsed < budget_hours:
            return
        epoch = getattr(trainer, "epoch", -1) + 1
        Path(run_dir).mkdir(parents=True, exist_ok=True)
        (Path(run_dir) / STOP_MARKER).write_text(
            f"stopped after epoch {epoch} at {elapsed:.2f} h; resume from weights/last.pt\n")
        print(f"Time budget of {budget_hours} h reached after epoch {epoch}; "
              "stopping with a resumable weights/last.pt", flush=True)
        stop()

    return callback


def main():
    ap = argparse.ArgumentParser()
    ap.add_argument("--data", type=Path, default=Path("data/detector/dataset.yaml"))
    ap.add_argument("--model", default="yolov8s.pt")
    ap.add_argument("--imgsz", type=int, default=1024)
    ap.add_argument("--epochs", type=int, default=50)
    ap.add_argument("--batch", type=int, default=8, help="lower if you run out of GPU memory")
    ap.add_argument("--device", default="0", help="GPU id, or 'cpu'")
    ap.add_argument("--project", default="runs/detector")
    ap.add_argument("--name", default="yolov8s_lesion")
    ap.add_argument("--patience", type=int, default=20)
    ap.add_argument("--resume", type=Path, help="resume an interrupted last.pt checkpoint")
    ap.add_argument("--time-budget-hours", type=float, default=0,
                    help="stop after the first epoch that ends past this many hours (0 = no limit)")
    ap.add_argument("--workers", type=int, default=8)
    if __package__:
        from .config import parse_args
    else:
        from config import parse_args
    a = parse_args(ap)

    # Historical YAML embeds a Colab-only absolute path. Resolve against the
    # file's location without editing the archived dataset configuration.
    config = YAML.load(a.data)
    config["path"] = str(a.data.resolve().parent)
    data = a.data.resolve()
    if YAML.load(data).get("path") != config["path"]:
        data = data.with_name("dataset_runtime.yaml")
        YAML.save(data, config)
    project = Path(a.project).resolve()
    run = project / a.name
    (run / STOP_MARKER).unlink(missing_ok=True)
    if a.resume:
        if a.resume.resolve() != (run / "weights" / "last.pt").resolve():
            ap.error("Resume from weights/last.pt in the requested run directory.")
        model = YOLO(str(a.resume.resolve()))
        state = model.ckpt
        if not state.get("optimizer") or state.get("epoch", -1) < 0:
            ap.error("This is a finished or stripped checkpoint. Resume requires an interrupted last.pt.")
        previous = state["train_args"]
        previous_project = Path(previous["project"])
        if not previous_project.is_absolute() or previous_project / previous["name"] != run:
            ap.error("Resume requires the original absolute run path recorded in last.pt.")
        if Path(previous["data"]) != data:
            ap.error("Resume requires the same resolved dataset path recorded in last.pt.")
        if a.time_budget_hours:
            model.add_callback("on_model_save", time_guard(a.time_budget_hours, run))
        model.train(resume=True, device=a.device)
    else:
        if run.exists():
            ap.error("The detector output already exists. Resume it or choose a fresh name.")
        model = YOLO(a.model)
        if a.time_budget_hours:
            model.add_callback("on_model_save", time_guard(a.time_budget_hours, run))
        model.train(
            data=str(data), imgsz=a.imgsz, epochs=a.epochs, batch=a.batch, device=a.device,
            project=str(project), name=a.name, patience=a.patience, seed=42, workers=a.workers,
            # Preserve the augmentations used in the historical Colab run.
            hsv_h=0.0, hsv_s=0.0, hsv_v=0.2, flipud=0.0, fliplr=0.5, degrees=0.0, scale=0.3,
        )
    best = YOLO(str(model.trainer.best))
    metrics = best.val(data=str(data), split="val", imgsz=model.trainer.args.imgsz,
                       device=a.device, conf=0.001, project=str(run), name="validation")
    print(f"val mAP@0.5: {metrics.box.map50:.4f}   precision: {metrics.box.mp:.4f}   recall: {metrics.box.mr:.4f}")


if __name__ == "__main__":
    main()
