"""Train YOLOv8s on the full native training cohort and select on full development images."""
import argparse
import json
import os
from pathlib import Path
from tempfile import TemporaryDirectory
from zipfile import ZipFile

import numpy as np
import pandas as pd


def coverage(manifest, corrected, fingerprints, excluded):
    train = pd.read_csv(manifest, usecols=["split", "patient_id", "image_uid"])
    train = train.loc[train.split.eq("train")]
    dev = pd.read_csv(corrected, usecols=["split", "patient_id", "image_uid"])
    if (set(dev.split) != {"val"} or dev.image_uid.nunique() != 348 or
            not set(train.patient_id).isdisjoint(dev.patient_id)):
        raise ValueError("Development cohort changed or overlaps training")
    expected = set(train.image_uid) - set(excluded)
    actual = {row["uid"] for row in fingerprints}
    if len(fingerprints) != len(actual) or actual != expected:
        raise ValueError(f"Full native coverage required: expected {len(expected)}, received "
                         f"{len(actual)}, missing {len(expected - actual)}, extra {len(actual - expected)}")


def save_json(path, value):
    temporary = path.with_suffix(".tmp")
    temporary.write_text(json.dumps(value, indent=2) + "\n")
    os.replace(temporary, path)


def stage(root, train, dev, args, native, archive, dev_index, original, patch):
    import cv2

    for split in ("train", "val"):
        for folder in ("images", "labels"):
            (root / folder / split).mkdir(parents=True)
    training_counts = train.abnormality_type.value_counts()

    # Give extra centered/jittered views to small calcifications and the minority type.
    short_side = (train[patch.BOX_COLUMNS[2:]].to_numpy() -
                  train[patch.BOX_COLUMNS[:2]].to_numpy()).min(axis=1)
    small_calc = train.abnormality_type.eq("calc") & (short_side < 64)
    kinds = train.abnormality_type.unique()
    weighted_counts = {kind: int(training_counts[kind]) +
                       int((small_calc & train.abnormality_type.eq(kind)).sum()) for kind in kinds}
    goal = max(weighted_counts.values())
    repeats = {}
    for kind in kinds:
        indices = train.index[train.abnormality_type.eq(kind)]
        quotient, remainder = divmod(goal - weighted_counts[kind], len(indices))
        repeats.update({index: quotient + int(i < remainder) for i, index in enumerate(indices)})
    rng = np.random.default_rng(42)
    counts = {"train_images": 0, "val_images": 0, "train_calc_patches": 0,
              "train_mass_patches": 0, "train_full_fallback": 0, "val_full_fallback": 0,
              "hard_negative": 0}
    seen = {item["sha256"] for item in dev_index.values()}
    for split, cohort in (("train", train), ("val", dev)):
        for number, (uid, rows) in enumerate(cohort.groupby("image_uid", sort=True)):
            if split == "train":
                item = native[uid]
                source = args.raw_train / uid / Path(item["filename"]).name
                digest = patch.sha256(source)
                if digest != item["sha256"] or digest in seen:
                    raise ValueError("Training JPEG fingerprint mismatch or duplicate")
                seen.add(digest)
                image = patch.decode(cv2.imread(str(source), cv2.IMREAD_GRAYSCALE), rows)
            else:
                image = patch.read_dev(archive, dev_index, uid, rows)
            boxes = rows[patch.BOX_COLUMNS].to_numpy()
            if np.any(boxes[:, 2:] <= boxes[:, :2]):
                raise ValueError("Invalid source lesion box")
            use_full = min(image.shape) < patch.SIZE
            for j, (index, row) in enumerate(rows.iterrows()):
                if use_full and min(image.shape) < patch.SIZE:
                    break
                box = boxes[j]
                shifts = [(0, 0)]
                if split == "train":
                    views = int(small_calc.loc[index]) + repeats[index]
                    shifts.extend(rng.integers(-96, 97, size=(views, 2)))
                covered = False
                for k, shift in enumerate(shifts):
                    window = patch.window_at(box, image.shape, shift)
                    labels = patch.patch_labels(window, boxes)
                    if (labels is None or not len(labels) or
                            np.any(box[:2] < window[:2]) or np.any(box[2:] > window[2:])):
                        continue
                    patch.save_patch(root, split, f"lesion_{number:05}_{j}_{k}", image, window, labels)
                    if split == "train":
                        counts[f"train_{row.abnormality_type}_patches"] += 1
                    covered = True
                use_full |= not covered
            if use_full:
                h, w = image.shape
                centers = (boxes[:, :2] + boxes[:, 2:]) / (2 * np.array([w, h]))
                dimensions = (boxes[:, 2:] - boxes[:, :2]) / np.array([w, h])
                patch.save_patch(root, split, f"full_{number:05}", image, (0, 0, w, h),
                                 np.column_stack((centers, dimensions)))
                counts[f"{split}_full_fallback"] += 1
            counts[f"{split}_images"] += 1
            if split == "train" and min(image.shape) >= patch.SIZE:
                for box, score in patch.predict_native(original, image)[:10]:
                    if score < .05:
                        continue
                    window = patch.window_at(box, image.shape)
                    margin = boxes + [-64, -64, 64, 64]
                    labels = patch.patch_labels(window, margin)
                    x, y, r, b = window
                    if labels is not None and not len(labels) and np.mean(image[y:b, x:r] > 15) >= .5:
                        patch.save_patch(root, split, f"negative_{number:05}", image, window, labels)
                        counts["hard_negative"] += 1
                        break
    if not counts["hard_negative"]:
        raise ValueError("No annotation-clear tissue hard negatives were staged")
    patch.YAML.save(root / "dataset.yaml", {"path": str(root), "train": "images/train",
                    "val": "images/val", "names": {0: "lesion"}})
    return counts


def predict_complete(patch, model, image):
    import torch

    candidates = patch.predict_native(model, image)
    if min(image.shape) >= patch.SIZE:
        candidates.extend(patch.predict_patches(model, image))
    if not candidates:
        return []
    boxes = torch.tensor(np.stack([box for box, _ in candidates]), dtype=torch.float32)
    confidence = torch.tensor([score for _, score in candidates])
    return [candidates[i] for i in patch.nms(boxes, confidence, .50)[:100].tolist()]


def run(args):
    import random
    import torch

    from . import native_p2 as patch

    if not torch.cuda.is_available():
        raise RuntimeError("CUDA is required; use the authorized Colab runtime")
    if (patch.sha256(args.yolo) != patch.CHECKPOINTS["detector"][1] or
            patch.sha256(args.b4) != patch.CHECKPOINTS["classifier"][1] or
            patch.sha256(args.native_dev_archive) != patch.NATIVE_DEV_SHA):
        raise ValueError("Original checkpoints or development archive changed")

    class ResumableTrainer(patch.NativeP2Trainer):
        def save_model(self):
            # Keep the framework checkpoints for inference and full precision state for resume.
            if not super().save_model():
                return False
            state = torch.load(self.last, map_location="cpu", weights_only=False)
            state["optimizer"] = self.optimizer.state_dict()
            state["ankh"] = {
                "model": self.model.state_dict(), "ema": self.ema.ema.state_dict(),
                "scheduler": self.scheduler.state_dict(), "python": random.getstate(),
                "numpy": np.random.get_state(), "torch": torch.get_rng_state(),
                "cuda": torch.cuda.get_rng_state_all(),
                "loader": self.train_loader.generator.get_state(), "stop": bool(self.stop),
            }
            temporary = self.last.with_name("resume.tmp")
            torch.save(state, temporary)
            os.replace(temporary, self.last.with_name("resume.pt"))
            return True

        def resume_training(self, checkpoint):
            super().resume_training(checkpoint)
            if not self.resume:
                return
            state = checkpoint["ankh"]
            self.model.load_state_dict(state["model"])
            self.ema.ema.load_state_dict(state["ema"])
            self.scheduler.load_state_dict(state["scheduler"])
            self.add_callback("on_train_start", lambda trainer: trainer.restore_rng(state))

        def restore_rng(self, state):
            random.setstate(state["python"])
            np.random.set_state(state["numpy"])
            torch.set_rng_state(state["torch"].cpu())
            torch.cuda.set_rng_state_all([value.cpu() for value in state["cuda"]])
            self.train_loader.generator.set_state(state["loader"].cpu())
            # The epoch callback resets the iterator identically on fresh and resumed runs.

    train, _, dev = patch.load_cohorts(args.manifest, args.corrected)
    excluded = patch.incomplete_training_images(args.excluded_source_rows)
    train = train.loc[~train.image_uid.isin(excluded)]
    native = {row["uid"]: row for row in args.fingerprints}
    original = patch.YOLO(str(args.yolo))
    classifier = patch.load_b4(args.b4, "cuda")
    args.out.mkdir(parents=True, exist_ok=True)
    weights = args.out / "v8s" / "weights"
    root = args.out / "patches"
    identity = {name: patch.sha256(path) for name, path in {
        "source": Path(__file__), "manifest": args.manifest, "corrected": args.corrected,
        "native": args.native_train_fingerprints, "excluded": args.excluded_source_rows,
        "helpers": Path(patch.__file__),
    }.items()}
    identity.update(epochs=args.epochs, torch=str(torch.__version__), ultralytics=patch.ultralytics.__version__)
    staging = root / "staging.json"
    completion = args.out / "training_complete.json"
    with ZipFile(args.native_dev_archive) as archive:
        index = {item["uid"]: item for item in json.loads(archive.read("fingerprints.json"))["images"]}
        if staging.exists():
            recorded = json.loads(staging.read_text())
            if recorded["identity"] != identity or recorded["digest"] != patch.patch_digest(root):
                raise ValueError("Run identity or staged patch data changed")
        else:
            with TemporaryDirectory(dir=args.out, prefix=".patches-") as temporary:
                pending = Path(temporary) / "patches"
                counts = stage(pending, train, dev, args, native, archive, index, original, patch)
                config = pending / "dataset.yaml"
                dataset = patch.YAML.load(config)
                dataset["path"] = str(root)
                patch.YAML.save(config, dataset)
                recorded = {"identity": identity, "counts": counts, "digest": patch.patch_digest(pending)}
                save_json(pending / staging.name, recorded)
                pending.rename(root)
        resume = weights / "resume.pt"
        if not completion.exists() and resume.exists():
            state = torch.load(resume, map_location="cpu", weights_only=False)
            if state["ankh"]["stop"] or state["epoch"] + 1 >= args.epochs:
                save_json(completion, {"epoch": int(state["epoch"])})
            del state
        if not completion.exists():
            if resume.exists():
                trainer = ResumableTrainer(overrides={"model": str(resume), "resume": str(resume), "device": 0})
            else:
                trainer = ResumableTrainer(overrides=dict(
                    model=str(args.yolo), data=str(root / "dataset.yaml"), device=0,
                    imgsz=patch.SIZE, epochs=args.epochs, patience=15, batch=2, workers=0,
                    seed=42, deterministic=True, amp=True, optimizer="AdamW", lr0=.0003, nbs=2,
                    mosaic=0., fliplr=.5, scale=0., translate=0., hsv_h=0., hsv_s=0., hsv_v=0.,
                    val=True, plots=False, save_period=10, project=str(args.out), name="v8s", exist_ok=True))
            def reset_training_order(current):
                current.train_loader.generator.manual_seed(42 + current.epoch)
                current.train_loader.reset()

            trainer.add_callback("on_train_epoch_start", reset_training_order)
            trainer.train()
            save_json(completion, {"epoch": int(trainer.epoch)})
        groups = dev.groupby("image_uid", sort=True)
        metrics_path = args.out / "metrics.json"
        results = json.loads(metrics_path.read_text()) if metrics_path.exists() else {"checkpoints": {}}
        if "baseline" not in results:
            results["baseline"] = patch.evaluate(archive, index, groups, list(groups.groups),
                lambda image: patch.predict_native(original, image), classifier)
            save_json(metrics_path, results)
        for path in [weights / "best.pt", weights / "last.pt", *sorted(weights.glob("epoch*.pt"))]:
            if path.name in results["checkpoints"]:
                continue
            model = patch.YOLO(str(path))
            result = patch.evaluate(archive, index, groups, list(groups.groups),
                                    lambda image: predict_complete(patch, model, image), classifier)
            results["checkpoints"][path.name] = {"sha256": patch.sha256(path), **result}
            save_json(metrics_path, results)
        results["selected"] = max(results["checkpoints"], key=lambda name: (
            results["checkpoints"][name]["detector"]["map50_95"],
            results["checkpoints"][name]["detector"]["f1"]))
        save_json(metrics_path, results)


def main():
    parser = argparse.ArgumentParser(description=__doc__)
    for name in ("manifest", "corrected", "native-train-fingerprints", "excluded-source-rows"):
        parser.add_argument("--" + name, required=True, type=Path)
    for name in ("raw-train", "native-dev-archive", "yolo", "b4", "out"):
        parser.add_argument("--" + name, type=Path)
    parser.add_argument("--coverage-only", action="store_true")
    parser.add_argument("--epochs", type=int, choices=range(50, 101), default=75, metavar="50–100")
    args = parser.parse_args()
    args.fingerprints = json.loads(args.native_train_fingerprints.read_text())
    source = json.loads(args.excluded_source_rows.read_text())
    # Match incomplete_training_images: remove the entire native image with the unresolved row.
    excluded = {row["image_uid"] for row in source if row["split"] == "train"}
    coverage(args.manifest, args.corrected, args.fingerprints, excluded)
    print(f"Verified fingerprint roster coverage for {len(args.fingerprints)} eligible training images", flush=True)
    if not args.coverage_only:
        if any(getattr(args, name) is None for name in ("raw_train", "native_dev_archive", "yolo", "b4", "out")):
            parser.error("Training requires raw images, development archive, both checkpoints and an output path")
        args.out = args.out.resolve()
        run(args)


if __name__ == "__main__":
    main()
