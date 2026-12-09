"""Start PubCast with a stand-in webcam for browser tests.

The Studio's tracker opens the host camera with cv2.VideoCapture. This launcher replaces
that one class before PubCast starts, so the real tracker, server routes and Studio page
run unchanged while the "camera" shows whatever picture the test last wrote to
PUBCAST_TEST_CAMERA_FRAME. Writing a new picture is how the test moves the performer.
"""
import os
import sys
import time

import cv2
import numpy as np

FRAME = os.environ["PUBCAST_TEST_CAMERA_FRAME"]
# A slower stand-in camera leaves CPU for the browser's renderer and recorder on small test machines.
INTERVAL = 1 / float(os.environ.get("PUBCAST_TEST_CAMERA_FPS") or 24)


class PictureCamera:
    def __init__(self, *_):
        self._stamp, self._picture = None, np.full((480, 640, 3), 128, np.uint8)

    def isOpened(self):
        return True

    def set(self, *_):
        return True

    def get(self, *_):
        return 0

    def read(self):
        time.sleep(INTERVAL)
        try:
            stamp = os.stat(FRAME).st_mtime_ns
            if stamp != self._stamp:
                picture = cv2.imread(FRAME)
                if picture is not None:
                    self._stamp, self._picture = stamp, picture
        except OSError:
            pass
        return True, self._picture.copy()

    def release(self):
        pass


cv2.VideoCapture = PictureCamera

if __name__ == "__main__":
    import uvicorn

    sys.argv = ["uvicorn", *sys.argv[1:]]
    sys.exit(uvicorn.main())
