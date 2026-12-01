# ADCS CubeSat 2U — Isaac Sim / Omniverse

Simulação **apresentável** de um CubeSat 2U em LEO (~500 km) com malha fechada de ADCS: **detumble → apontamento solar / hold / rate hold / nadir lite**, **3 rodas + MTQ dump**, HUD PT+EN, **arraste orbita a câmera**, **eclipse da Terra** (CSS apaga), e um **roteiro de aula de 2 min** no ecrã.

![HUD WebGL — CubeSat 2U, Terra, vetores e telemetria](docs/media/webgl_hud.png)

![Telemetria: detumble, apontamento solar e rejeição do tumble](docs/media/telemetry_overview.png)

Cena 3D no **NVIDIA Isaac Sim 4.5** (viewport RTX). Sem GPU, o mesmo controlador roda no **fallback WebGL** (`./run_fallback.sh`).

| Item | Escolha |
|---|---|
| Órbita | Circular LEO 500 km, *i* = 51,6° |
| Atuadores | 3 RWs + **MTQ dump** (`m = k h×B / \|B\|²`, τ = m×B). Coils/callouts no HUD. Sol visível (disco + bloom + sombra) |
| Sensores | Gyro/IMU, magnetômetro, CSS 6 faces, GPS |
| FSW | **Basilisk** `cssWlsEst` + `sunSafePoint` (MRP, eclipse) + `mrpFeedback` + `rwMotorTorque` + dump MTQ em B (`mtbMomentumManagementSimple` → `torque2Dipole` → `dipoleMapping` → `mtbFeedforward`). `bsk==2.12.2` via `uv sync` |
| Fallback FSW | PD in-repo (~80 linhas) se o `bsk` brigar com o numpy/protobuf do Isaac |
| Dinâmica | 6DOF rígido + Kepler; **não** usa dinâmica de spacecraft do Basilisk |

## Dois comandos (caixa RTX alugada)

Ubuntu limpo + driver NVIDIA + GPU. Isaac **não** precisa vir pré-instalado.

```bash
git clone https://github.com/igormenato/adcs-omniverse.git
cd adcs-omniverse
./install.sh          # uv sync + Isaac Sim 4.5.0 (Python 3.10 próprio) + bsk 2.12.2
./run_demo.sh         # viewport; auto 30 s detumble → Sol; D S H R N A / 1–6 T / câmera 7–0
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

Sequência **auto** (tecla `A` retoma):

1. **0–30 s — DETUMBLING.** Rate-damping nas 3 RWs. O CubeSat começa girando (~20 °/s).
2. **30 s+ — APONTAMENTO SOLAR.** Face dourada **+Z** alinha com o Sol. PD/MRP nas mesmas rodas.

Modos **manuais** (teclado ou botões no HUD — Isaac e WebGL iguais):

| Modo | Tecla | O que faz |
|---|---|---|
| Detumble | `D` | Amortece ω → 0 |
| Sun-point | `S` | +Z ao Sol (aquisição) |
| Sun-point hold | `H` | Hold solar mais firme (ganhos maiores) |
| Rate hold | `R` | Captura ω atual e segura |
| Nadir lite | `N` | −Z para a Terra (apontamento reduzido, sem yaw) |
| Auto | `A` | Volta à sequência 30 s → Sol |

3. **Destaque da aula — distúrbio.** Segure `1`/`2`/`3` (+X/Y/Z) ou `4`/`5`/`6` (−); solte e o ADCS amortece. Auto-repeat do teclado **não** trava o torque. `T` tumble. `[` `]` nível. **Arraste** o CubeSat para orbitar a câmera; **Shift-arraste** (ou os botões 1–6) ainda aplica τ. A seta **laranja** é o torque. Se as rodas saturam, os **MTQ descarregam momento no B**; `Esc` zera a sim (`W` ainda zera as rodas na hora).
4. **Eclipse.** `E` salta a anomalia para a umbra (a órbita de 95 min não cabe na demo). CSS vão a zero; sun-point **segura a taxa** em vez de perseguir um Sol inventado. `E` de novo volta ao lado diurno.
5. **Roteiro de 2 min.** `L` abre o cartão de aula (PT + EN). Aos ~0:36 aponta ao Sol; aos ~1:20 entra em eclipse; aos ~1:45 volta ao Sol.

Há um tumble **scriptado em t ≈ 48 s** no replay gravado, para o vídeo mesmo sem teclado.

### Teclas (Isaac = WebGL)

| Tecla | Ação |
|---|---|
| `D` `S` `H` `R` `N` `A` | Modos (acima) |
| Arrastar | Órbita a câmera em torno do CubeSat |
| Shift-arrastar o CubeSat | Torque no corpo enquanto segura; soltar → ADCS recupera |
| `1` `2` `3` | Torque sustentado +X +Y +Z (corpo) enquanto segura |
| `4` `5` `6` | Idem, sentido contrário |
| `T` | Impulso de tumble aleatório (~18 °/s) |
| `E` | Saltar para eclipse / lado diurno |
| `L` | Ligar/desligar roteiro de aula (2 min) |
| `[` `]` | Nível de distúrbio leve / médio / forte |
| `I` | Liga/desliga ruído de sensores |
| `C` / `7` `8` `9` `0` | Cicla câmera · chase / perfil / limbo / wide (`sun` no HUD) |
| `P` | Pausa a física |
| `W` | Zero instantâneo das rodas (atalho de demo; o dump de voo é MTQ) |
| `Esc` / `X` | Reset da sim (volta ao detumble auto) |
| Botões no overlay | Igual às teclas |

Vetores na cena: **RGB = eixos do corpo**, amarelo = Sol (CSS), magenta = **B**, ciano = **ω**, laranja = **τ usuário**. HUD desenhado PT+EN: modo, |ω|, erro solar/nadir, barras de RPM com saturação, ruído, câmera, distúrbio.

## O que falar em aula (2 min no ecrã, tecla `L`)

O cartão no viewport é o roteiro. Em voz:

1. “CubeSat 2U em LEO a 500 km; a Terra está no fundo com tamanho angular realista — o satélite está no tamanho verdadeiro, a câmera é de chase.”
2. “O Sol é um disco visível (bloom + flare). A Terra tem terminador; o CubeSat projeta sombra. Em eclipse a luz cai.”
3. “ADCS com três rodas de reação e dump de momento nos MTQ. Começamos em tumble: o modo detumble amortece ω.”
4. “Apontamento solar: o +Z (face dourada / células) vai para o Sol, e a câmera enquadra o disco.”
5. **Highlight:** “Aperto a tecla 2 — seta laranja. Solto: o ADCS rejeita o torque. Shift-arraste também. Se saturar, os magnetorquers descarregam momento no campo B.”
6. “`E`: a Terra tapa o Sol. CSS apagam; sem Sol o FSW segura a taxa, não inventa um vetor.”
7. “Modos extras: hold solar (`H`), hold de taxa (`R`), nadir lite (`N`). Sensores 2U: gyro, mag, CSS, GPS. FSW Basilisk (`cssWlsEst`, `sunSafePoint` MRP, dump MTQ no B) **sem** a dinâmica do Basilisk.”
8. “Dump: MTQ no B. Sem star tracker, sem HIL. `Esc` reseta a aula.”

## Arquitetura (para a pergunta “por que não o 42 / Orekit?”)

```
IMU/CSS ruidosos → cssWlsEst + sunSafePoint (σ_BR) + mrpFeedback
RW h, B          → MTQ dump (τ = m×B) + mtbFeedforward → rwMotorTorque
       ↑                                                      ↓
  6DOF + Kepler + GG + dipolo  ←  τ_rw + τ_mtq + τ_usuário
                ↓
     Isaac USD  /  WebGL  (dinâmica + viz; sem spacecraft Basilisk)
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
src/adcs_sim/controller_pd.py    # PD in-repo (5 modos)
src/adcs_sim/commands.py         # teclado/HUD compartilhado Isaac = WebGL
src/adcs_sim/hud_copy.py         # strings PT+EN
src/adcs_sim/camera.py           # presets chase/perfil/limbo/sol/wide
src/adcs_sim/lesson.py           # roteiro de aula 2 min (PT+EN)
fallback/serve.py web/     # HUD PT+EN + Three.js
assets/cubesat.*           # drop-in do CAD real (USD > glTF > OBJ > FBX)
assets/textures/           # Terra (Blue Marble / three.js)
assets/CUBESAT.md          # como substituir o placeholder
```

## Testes rápidos

```bash
uv python install && uv sync   # .python-version → 3.10 (mesmo com downloads=manual)
uv run python tests/test_controller.py
uv run python tests/test_modes.py
uv run python tests/test_eclipse.py
uv run python tests/test_dynamics.py
uv run python tests/test_mesh.py
uv run python tests/test_mtq.py
uv run python tests/test_scene_vis.py
uv run python tests/test_bsk_fsw.py
```
