"""Exercise real MediaPipe models on user-supplied RGB photos, not a live camera."""
import argparse
import cv2
import mediapipe as mp
import numpy as np
from inputs import HeadPointer, process_frame


def main():
    cli = argparse.ArgumentParser()
    cli.add_argument('--hand', required=True, help='photo of one index-finger pointing gesture')
    cli.add_argument('--head', required=True, help='portrait of one person facing the camera')
    cli.add_argument('--fist', help='optional photo of a fist which must not select')
    args = cli.parse_args()
    for mode, path in [('hand', args.hand), ('head', args.head)]:
        image = cv2.imread(path)
        assert image is not None, path
        h, w = image.shape[:2]
        shifted = cv2.warpAffine(image, np.float32([[1, 0, .065*w], [0, 1, -.045*h]]), (w, h))
        model = (mp.solutions.hands.Hands(static_image_mode=True, max_num_hands=2,
                    min_detection_confidence=.7) if mode == 'hand'
                 else mp.solutions.face_mesh.FaceMesh(static_image_mode=True, max_num_faces=2,
                    min_detection_confidence=.65))
        with model:
            head = HeadPointer()
            first = process_frame(image, cv2, model, mode, head)
            second = process_frame(shifted, cv2, model, mode, head)
            assert first is not None and second is not None
            assert first[0] - second[0] > .03, (first, second)
            assert process_frame(np.zeros_like(image), cv2, model, mode, head) is None
            if mode == 'hand' and args.fist:
                assert process_frame(cv2.imread(args.fist), cv2, model, mode, head) is None
        print(f'{mode}: {first} -> {second}; blank frame blocked')


if __name__ == '__main__':
    main()
