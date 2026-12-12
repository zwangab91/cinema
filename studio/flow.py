"""Motion between the two key frames of a shot, for the morph in studio.motion.

    python -m studio.flow films/tianmu [--only B01 ...] [--force]

For every shot with a second pose (pose2 / pre2) whose two frames exist, writes
work/<film>/flow/<shot>.npy: a field f with frame_b(x + f(x)) ~ frame_a(x).  It is zero where
nothing moves, and fades to zero where the two frames do not correspond, so that the morph falls
back to a plain dissolve there.

The estimate is RAFT (torchvision; weights in models/raft, see studio.fetch).  A shot without a
flow file gets a much rougher estimate in studio.motion, which ghosts on faces.
"""
import argparse
import time

import cv2
import numpy as np

from . import load_film, models_dir, work_dir

RW, RH = 960, 544   # the size the network sees (both divisible by 8)


def sstep(a, b, x):
    t = np.clip((x - a) / (b - a), 0.0, 1.0)
    return t * t * (3 - 2 * t)


def network():
    import torch
    from torchvision.models.optical_flow import raft_large
    net = raft_large(weights=None)
    net.load_state_dict(torch.load(models_dir() / "raft" / "raft_large.pth", map_location="cpu", weights_only=True))
    return net.eval()


def estimate(net, a, b, updates=16):
    """(flow at the size of a, share of the picture that moves, share where the frames do not correspond)."""
    import torch
    h, w = a.shape[:2]

    def prep(im):
        x = cv2.cvtColor(cv2.resize(im, (RW, RH), interpolation=cv2.INTER_AREA), cv2.COLOR_BGR2RGB).astype(np.float32) / 127.5 - 1
        return torch.from_numpy(x).permute(2, 0, 1)[None]

    ta, tb = prep(a), prep(b)
    with torch.no_grad():
        fab = net(ta, tb, num_flow_updates=updates)[-1][0].permute(1, 2, 0).numpy()
        fba = net(tb, ta, num_flow_updates=updates)[-1][0].permute(1, 2, 0).numpy()
    gx, gy = np.meshgrid(np.arange(RW, dtype=np.float32), np.arange(RH, dtype=np.float32))
    back = cv2.remap(fba, gx + fab[..., 0], gy + fab[..., 1], cv2.INTER_LINEAR, borderMode=cv2.BORDER_REPLICATE)
    err = np.linalg.norm(fab + back, axis=2)           # there and back again should end where it started
    ok = cv2.GaussianBlur(sstep(12.0, 4.0, err).astype(np.float32), (0, 0), 4)
    f = cv2.GaussianBlur(fab * ok[..., None], (0, 0), 2)
    f = cv2.resize(f, (w, h), interpolation=cv2.INTER_LINEAR)
    f[..., 0] *= w / RW
    f[..., 1] *= h / RH
    return f.astype(np.float32), float((np.linalg.norm(f, axis=2) > 2).mean()), float((err > 8).mean())


def main(argv=None):
    ap = argparse.ArgumentParser()
    ap.add_argument("film")
    ap.add_argument("--only", nargs="*")
    ap.add_argument("--force", action="store_true")
    a = ap.parse_args(argv)
    film = load_film(a.film)
    wd = work_dir(film.SLUG)
    (wd / "flow").mkdir(exist_ok=True)
    net = None
    for s in film.all_shots():
        if not (s.get("pose2") or s.get("pre2")) or s.get("recede") or (a.only and s["id"] not in a.only):
            continue
        pa, pb, out = wd / "stills" / f"{s['id']}.png", wd / "stills" / f"{s['id']}b.png", wd / "flow" / f"{s['id']}.npy"
        if not (pa.exists() and pb.exists()):
            continue
        if out.exists() and not a.force and out.stat().st_mtime > max(pa.stat().st_mtime, pb.stat().st_mtime):
            continue
        net = net or network()
        t0 = time.time()
        img, img2 = cv2.imread(str(pa)), cv2.imread(str(pb))
        if img2.shape != img.shape:
            img2 = cv2.resize(img2, (img.shape[1], img.shape[0]), interpolation=cv2.INTER_CUBIC)
        f, moving, lost = estimate(net, img, img2)
        np.save(out, f.astype(np.float16))
        n = np.linalg.norm(f, axis=2)
        print(f"{s['id']}: moves {moving:.1%} of the frame, up to {n.max():.0f} px; no match in {lost:.1%}  ({time.time() - t0:.0f}s)", flush=True)


if __name__ == "__main__":
    main()
