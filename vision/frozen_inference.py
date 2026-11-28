"""Run the frozen development operating point with vision JSON schema 1.0."""
import argparse
import json
from pathlib import Path

from .pipeline import MammogramPipeline, annotate


def predict(pipeline, image):
    result, enhanced = pipeline.predict(image)
    lesions = [lesion for lesion in result['lesions'] if lesion['detection_confidence'] >= .05]
    for lesion in lesions:
        lesion['label'] = 'malignant' if lesion['malignancy_probability'] >= .36 else 'benign'
    maximum = max((lesion['malignancy_probability'] for lesion in lesions), default=0.)
    overall = ('malignant_suspected' if maximum >= .36 else 'benign') if lesions else 'no_lesion_detected'
    result['lesions'] = lesions
    result['summary'].update(num_lesions=len(lesions), max_malignancy_probability=maximum,
                             overall_label=overall, classifier_threshold=.36)
    return result, enhanced


def main():
    import cv2

    parser = argparse.ArgumentParser(description=__doc__)
    for name in ['image', 'detector', 'classifier', 'out']:
        parser.add_argument('--'+name, required=True, type=Path)
    args = parser.parse_args()
    pipeline = MammogramPipeline(args.detector, args.classifier, imgsz=1024,
                                 det_conf=.01, crop_pad=.10, max_lesions=10)
    result, enhanced = predict(pipeline, args.image)
    args.out.mkdir(parents=True, exist_ok=True)
    if not cv2.imwrite(str(args.out/'annotated.jpg'), annotate(enhanced, result)):
        raise OSError('Failed to write annotated mammogram')
    (args.out/'prediction.json').write_text(json.dumps(result, indent=2))


if __name__ == '__main__':
    main()
