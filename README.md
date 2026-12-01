# ADCS CubeSat 2U — Isaac Sim / Omniverse

Simulação **apresentável** de um CubeSat 2U em LEO (~500 km) com malha fechada de ADCS: **detumble → apontamento solar**, só **3 rodas de reação**, e um **distúrbio interativo** (teclas 1–6 / T) para a aula.

![HUD WebGL — CubeSat 2U, Terra, vetores e telemetria](docs/media/webgl_hud.png)

![Telemetria: detumble, apontamento solar e rejeição do tumble](docs/media/telemetry_overview.png)

Cena 3D no **NVIDIA Isaac Sim 4.5** (viewport RTX). Sem GPU, o mesmo controlador roda no **fallback WebGL** (`./run_fallback.sh`).

| Item | Escolha |
|---|---|
| Órbita | Circular LEO 500 km, *i* = 51,6° |
| Atuadores | 3 RWs no corpo (sem magnetorquer) |
| Sensores | Gyro/IMU, magnetômetro, CSS 6 faces, GPS |
| FSW | **Basilisk** `sunSafePoint` + `mrpFeedback` + `rwMotorTorque` (`bsk==2.12.2` via `uv sync`, ou pip no Python do Isaac) |
| Fallback FSW | PD in-repo (~80 linhas) se o `bsk` brigar com o numpy/protobuf do Isaac |
| Dinâmica | 6DOF rígido + Kepler; **não** usa dinâmica de spacecraft do Basilisk |

## Dois comandos (caixa RTX alugada)

Ubuntu limpo + driver NVIDIA + GPU. Isaac **não** precisa vir pré-instalado.

```bash
git clone https://github.com/igormenato/adcs-omniverse.git
cd adcs-omniverse
./install.sh          # uv sync + Isaac Sim 4.5.0 (Python 3.10 próprio) + bsk 2.12.2
./run_demo.sh         # abre o viewport; detumble 30 s → Sol; teclas 1–6 e T
```

Versões pinadas: **Python 3.10** (`.python-version` + `uv.lock`), **Isaac Sim 4.5.0** (CPython 3.10 **dele**, em `.venv-isaac`), **bsk==2.12.2**. EULA: o script exporta `OMNI_KIT_ACCEPT_EULA=YES`.

GPU na nuvem **sem** desktop:

```bash
./run_demo.sh --livestream    # WebRTC; cliente Omniverse Streaming / WebRTC
```

Sem NVIDIA / para ensaiar o HUD agora:

```bash
./run_fallback.sh             # http://127.0.0.1:8060/  (numpy + Three.js)
```

## Hardware

| | Isaac Sim 4.x (viewport) | Fallback numpy/WebGL |
|---|---|---|
| GPU | NVIDIA RTX-class, **≥ 8 GB VRAM** recomendado | **não precisa** |
| Driver | NVIDIA recente (produção, com OpenGL/Vulkan) | — |
| RAM | **~32 GB** recomendado | 4 GB chega |
| Disco | SSD, **~40 GB** livres (wheels + shader cache) | < 1 GB |
| CPU / OS | x86_64, Ubuntu 22.04+ (GLIBC ≥ 2.35) | `uv` + Python **3.10** (`.python-version`) |

Isaac Sim **4.x exige Python 3.10** (3.11 é Isaac 5.x). Esse Python é o do Isaac (`.venv-isaac`, pip `isaacsim`). O `uv` gerencia **outro** ambiente — fallback, testes e `record` — pinado em `.python-version` / `uv.lock`. Não misture `uv run` com o viewport.

## O que a demo faz

1. **0–30 s — DETUMBLING.** Rate-damping nas 3 RWs. O CubeSat começa girando (~20 °/s).
2. **30 s+ — APONTAMENTO SOLAR.** Face dourada **+Z** alinha com o Sol. PD/MRP nas mesmas rodas.
3. **Destaque da aula — distúrbio.** Segure `1`/`2`/`3` (eixo +X/Y/Z) ou `4`/`5`/`6` (−). `T` aplica um tumble aleatório. A seta **laranja** é o torque do usuário; o ADCS rejeita em malha fechada (no detumble mata ω; no sun-point recupera o ângulo).

Há um tumble **scriptado em t ≈ 48 s** no replay gravado, para o vídeo mesmo sem teclado.

### Teclas

| Tecla | Ação |
|---|---|
| `1` `2` `3` | Torque sustentado +X +Y +Z (corpo) enquanto segura |
| `4` `5` `6` | Idem, sentido contrário |
| `T` | Impulso de tumble aleatório (~18 °/s) |
| Botões no overlay | Igual às teclas |

Vetores na cena: **RGB = eixos do corpo**, amarelo = Sol (CSS), magenta = **B**, ciano = **ω**, laranja = **τ usuário**. Overlay: ω, RPM das rodas, erro solar, modo, FSW.

## O que falar em aula (2–3 min)

1. “CubeSat 2U em LEO a 500 km; a Terra está no fundo com tamanho angular realista — o satélite está no tamanho verdadeiro, a câmera é de chase.”
2. “ADCS só com três rodas de reação. Começamos em tumble: o modo detumble amortece ω.”
3. “Aos 30 s mudamos para apontamento solar: o +Z (face dourada / células) vai para o Sol.”
4. **Highlight:** “Agora eu aplico um torque com a tecla 2 — vejam a seta laranja e as rodas saturando. O controlador rejeita o distúrbio.”
5. “Sensores típicos de 2U: gyro, magnetômetro, CSS, GPS. FSW: módulos Basilisk (`sunSafePoint`, `mrpFeedback`, `rwMotorTorque`) **sem** a dinâmica do Basilisk — quem integra é o nosso 6DOF / Isaac.”
6. “Distúrbios ambientais: gradiente de gravidade + dipolo residual. Sem magnetorquer, sem star tracker, sem HIL.”

## Arquitetura (para a pergunta “por que não o 42 / Orekit?”)

```
sensores ruidosos  →  FSW (Basilisk ou PD)  →  u das 3 RWs
       ↑                                         ↓
  6DOF + Kepler + GG + dipolo  ←  τ_rw + τ_usuário
                ↓
     Isaac USD  /  WebGL  (só visualização + teclado)
```

Basilisk **não** roda `spacecraft` / MuJoCo ao lado do Isaac. Se `bsk` quebrar o Python do Isaac:

```bash
./run_demo.sh --engine pd
```

## Variáveis de ambiente

| Variável | Padrão | Função |
|---|---|---|
| `OMNI_KIT_ACCEPT_EULA` | `YES` | aceita EULA do Kit sem wizard |
| `NVIDIA_DRIVER_CAPABILITIES` | `all` | graphics + compute + utility no container/nuvem |
| `DISPLAY` | — | viewport local/VNC (`:0` ou `:1`) |
| `ISAAC_VENV` | `.venv-isaac` | CPython 3.10 **do Isaac** (pip `isaacsim`; não é o `.venv` do uv) |
| `__EGL_VENDOR_LIBRARY_FILENAMES` | ICD NVIDIA se existir | evita Mesa/llvmpipe na nuvem |
| `ISAAC_SIM_VERSION` | `4.5.0` | override do `install.sh` |

## Cloud GPU — pegadinhas

- **Sem `DISPLAY`:** `./run_demo.sh --livestream` (WebRTC). Xvfb **não** substitui RTX (software GL).
- **Desktop remoto:** XFCE/GNOME + VNC/DCV/noVNC, depois `export DISPLAY=:1` e `./run_demo.sh`.
- **EGL/Vulkan:** se a viewport abre preta, `nvidia-smi` tem que listar a GPU e o ICD deve ser NVIDIA, não Mesa.
- **Docker:** precisa `--gpus all` e `-e NVIDIA_DRIVER_CAPABILITIES=all`. Ver `Dockerfile` (imagem `nvcr.io/nvidia/isaac-sim:4.5.0`).
- **Primeira subida:** shader cache, 5–15 min. Disco SSD ajuda.
- **Python:** não use o 3.12 do sistema nem o `.venv` do uv para Isaac 4.x. Viewport = `.venv-isaac/bin/python`. Fallback/testes = `uv run`. Se `uv sync` disser `python-downloads` = `manual`, rode `uv python install` (baixa o 3.10 de `.python-version`).
- **RunPod/Vast:** escolha um template Ubuntu 22.04 + driver, não um container CUDA-only sem OpenGL, **ou** use `--livestream`.

### Docker (alternativa ao `install.sh`; Python do Isaac, não uv)

```bash
xhost +local:root
docker run --gpus all --rm \
  -e DISPLAY -e OMNI_KIT_ACCEPT_EULA=YES -e NVIDIA_DRIVER_CAPABILITIES=all \
  -v /tmp/.X11-unix:/tmp/.X11-unix -v "$PWD":/adcs -w /adcs \
  nvcr.io/nvidia/isaac-sim:4.5.0 \
  /isaac-sim/python.sh /adcs/isaac/run_adcs_demo.py
```

## Fallback (esta VM / notebook / ensaio)

Repo Python via **uv** (não pip/venv). Isaac não entra neste caminho. Sem uv: `curl -LsSf https://astral.sh/uv/install.sh | sh` (ou `./install.sh`).

```bash
uv python install && uv sync  # baixa 3.10 se downloads=manual; cria .venv
./run_fallback.sh             # uv python install + uv run python fallback/serve.py
# outro terminal:
uv run python fallback/record_demo.py   # JSON + gráficos em output/
```

Telemetria: `output/telemetry_overview.png`. Replay gravado aplica tumble em **t ≈ 48 s**.

## Modelo 3D do satélite (drop-in)

O corpo padrão é o CAD SolidWorks empacotado em [`assets/cubesat.glb`](assets/cubesat.glb) (**659 KiB**, era 20,8 MiB). Se você tiver outro modelo, copie para `assets/cubesat.*` — **não precisa mudar código**. Ver tamanhos e o `gltfpack` em [`assets/CUBESAT.md`](assets/CUBESAT.md).

Ordem de preferência:

1. `assets/cubesat.usd` / `.usda` / `.usdc`  (melhor no Isaac)
2. `assets/cubesat.gltf` / `.glb`
3. `assets/cubesat.obj`
4. `assets/cubesat.fbx`

Escala: se a malha estiver em **mm** (100×100×200) ou **cm** (10×10×20), o loader converte para metros e cabe no envelope 2U. Detalhes: [`assets/CUBESAT.md`](assets/CUBESAT.md).

O fallback WebGL carrega glTF/GLB/OBJ/FBX. USD fica no Isaac; para o HUD no browser, exporte também um `cubesat.glb`.

## Layout

```
.python-version  pyproject.toml  uv.lock
install.sh  run_demo.sh  run_fallback.sh
isaac/run_adcs_demo.py     # entry Isaac 4.x (SimulationApp primeiro)
src/adcs_sim/              # 6DOF, sensores, RWs, FSW factory
src/adcs_sim/controller_bsk.py   # só FSW Basilisk
src/adcs_sim/controller_pd.py    # PD in-repo
fallback/serve.py web/     # HUD PT + Three.js
assets/cubesat.*           # drop-in do CAD real (USD > glTF > OBJ > FBX)
assets/textures/           # Terra (Blue Marble / three.js)
assets/CUBESAT.md          # como substituir o placeholder
```

## Testes rápidos

```bash
uv python install && uv sync   # .python-version → 3.10 (mesmo com downloads=manual)
uv run python tests/test_controller.py
uv run python tests/test_dynamics.py
uv run python tests/test_mesh.py
```
