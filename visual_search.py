import base64, io, hashlib
from functools import lru_cache
import numpy as np
import onnxruntime as ort
from PIL import Image,ImageOps

@lru_cache(maxsize=1)
def model():
    return ort.InferenceSession('runtime/ai/clip.onnx',providers=['CPUExecutionProvider'])

cache={}
def embed(photo):
    key=hashlib.sha256(photo.encode()).digest()
    if key not in cache:
        img=Image.open(io.BytesIO(base64.b64decode(photo.split(',')[-1]))).convert('RGB')
        crop=ImageOps.fit(img,(224,224),method=Image.Resampling.BICUBIC)
        a=(np.asarray(crop)/255-[.48145,.45783,.40821])/[.26863,.26130,.27578]
        net=model()
        v=net.run(None,{net.get_inputs()[0].name:a.transpose(2,0,1)[None].astype('float32')})[0].flatten()
        if len(cache)>1500:cache.clear()
        cache[key]=v/np.linalg.norm(v)
    return cache[key]

def match(photo,parts):
    available=[x for x in parts if x.get('photo') and not x.get('archived')]
    if not available:return []
    vec=embed(photo)
    return sorted(available,key=lambda x:float(vec@embed(x['photo'])),reverse=True)[:5]
