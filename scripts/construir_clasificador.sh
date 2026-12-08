#!/usr/bin/env sh
# Construye la imagen del clasificador del primer parcial directamente desde
# el tag `entrega-final` del repositorio base. Se ejecuta una sola vez.
set -e
docker build --target runtime \
  -t comentaventa-clasificador:entrega-final \
  "https://github.com/JOVAS45/comentaVentaAI.git#entrega-final"
