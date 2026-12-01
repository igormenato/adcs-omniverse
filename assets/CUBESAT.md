# Drop-in: modelo 3D do satélite real

O CAD SolidWorks (`MontagemSatV3.glb`, 21,81 MB) está empacotado em **`assets/cubesat.glb`** (659 KB). Isaac e o fallback WebGL procuram o stem `cubesat` — não o nome original do CAD.

Para substituir o modelo, copie o arquivo para **esta pasta** com o stem `cubesat`:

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

## Tamanho (antes / depois)

| | Antes (`MontagemSatV3.glb`) | Depois (`cubesat.glb`) |
|---|---|---|
| Arquivo | 21 806 292 bytes (20,79 MiB) | 674 784 bytes (659 KiB) |
| Redução | — | **32×** menor (~97 %) |
| Primitivas / tris | 64 prims, 463 680 tris | 18 prims únicas, mesmas instâncias |
| Vértices | 605 628 | 84 126 únicos (instancing) |
| Texturas | 3× PNG 2048² (1,49 MB) | 3× KTX2 UASTC 1024² (236 KB) |
| JSON | 167 KB pretty-print | 36 KB compacto, sem extras/câmera CAD |

Comando (gltfpack nativo v1.3, não o build npm — esse vem sem BasisU):

```bash
gltfpack -i MontagemSatV3.glb -o cubesat.glb \
  -cc -tc -tu -tl 1024 -tp -kn -km
```

- `-cc` — `EXT_meshopt_compression` (geometria)
- `-tc -tu` — KTX2 / Basis UASTC (qualidade; normal map 1024)
- `-tl 1024 -tp` — texturas no máximo 1024², potência de 2
- `-kn -km` — preserva nós e materiais nomeados (alumínio, latão, painel…)
- extras CAD / câmera ortográfica do SolidWorks foram removidos

Draco (`gltf-transform draco`) no topo do meshopt é *lossy* (re-quantiza). Não foi empilhado. Geometria fica em meshopt; o fallback WebGL já carrega meshopt + KTX2.

Não commitar de novo o GLB cru de 22 MB. Se o CAD mudar, rode o `gltfpack` acima e substitua `cubesat.glb`.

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

- **Isaac Sim:** USD nativo. glTF/OBJ/FBX entram como *reference* se o importer do Kit estiver ativo; senão exporte USD (File → Export no Isaac / CAD). O `cubesat.glb` packed usa `KHR_mesh_quantization` + `EXT_meshopt_compression` + `KHR_texture_basisu`. Se o importer do Kit não decodificar, exporte USD a partir deste GLB.
- **`./run_fallback.sh`:** glTF/GLB/OBJ/FBX. O HUD Three.js já liga MeshoptDecoder e KTX2Loader. USD não carrega no Three.js.

Texturas: coloque mapas ao lado do arquivo (mesmo diretório) ou embutidas no GLB/USD.
