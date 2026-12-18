#!/bin/bash

#
# Genera los contenedores multi-arquitectura (amd64 + arm64) de lfsys
# y los sube a Docker Hub usando el builder dedicado "lfsys":
#   - amd64: este VPS            - arm64: bastion (nativo, por SSH)
#
# Uso:
#   ./build.sh                 -> menu interactivo
#   ./build.sh nginx php       -> construye solo esas imagenes
#   ./build.sh all             -> las tres
#   DRY_RUN=1 ./build.sh all   -> construye sin hacer push (prueba)
#   TAG=prueba ./build.sh php  -> usa otro tag distinto de "latest"
#
# @author   Luis Felipe <lfelipe1501@gmail.com>
# @website  https://www.lfsystems.com.co
# @version  2.0

set -euo pipefail
cd "$(dirname "$0")"

BUILDER="lfsys"
PLATFORMS="linux/amd64,linux/arm64"
TAG="${TAG:-latest}"

# clave -> "imagen|directorio|descripcion"
declare -A IMG=(
  [nginx]="lfsys/nginx|GenerateNGINX|NGINX + UI"
  [php]="lfsys/php|GeneratePHP8|PHP 8"
  [python]="lfsys/python|GeneratePYTHON|Python 3"
)
ORDER=(nginx php python)

die() { echo "ERROR: $*" >&2; exit 1; }

check_builder() {
  docker buildx inspect "$BUILDER" >/dev/null 2>&1 \
    || die "no existe el builder '$BUILDER' (docker buildx ls)"
}

build() {
  local key="$1" name dir desc
  IFS='|' read -r name dir desc <<<"${IMG[$key]}"
  [ -d "$dir" ] || die "no existe el directorio $dir"

  local -a args=(--builder "$BUILDER" --platform "$PLATFORMS" --pull -t "$name:$TAG")
  # Solo NGINX se analiza con Docker Scout: necesita SBOM + provenance.
  if [ "$key" = "nginx" ]; then
    args+=(--sbom=true --provenance=mode=max)
  else
    args+=(--sbom=false --provenance=false)
  fi
  if [ "${DRY_RUN:-0}" = "1" ]; then
    args+=(--output type=cacheonly)
  else
    args+=(--output type=image,push=true,compression=zstd,oci-mediatypes=true,force-compression=true)
  fi

  echo ""
  echo "Generando contenedor de $desc  ->  $name:$TAG  [${PLATFORMS}]"
  [ "${DRY_RUN:-0}" = "1" ] && echo "(DRY_RUN: no se hace push)"
  echo ""
  docker buildx build "${args[@]}" "$dir/."
}

menu() {
  echo ""
  echo "Que contenedores quieres generar?"
  local i=1
  for k in "${ORDER[@]}"; do
    IFS='|' read -r name _ desc <<<"${IMG[$k]}"
    printf "  %d) %-8s %s\n" "$i" "$desc" "($name:$TAG)"
    i=$((i + 1))
  done
  echo "  a) Todos"
  echo "  q) Salir"
  read -rp "Opcion(es) separadas por espacio o coma, ej. 1 3: " ans
  ans="${ans//,/ }"
  SEL=()
  for o in $ans; do
    case "$o" in
      a|A) SEL=("${ORDER[@]}"); break ;;
      q|Q) exit 0 ;;
      [1-3]) SEL+=("${ORDER[$((o - 1))]}") ;;
      *) die "opcion invalida: $o" ;;
    esac
  done
  [ "${#SEL[@]}" -gt 0 ] || die "no elegiste nada"
}

check_builder

SEL=()
if [ "$#" -eq 0 ]; then
  [ -t 0 ] || die "sin argumentos hace falta una terminal; usa: $0 [nginx|php|python|all]"
  menu
else
  for a in "$@"; do
    case "$a" in
      all) SEL=("${ORDER[@]}") ;;
      nginx|php|python) SEL+=("$a") ;;
      *) die "desconocido: $a (usa nginx, php, python o all)" ;;
    esac
  done
fi

for k in "${SEL[@]}"; do build "$k"; done

echo ""
echo "Todo listo =)"
echo ""
