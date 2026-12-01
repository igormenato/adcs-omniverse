# Drop-in: modelo 3D do satélite real

Substitua o CubeSat caixa-placeholder copiando o arquivo para **esta pasta** com o stem `cubesat`:

```
assets/cubesat.usd      ← preferido (Isaac / Omniverse)
assets/cubesat.usda
assets/cubesat.usdc
assets/cubesat.gltf     ← fallback WebGL
assets/cubesat.glb
assets/cubesat.obj
assets/cubesat.fbx
```

Prioridade (só o primeiro encontrado é usado): **USD/USDA/USDC → glTF/GLB → OBJ → FBX**.

## Escala 2U

O visual é **10 × 10 × 20 cm** (eixo longo = corpo +Z, face solar).

Se a malha veio de CAD em **milímetros** (ex.: 100 × 100 × 200) ou **centímetros** (10 × 10 × 20), o loader converte para metros sozinho:

| Maior aresta da AABB | Interpretação | Fator |
|---|---|---|
| ≤ 2 | já está em metros | 1 |
| 5 – 40 | centímetros | × 0,01 |
| > 40 | milímetros | × 0,001 |

Depois disso, se o modelo ainda for maior que ~2U, ele é reduzido para o envelope de 20 cm. Um 1U em metros **não** é inflado.

O mesh é centrado na origem do corpo (CG visual).

## Isaac vs fallback WebGL

- **Isaac Sim:** USD nativo. glTF/OBJ/FBX entram como *reference* se o importer do Kit estiver ativo; senão exporte USD (File → Export no Isaac / CAD).
- **`./run_fallback.sh`:** glTF/GLB/OBJ/FBX. USD não carrega no Three.js — exporte um `.glb` com o mesmo nome se quiser o modelo no HUD web.

Texturas: coloque mapas ao lado do arquivo (mesmo diretório) ou embutidas no GLB/USD.

Não commitar binários gigantes (> ~20 MB) sem LFS.
