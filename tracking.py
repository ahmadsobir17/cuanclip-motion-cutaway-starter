"""Local single-speaker horizontal framing and FFmpeg crop filters."""

from collections.abc import Iterator
from pathlib import Path


_SAMPLE_STEP = 6  # 5 face searches per second at the normalized 30 fps.
_Face = tuple[int, int, int, int]


def _sample_faces(
    source: Path, width: int, height: int, frames: int,
) -> Iterator[tuple[int, list[_Face]]]:
    try:
        import cv2
    except ImportError as exc:
        raise ValueError("face tracking requires opencv-python-headless; install it and retry") from exc

    cascade = cv2.CascadeClassifier(str(Path(cv2.data.haarcascades) / "haarcascade_frontalface_default.xml"))
    if cascade.empty():
        raise ValueError("face detector data is missing; reinstall opencv-python-headless")
    if not source.is_file():
        raise ValueError("face tracking requires a local normalized video file")

    scale = min(1.0, 480 / height, 1280 / width)
    small_width, small_height = max(1, round(width * scale)), max(1, round(height * scale))
    capture = cv2.VideoCapture(str(source.absolute()), cv2.CAP_FFMPEG)
    try:
        if not capture.isOpened():
            raise ValueError("could not open the normalized video for face tracking; re-normalize the clip")
        for n in range(frames):
            if not capture.grab():
                raise ValueError("normalized video ended early during face tracking; re-normalize the clip")
            if n % _SAMPLE_STEP and n != frames - 1:
                continue
            ok, image = capture.retrieve()
            if not ok or image.shape[:2] != (height, width):
                raise ValueError("invalid normalized frames for face tracking; re-normalize the clip")
            small = cv2.resize(image, (small_width, small_height), interpolation=cv2.INTER_AREA)
            gray = cv2.cvtColor(small, cv2.COLOR_BGR2GRAY)
            detections = cascade.detectMultiScale(gray, scaleFactor=1.1, minNeighbors=5, minSize=(28, 28))
            yield n, [
                (round(x * width / small_width), round(y * height / small_height),
                 round(w * width / small_width), round(h * height / small_height))
                for x, y, w, h in detections
            ]
    finally:
        capture.release()


def track(source: Path, width: int, height: int, frames: int, target_width: int, target_height: int) -> list[int]:
    """Return one even horizontal crop origin per normalized 30 fps frame."""
    if frames < 1 or target_width < 1 or target_height < 1 or width < target_width or height != target_height:
        raise ValueError("face tracking requires a non-empty video normalized to the target height and at least the target width")
    points: list[tuple[int, float, float, int]] = []
    sample_count = 0
    for n, faces in _sample_faces(source, width, height, frames):
        sample_count += 1
        if len(faces) > 1:
            raise ValueError("multiple faces detected; choose a shot with only one speaker in view")
        if faces:
            x, y, w, h = faces[0]
            points.append((n, x + w / 2, y + h / 2, max(w, h)))

    if not points:
        raise ValueError("no frontal face found; choose a clip with one clearly visible, well-lit speaker")

    # Permit isolated detection misses, not long extrapolations or clips
    # with a face missing from more than a quarter of the sampled frames.
    if (
        len(points) * 4 < sample_count * 3
        or points[0][0] > _SAMPLE_STEP
        or frames - 1 - points[-1][0] > _SAMPLE_STEP
        or any(right[0] - left[0] > 2 * _SAMPLE_STEP for left, right in zip(points, points[1:]))
    ):
        raise ValueError("face coverage is incomplete; trim to a shot where one speaker faces the camera throughout")

    centers = [points[0][1]] * points[0][0]
    for (n0, c0, y0, size0), (n1, c1, y1, size1) in zip(points, points[1:]):
        # Reject conspicuous cuts/identity changes rather than bridging them.
        # This is a geometric continuity check, not face recognition.
        max_jump = max(target_width / 3, size0, size1) * max(1, (n1 - n0) / _SAMPLE_STEP)
        if max(abs(c1 - c0), abs(y1 - y0)) > max_jump:
            raise ValueError("face track jumps between positions; trim to one continuous shot of one speaker")
        centers.extend(c0 + (c1 - c0) * (n - n0) / (n1 - n0) for n in range(n0, n1))
    centers.extend([points[-1][1]] * (frames - points[-1][0]))
    # A short symmetric mean damps detector jitter without trailing the
    # speaker. Shrink the window at the ends to preserve the endpoint frames.
    smoothed = []
    for n in range(frames):
        radius = min(_SAMPLE_STEP // 2, n, frames - 1 - n)
        smoothed.append(sum(centers[n - radius:n + radius + 1]) / (2 * radius + 1))
    max_x = (width - target_width) // 2 * 2
    return [min(max_x, max(0, 2 * round((center - target_width / 2) / 2))) for center in smoothed]


def crop_filter(xs: list[int], width: int = 720, height: int = 1280) -> str:
    """Build a frame-indexed FFmpeg filter without per-frame sidecar files."""
    if type(width) is not int or type(height) is not int or width < 1 or height < 1:
        raise ValueError("crop width and height must be positive integers")
    if not xs or any(type(x) is not int or x < 0 or x % 2 for x in xs):
        raise ValueError("crop requires a non-empty list of non-negative even integer origins")
    runs = [(0, xs[0])]
    for frame, x in enumerate(xs[1:], start=1):
        if x != runs[-1][1]:
            runs.append((frame, x))

    def branch(first: int, stop: int) -> str:
        if stop - first == 1:
            return str(runs[first][1])
        mid = (first + stop) // 2
        return f"if(lt(n,{runs[mid][0]}),{branch(first, mid)},{branch(mid, stop)})"

    # Coalesce repeats and use a balanced tree: O(log runs) comparisons per
    # frame, with shallow nesting even for a full 60-second Starter clip.
    return f"crop=w={width}:h={height}:x='{branch(0, len(runs))}':y=0"
