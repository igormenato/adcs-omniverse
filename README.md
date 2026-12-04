# ADCS CubeSat 2U — Isaac Sim / Omniverse

Simulação **apresentável** de um CubeSat 2U em LEO (~500 km) com malha fechada de ADCS: **detumble → apontamento solar**, **3 rodas + MTQ dump**, HUD de aula (D / S / Auto, 1–3 ou T, câmeras, Esc; extras em **Mais**), **arraste orbita a câmera**, e vídeo headless/livestream para o professor.

![HUD WebGL — CubeSat 2U, Terra, vetores e telemetria](docs/media/webgl_hud.png)

![Telemetria: detumble, apontamento solar e rejeição do tumble](docs/media/telemetry_overview.png)

Cena 3D no **NVIDIA Isaac Sim 6.2** (viewport RTX). Sem GPU, o mesmo controlador roda no **fallback WebGL** (`./run_fallback.sh`).

| Item | Escolha |
|---|---|
| Órbita | Circular LEO 500 km, *i* = 51,6° |
| Atuadores | 3 RWs + **MTQ dump** (`m = k h×B / \|B\|²`, τ = m×B). Coils no satélite. Sol visível (disco + bloom + sombra) |
| Sensores | Gyro/IMU, magnetômetro, CSS 6 faces, GPS |
| FSW | **Basilisk** `cssWlsEst` + `sunSafePoint` (MRP, eclipse) + `mrpFeedback` + `rwMotorTorque` + dump MTQ em B (`mtbMomentumManagementSimple` → `torque2Dipole` → `dipoleMapping` → `mtbFeedforward`). `bsk==2.12.2` via `uv sync` |
| FSW nos dois caminhos | **Basilisk obrigatório** — mesma pilha no viewport e no fallback WebGL |
| Dinâmica | **Basilisk** `spacecraft` (RK4) + gravidade, `GravityGradientEffector`, RWs, MTQs, dipolo residual; órbita semeada por Kepler |

## Dois comandos (caixa RTX alugada)

Ubuntu limpo + driver NVIDIA + GPU. Isaac **não** precisa vir pré-instalado.

```bash
git clone https://github.com/igormenato/adcs-omniverse.git
cd adcs-omniverse
./install.sh          # uv sync + Isaac Sim 6.2.0.0 (Python 3.12 próprio) + bsk 2.12.2
./run_demo.sh         # viewport; auto 30 s detumble → Sol; D S A / 1–3 T / câmera 7–0 / Esc / M
```

Versões pinadas: **Python 3.12** (`.python-version` + `uv.lock`), **Isaac Sim 6.2.0.0** (CPython 3.12 **dele**, em `.venv-isaac`), **bsk==2.12.2** (wheel `abi3`, instala em 3.12). EULA: o script exporta `OMNI_KIT_ACCEPT_EULA=YES`.

### Professor — vídeo sem desktop (caixa RTX)

GPU na nuvem, sem `DISPLAY`. Escolha **um**:

```bash
# 1) Assistir no laptop (WebRTC). Cliente: Isaac Sim WebRTC Streaming Client.
./run_demo.sh --livestream
# nuvem: PUBLIC_IP=<ip-público> ./run_demo.sh --livestream
# portas: TCP 49100 (sinal) + UDP 47998 (stream). NVENC; não A100.

# 2) Gravado, 90 s, mp4 para passar na aula.
./run_demo.sh --record                      # output/adcs_class.mp4
./run_demo.sh --record aula.mp4 --duration 120
```

Docs do cliente: https://docs.isaacsim.omniverse.nvidia.com/latest/installation/manual_livestream_clients.html

Sem NVIDIA / para ensaiar o HUD agora:

```bash
./run_fallback.sh             # http://127.0.0.1:8060/  (numpy + Three.js)
```

### Windows 10/11 (PowerShell)

Os scripts `.sh` são Linux. No Windows use os equivalentes `.ps1` (PowerShell 5.1+).
Para o viewport Isaac: GPU NVIDIA RTX, driver recente e **long paths** habilitado
(o `install.ps1` habilita via UAC; aceite o prompt e reinicie o terminal). WSL não
serve para o viewport RTX; use o Windows nativo (WSL só para fallback/testes).

```powershell
git clone https://github.com/igormenato/adcs-omniverse.git
cd adcs-omniverse
powershell -ExecutionPolicy Bypass -File .\install.ps1   # uv + fallback + Isaac 6.2
.\run_demo.ps1                                           # viewport; D S A / 1-3 T / camera 7-0 / Esc / M
.\run_fallback.ps1                                       # sem GPU: http://127.0.0.1:8060/
```

Se a execution policy bloquear os demais scripts:

```powershell
powershell -ExecutionPolicy Bypass -File .\run_demo.ps1
powershell -ExecutionPolicy Bypass -File .\run_fallback.ps1
```

Só o fallback (sem Isaac, ~1 GB): `.\install.ps1 -SkipIsaac`.
Vídeo/livestream: `.\run_demo.ps1 --record` (precisa de `ffmpeg` no `PATH`) ou
`.\run_demo.ps1 --livestream`. O livestream usa as mesmas portas TCP 49100 /
UDP 47998; libere no Windows Firewall.

## Hardware

| | Isaac Sim 6.x (viewport) | Fallback numpy/WebGL |
|---|---|---|
| GPU | NVIDIA RTX-class, **≥ 8 GB VRAM** recomendado | **não precisa** |
| Driver | NVIDIA recente (produção, com OpenGL/Vulkan) | — |
| RAM | **~32 GB** recomendado | 4 GB chega |
| Disco | SSD, **~40 GB** livres (wheels + shader cache) | < 1 GB |
| CPU / OS | x86_64, Ubuntu 22.04+ (GLIBC ≥ 2.35) ou Windows 11 | `uv` + Python **3.12** (`.python-version`) |

Isaac Sim **6.2 exige Python 3.12**. Esse Python é o do Isaac (`.venv-isaac`, pip `isaacsim`). O `uv` gerencia **outro** ambiente — fallback, testes e `record` — também em 3.12 (`.python-version` / `uv.lock`). Não misture `uv run` com o viewport.

## O que a demo faz

Sequência **auto** (tecla `A` retoma):

1. **0–30 s — DETUMBLING.** Rate-damping nas 3 RWs. O CubeSat começa girando (~20 °/s).
2. **30 s+ — APONTAMENTO SOLAR.** Face dourada **+Z** alinha com o Sol. MRP/Feedback do Basilisk nas mesmas rodas.

HUD de aula (teclado ou botões — Isaac e WebGL iguais). Só isto no ecrã:

| | Tecla | O que faz |
|---|---|---|
| Detumble | `D` | Amortece ω → 0 |
| Sun-point | `S` | +Z ao Sol |
| Auto | `A` | Volta à sequência 30 s → Sol |
| Distúrbio | `1` `2` `3` ou `T` | Torque +X/+Y/+Z enquanto segura, ou um tumble |
| Câmera | `C` / `7`–`0` | Chase / perfil / limbo / wide |
| Reset | `Esc` | Volta ao detumble auto |
| **Mais** | `M` | Hold / rate / nadir, 4–6, pulso, nível, ruído, eclipse, aula |

3. **Destaque da aula — distúrbio.** Segure `1`/`2`/`3` (+X/Y/Z); solte e o ADCS amortece. `T` é o tumble de um clique. Auto-repeat do teclado **não** trava o torque. **Arraste** para orbitar a câmera; **Shift-arraste** ainda aplica τ. A seta **laranja** é o torque. Se as rodas saturam, os **MTQ descarregam o momento perpendicular a B** (dezenas de segundos; a componente // B fica). `W` zera as rodas na hora; `Esc` reseta a aula.
4. **Eclipse.** `E` salta a anomalia para a umbra (a órbita de 95 min não cabe na demo). CSS vão a zero; sun-point **segura a taxa** em vez de perseguir um Sol inventado. `E` de novo volta ao lado diurno.
5. **Roteiro de 2 min.** `L` abre o cartão de aula (PT + EN). Aos ~0:36 aponta ao Sol; aos ~1:20 entra em eclipse; aos ~1:45 volta ao Sol.

Há um tumble **scriptado em t ≈ 48 s** no replay gravado, para o vídeo mesmo sem teclado.

### Teclas (Isaac = WebGL)

Aula (sempre visíveis):

| Tecla | Ação |
|---|---|
| `D` `S` `A` | Detumble / sun-point / auto |
| Arrastar | Órbita a câmera em torno do CubeSat |
| `1` `2` `3` | Torque sustentado +X +Y +Z (corpo) enquanto segura |
| `T` | Impulso de tumble aleatório (~18 °/s) |
| `C` / `7` `8` `9` `0` | Cicla câmera · chase / perfil / limbo / wide |
| `Esc` / `X` | Reset da sim |
| `M` | Abre **Mais** |

Atrás de **Mais** (teclas ainda funcionam com o painel fechado): `H` hold solar, `R` rate hold, `N` nadir, `4`–`6` torque −, pulso +Y, `[` `]` nível, `I` ruído, `E` eclipse, `L` aula 2 min, `P` pausa, `W` zero RW, Shift-arraste τ.

Vetores na cena: **RGB = eixos do corpo**, amarelo = Sol (CSS), magenta = **B**, ciano = **ω**, laranja = **τ usuário**. HUD de aula: modo, |ω|, erro solar, barras de RPM.

## O que falar em aula (2 min no ecrã, tecla `L`)

O cartão no viewport é o roteiro. Em voz:

1. “CubeSat 2U em LEO a 500 km; a Terra está no fundo com tamanho angular realista — o satélite está no tamanho verdadeiro, a câmera é de chase.”
2. “O Sol é um disco visível (bloom + flare). A Terra tem terminador; o CubeSat projeta sombra. Em eclipse a luz cai.”
3. “ADCS com três rodas de reação e dump de momento nos MTQ. Começamos em tumble: o modo detumble amortece ω.”
4. “Apontamento solar: o +Z (face dourada / células) vai para o Sol, e a câmera enquadra o disco.”
5. **Highlight:** “Aperto a tecla 2 — seta laranja. Solto: o ADCS rejeita o torque. Shift-arraste também. Se saturar, os magnetorquers descarregam momento no campo B.”
6. “`E`: a Terra tapa o Sol. CSS apagam; sem Sol o FSW segura a taxa, não inventa um vetor.”
7. “Modos extras (Mais, `M`): hold solar (`H`), hold de taxa (`R`), nadir lite (`N`). Sensores 2U: gyro, mag, CSS, GPS. FSW Basilisk (`cssWlsEst`, `sunSafePoint` MRP, dump MTQ no B) **sem** a dinâmica do Basilisk.”
8. “Dump: MTQ no B. Sem star tracker, sem HIL. `Esc` reseta a aula.”

## Arquitetura (para a pergunta “por que não o 42 / Orekit?”)

```
Basilisk — um SimBaseClass, duas tasks
  dynTask : spacecraft(RK4) + gravidade + GG + dipolo residual
            RWs + MTQs + τ_usuário + campo dipolar + eclipse cônico
            IMU / TAM / CSS (constelação 6 faces)
  fswTask : cssWlsEst + sunSafePoint(σ_BR) + mrpFeedback
            mtbMomentumManagementSimple → torque2Dipole → dipoleMapping
            mtbFeedforward → rwMotorTorque
                 ↓
        Frame (telemetria) → Isaac USD / WebGL (só visualização)
```

Tudo que tem significado de dinâmica, ambiente, sensor ou FSW é modelo Basilisk
(`src/adcs_sim/plant_bsk.py`). O Python guarda só o que é da aula: deriva lenta do
Sol para o vetor ser legível, o salto de anomalia da tecla `E`, HUD, câmera,
roteiro e comandos. `bsk` é **obrigatório** — não existe fallback PD.

### Modelo didático — o que é simplificado de propósito

Estes números são ajustes de aula, não parâmetros de voo:

- **MTQ:** `MTQ_M_MAX = 150 A·m²` (vs. ~0.2–2 A·m² de uma barra 2U real), para o
  descarregamento caber em dezenas de segundos durante a demonstração.
- **Sol:** deriva artificial de ~0.4°/min (`sun_eci`) para o vetor se mover no HUD;
  a efemérica real é ~40× mais lenta.
- **Eclipse:** a tecla `E` salta a anomalia da órbita; não é uma manobra física.
- **Órbita:** semeada por Kepler circular; a propagação em si é a gravidade do
  Basilisk.

A planta, os sensores e o FSW são os modelos reais do Basilisk; só estes quatro
atalhos são didáticos.

## Variáveis de ambiente

| Variável | Padrão | Função |
|---|---|---|
| `OMNI_KIT_ACCEPT_EULA` | `YES` | aceita EULA do Kit sem wizard |
| `NVIDIA_DRIVER_CAPABILITIES` | `all` | graphics + compute + utility no container/nuvem |
| `DISPLAY` | — | viewport local/VNC (`:0` ou `:1`) |
| `ISAAC_VENV` | `.venv-isaac` | CPython 3.12 **do Isaac** (pip `isaacsim`; não é o `.venv` do uv) |
| `__EGL_VENDOR_LIBRARY_FILENAMES` | ICD NVIDIA se existir | evita Mesa/llvmpipe na nuvem |
| `ISAAC_SIM_VERSION` | `6.2.0.0` | override do `install.sh` |

## Cloud GPU — pegadinhas

- **Sem `DISPLAY`:** `./run_demo.sh --livestream` (WebRTC no laptop) ou `./run_demo.sh --record` (mp4). Xvfb **não** substitui RTX (software GL).
- **Livestream:** cliente [Isaac Sim WebRTC Streaming Client](https://docs.isaacsim.omniverse.nvidia.com/latest/installation/manual_livestream_clients.html). Host = IP da caixa; TCP **49100** + UDP **47998**. Nuvem: `PUBLIC_IP=`. NVENC obrigatório (não A100). Uma sessão por instância.
- **Desktop remoto:** XFCE/GNOME + VNC/DCV/noVNC, depois `export DISPLAY=:1` e `./run_demo.sh`.
- **EGL/Vulkan:** se a viewport abre preta, `nvidia-smi` tem que listar a GPU e o ICD deve ser NVIDIA, não Mesa.
- **Docker:** precisa `--gpus all` e `-e NVIDIA_DRIVER_CAPABILITIES=all`. Ver `Dockerfile` (imagem `nvcr.io/nvidia/isaac-sim:6.2.0`).
- **Primeira subida:** shader cache, 5–15 min. Disco SSD ajuda.
- **Python:** viewport = `.venv-isaac/bin/python` (3.12 do Isaac, não o `.venv` do uv). Fallback/testes = `uv run` (3.12). Se `uv sync` disser `python-downloads` = `manual`, rode `uv python install` (baixa o 3.12 de `.python-version`). `bsk` é obrigatório nos dois ambientes.
- **RunPod/Vast:** escolha um template Ubuntu 22.04 + driver, não um container CUDA-only sem OpenGL, **ou** use `--livestream`.

### Docker (alternativa ao `install.sh`; Python do Isaac, não uv)

```bash
xhost +local:root
docker run --gpus all --rm \
  -e DISPLAY -e OMNI_KIT_ACCEPT_EULA=YES -e NVIDIA_DRIVER_CAPABILITIES=all \
  -v /tmp/.X11-unix:/tmp/.X11-unix -v "$PWD":/adcs -w /adcs \
  nvcr.io/nvidia/isaac-sim:6.2.0 \
  /isaac-sim/python.sh /adcs/isaac/run_adcs_demo.py
```

## Fallback (esta VM / notebook / ensaio)

Repo Python via **uv** (não pip/venv). Isaac não entra neste caminho. Sem uv: `curl -LsSf https://astral.sh/uv/install.sh | sh` (ou `./install.sh`).

```bash
uv python install && uv sync  # baixa 3.12 se downloads=manual; cria .venv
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

Terra: o padrão enviado é `assets/textures/earth_atmos_4096.jpg` (4096×2048,
~1 MB); o HUD, o Isaac e os stills usam a mesma descoberta de textura e caem para
o `earth_atmos_2048.jpg` se o 4k não existir. Evite 8k no fallback sem GPU.
As texturas de lens flare também estão em `assets/textures/` — o HUD funciona sem
rede. Créditos e licenças em `ATTRIBUTION.txt` (o 4k é CC BY 4.0 da Solar System
Scope / INOVE, derivado de NASA Blue Marble).

## Layout

```
.python-version  pyproject.toml  uv.lock
install.sh  run_demo.sh  run_fallback.sh
isaac/run_adcs_demo.py     # entry Isaac 6.x (SimulationApp primeiro)
isaac/livestream.py        # WebRTC professor (--livestream)
isaac/record.py            # viewport → mp4 (--record)
src/adcs_sim/plant_bsk.py        # Basilisk: 6DOF, RW/MTQ, ambiente, sensores, FSW
src/adcs_sim/controller_bsk.py   # FSW Basilisk (mesmo SimBaseClass da planta)
src/adcs_sim/environment.py      # só Sol didático + salto de eclipse (tecla E)
src/adcs_sim/commands.py         # teclado/HUD compartilhado Isaac = WebGL
src/adcs_sim/hud_copy.py         # strings PT+EN (aula vs Mais)
src/adcs_sim/video.py            # PNG → mp4 (./run_demo.sh --record)
src/adcs_sim/camera.py           # presets chase/perfil/limbo/sol/wide
src/adcs_sim/lesson.py           # roteiro de aula 2 min (PT+EN)
fallback/serve.py web/     # HUD PT+EN + Three.js
assets/cubesat.*           # drop-in do CAD real (USD > glTF > OBJ > FBX)
assets/textures/           # Terra (Blue Marble / three.js)
assets/CUBESAT.md          # como substituir o placeholder
```

## Testes rápidos

```bash
uv python install && uv sync   # .python-version → 3.12 (mesmo com downloads=manual)
uv run pytest                  # 53 testes; 1 skip se ffmpeg não estiver no PATH
```

## Desenvolvimento — pytest, Ruff + ty

`pytest`, `ruff` (lint + format) e `ty` (type check) vêm no grupo `dev` do
`pyproject.toml` e são instalados pelo `uv sync`. Configuração: `[tool.pytest.ini_options]`,
`[tool.ruff]` e `[tool.ty]` no próprio `pyproject.toml` (Basilisk é SWIG — `ty`
trata os payloads como `Any`; módulos Isaac/Omni/pxr ficam liberados porque só
existem dentro do simulador).

```bash
uv run ruff check .          # lint (E4/E7/E9/F/I/B/UP)
uv run ruff format .         # formatar
uv run ruff format --check . # CI: falha se algo mudaria
uv run ty check              # type check
```

`test_hud_class.py` pula o stitch de vídeo se `ffmpeg` não estiver no `PATH`.
