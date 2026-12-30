# Identixia FaceSDK for Python

Python SDK for face recognition, liveness detection, and biometric verification in backend and desktop applications.

<!-- identixia-sample-links -->
See the [Identixia Face SDK sample apps](https://github.com/identixia-IDV/identixia-face-samples) for platform examples and [release downloads](https://github.com/identixia-IDV/identixia-face-samples/releases).

```bash
pip install identixia-facesdk==2.0.4
```

```python
from identixia_facesdk import FaceSDK, library_for
sdk = FaceSDK(library_for("/path/to/identixia-facesdk"))
context = sdk.open({"pipeline": "face.analyze.v1", "modelRoot": "/path/to/models", "licenseRef": "/path/to/grant.json"})
sdk.activate(open("/path/to/license.txt").read().strip())
reply = sdk.execute(context, {"schema": "ix.face/1", "operation": "detectFaces", "input": {"image": {"part": "photo"}}},
                    {"photo": open("face.jpg", "rb").read()})
sdk.close(context)
```

## Models, license, and grant

This package does not contain models. Download the edition you licensed:

```
https://downloads.identixia.com/facesdk/2.0.4/models/
```

Ship `catalog.ixm`, the model files, `license.txt`, and `grant.json` with the app or server.
A license key is required to open the models.
