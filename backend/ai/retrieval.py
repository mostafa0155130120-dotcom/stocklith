"""Local multilingual E5 retrieval. Stock and price never enter the index."""

from pathlib import Path
from functools import lru_cache
import os, threading, hashlib
import numpy as np
import onnxruntime as ort
from tokenizers import Tokenizer

folder = Path(__file__).resolve().parent / "runtime" / "ai"


def document(x):
    return " ".join(
        str(x.get(k) or "")
        for k in ("cat", "sub", "name", "brand", "code", "alias", "vehicle", "origin")
    ).strip()


class Index:
    def __init__(self):
        opts = ort.SessionOptions()
        opts.intra_op_num_threads = 5
        self.net = ort.InferenceSession(
            str(folder / "e5.onnx"), opts, providers=["CPUExecutionProvider"]
        )
        self.tokenizer = Tokenizer.from_file(str(folder / "tokenizer.json")).compile()
        self.matrix = np.empty((0, 384), dtype=np.float32)
        self.ids = []
        self.lock = threading.Lock()
        self.texts = {}

    def encode(self, strings):
        tokens = self.tokenizer.encode_batch(strings)
        width = min(64, max(len(t.ids) for t in tokens))
        ids = np.ones((len(tokens), width), dtype=np.int64)
        for i, t in enumerate(tokens):
            ids[i, : min(width, len(t.ids))] = t.ids[:width]
        masks = (ids != 1).astype(np.int64)
        inputs = {"input_ids": ids, "attention_mask": masks, "token_type_ids": np.zeros_like(ids)}
        hidden = self.net.run(
            None, {node.name: inputs[node.name] for node in self.net.get_inputs()}
        )[0]
        pooled = (hidden * masks[..., None].astype("float32")).sum(axis=1)
        return pooled / np.maximum(np.linalg.norm(pooled, axis=1, keepdims=True), 1e-9)

    def rebuild(self, parts, cache):
        with self.lock:
            self.texts = {i: document(x) for i, x in parts.items()}
            self.ids = list(parts)
            self.matrix = np.empty((len(parts), 384), dtype=np.float32)
            saved = {}
            for file in [folder / "initial.npz", cache]:
                if file.exists():
                    with np.load(file, allow_pickle=False) as data:
                        saved.update(zip(data["hash"], data["vectors"]))
            hashes = [hashlib.sha256(s.encode()).hexdigest() for s in self.texts.values()]
            todo = {}
            for j, h in enumerate(hashes):
                if h in saved:
                    self.matrix[j] = saved[h]
                else:
                    todo.setdefault(h, []).append(j)
            jobs = sorted(todo.values(), key=lambda a: len(self.texts[self.ids[a[0]]]))
            for start in range(0, len(jobs), 32):
                batch = jobs[start : start + 32]
                vecs = self.encode(["passage: " + self.texts[self.ids[js[0]]] for js in batch])
                for js, v in zip(batch, vecs):
                    self.matrix[js] = v
                if start % 1024 == 0:
                    print("Embeddings", start, len(jobs), flush=True)
            if todo:
                temp = cache.with_suffix(".tmp.npz")
                np.savez(temp, hash=np.array(hashes), vectors=self.matrix.astype("float16"))
                os.replace(temp, cache)

    def update(self, x):
        i = x["id"]
        text = document(x)
        if self.texts.get(i) == text:
            return
        with self.lock:
            vec = self.encode(["passage: " + text])
            if i in self.texts:
                self.matrix[self.ids.index(i)] = vec[0]
            else:
                self.ids.append(i)
                self.matrix = np.vstack((self.matrix, vec))
            self.texts[i] = text

    @lru_cache(maxsize=192)
    def query(self, q):
        return self.encode(["query: " + q])[0]

    def nearest(self, q, n=24):
        with self.lock:
            scores = np.einsum("ij,j->i", self.matrix, self.query(q))
            return [(self.ids[i], float(scores[i])) for i in np.argsort(-scores)[:n]]
