import numpy as np
import torch

from app.vision.data import load, rows
from app.vision.guard import distance, patches, quality
from app.vision.inference import Predictor, observe


def extract():
    torch.set_num_threads(4)
    rng = np.random.default_rng(42)
    model = Predictor("int8")
    normals = [r for r in rows("train") if not r["label"]]
    pool = patches([load(normals[i]) for i in rng.choice(len(normals), 96, replace=False)]).flatten(
        0, 1
    )
    # Greedy farthest-first coreset, initialized at the first seeded sample.
    d = torch.full((len(pool),), 2.0)
    selected = []
    for _ in range(512):
        j = int(d.argmax())
        selected.append(j)
        d = torch.minimum(d, 1 - pool @ pool[j])
    bank = pool[selected]
    np.save("artifacts/bank.npy", bank.numpy())
    for split in ("cal", "val", "train"):
        data = rows(split)
        features = []
        for start in range(0, len(data), 16):
            ims = [load(r) for r in data[start : start + 16]]
            x = patches(ims)
            features.extend(
                torch.cat([distance(x, bank)[:, None], x.mean(1), x.amax(1)], 1).numpy()
            )
        np.savez(
            "artifacts/" + split + "-lab.npz",
            x=np.array(features),
            q=np.array([quality(load(r)) for r in data]),
            y=np.array([r["label"] for r in data]),
            s=np.array([observe(model(load(r)))["score"] for r in data]),
        )
        print(split, flush=True)


if __name__ == "__main__":
    extract()
