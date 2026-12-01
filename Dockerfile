# Alternative to ./install.sh — NGC Isaac Sim 4.5.0 with this repo mounted.
#   docker build -t adcs-omniverse .
#   xhost +local:root
#   docker run --gpus all --rm -e DISPLAY -e OMNI_KIT_ACCEPT_EULA=YES \
#     -e NVIDIA_DRIVER_CAPABILITIES=all \
#     -v /tmp/.X11-unix:/tmp/.X11-unix -v "$PWD":/adcs -w /adcs \
#     nvcr.io/nvidia/isaac-sim:4.5.0 /isaac-sim/python.sh /adcs/isaac/run_adcs_demo.py
#
# Prefer the pip path in install.sh on a rented RTX desktop/VNC image.
FROM nvcr.io/nvidia/isaac-sim:4.5.0

ENV OMNI_KIT_ACCEPT_EULA=YES
ENV NVIDIA_DRIVER_CAPABILITIES=all
WORKDIR /adcs
COPY . /adcs
# Basilisk is optional; if pip fails, the in-repo PD controller is used.
RUN /isaac-sim/python.sh -m pip install --no-cache-dir numpy matplotlib pillow \
    && /isaac-sim/python.sh -m pip install --no-cache-dir bsk==2.12.2 || true
ENV PYTHONPATH=/adcs/src:/adcs
CMD ["/isaac-sim/python.sh", "/adcs/isaac/run_adcs_demo.py"]
