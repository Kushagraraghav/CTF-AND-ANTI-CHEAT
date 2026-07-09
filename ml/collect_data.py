"""Simple webcam recorder to collect labeled frames for training.
Press 'c' to mark current frame as cheating (label=1), 'n' for normal (label=0), 'q' to quit.
Saves frames into `ml/data/frames/` and a CSV `ml/data/features.csv` will be created using extract_features.
"""
import os
import cv2
import time
import argparse
import csv
from ml.extract_features import extract_features_from_frame


def ensure_dirs(base='ml/data'):
    os.makedirs(os.path.join(base, 'frames'), exist_ok=True)
    return base


def main(out_dir='ml/data'):
    base = ensure_dirs(out_dir)
    cap = cv2.VideoCapture(0)
    idx = 0
    records = []
    print("Recording webcam. Press 'c' = cheating, 'n' = normal, 'q' = quit.")
    while True:
        ret, frame = cap.read()
        if not ret:
            break
        cv2.imshow('record', frame)
        k = cv2.waitKey(1) & 0xFF
        if k == ord('q'):
            break
        elif k == ord('c') or k == ord('n'):
            label = 1 if k == ord('c') else 0
            fname = f"frame_{int(time.time())}_{idx}.jpg"
            fpath = os.path.join(base, 'frames', fname)
            cv2.imwrite(fpath, frame)
            feats = extract_features_from_frame(frame)
            feats['label'] = label
            feats['filename'] = fname
            records.append(feats)
            idx += 1
            print(f"Saved {fname} label={label}")

    cap.release()
    cv2.destroyAllWindows()
    # Save CSV
    csv_path = os.path.join(base, 'features.csv')
    if records:
        keys = list(records[0].keys())
        with open(csv_path, 'w', newline='') as f:
            writer = csv.DictWriter(f, fieldnames=keys)
            writer.writeheader()
            for r in records:
                writer.writerow(r)
        print(f"Wrote {len(records)} rows to {csv_path}")
    else:
        print("No records collected")


if __name__ == '__main__':
    main()
