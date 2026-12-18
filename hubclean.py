#!/usr/bin/env python3
"""Limpieza de versiones antiguas en Docker Hub tras un push de buildx.

Docker Hub no borra el manifiesto cuando un tag se mueve: la imagen anterior
queda "sin tag" pero sigue ocupando espacio. Este ayudante:

  snapshot <repo> <tag>                         -> JSON con los digests actuales del tag
  clean    <repo> <tag> <snapshot> <metadata> <log>  -> borra lo que ya no se usa

Nunca borra: los digests de la imagen nueva ni los de cualquier OTRO tag del repo.
Solo usa la API de Registry (auth.docker.io + registry-1.docker.io) con el token
guardado por `docker login`; el secreto no se imprime ni va en argumentos.
Requiere un token de acceso con permiso Read, Write, Delete.
"""
import base64
import json
import os
import re
import subprocess
import sys
import urllib.error
import urllib.parse
import urllib.request

REGISTRY = "https://registry-1.docker.io/v2"
ACCEPT = ", ".join([
    "application/vnd.oci.image.index.v1+json",
    "application/vnd.docker.distribution.manifest.list.v2+json",
    "application/vnd.oci.image.manifest.v1+json",
    "application/vnd.docker.distribution.manifest.v2+json",
])
INDEX_TYPES = ("application/vnd.oci.image.index.v1+json",
               "application/vnd.docker.distribution.manifest.list.v2+json")


def credentials():
    cfg = json.load(open(os.path.expanduser("~/.docker/config.json")))
    store = cfg.get("credsStore")
    if not store:
        raise SystemExit("config.json sin credsStore: haz `docker login` primero")
    out = subprocess.run(["docker-credential-" + store, "get"],
                         input="https://index.docker.io/v1/",
                         capture_output=True, text=True)
    if out.returncode != 0:
        raise SystemExit("no hay credenciales guardadas: haz `docker login`")
    c = json.loads(out.stdout)
    return c["Username"], c["Secret"]


CALLS = 0


def http(url, method="GET", headers=None):
    global CALLS
    CALLS += 1
    req = urllib.request.Request(url, method=method, headers=headers or {})
    try:
        with urllib.request.urlopen(req, timeout=30) as r:
            return r.status, r.read(), r.headers
    except urllib.error.HTTPError as e:
        return e.code, e.read(), e.headers


def token(repo, actions):
    user, secret = credentials()
    basic = base64.b64encode(f"{user}:{secret}".encode()).decode()
    q = urllib.parse.urlencode({"service": "registry.docker.io",
                                "scope": f"repository:{repo}:{actions}"})
    st, body, _ = http("https://auth.docker.io/token?" + q,
                       headers={"Authorization": "Basic " + basic})
    if st != 200:
        raise SystemExit(f"auth fallida (http {st})")
    return json.loads(body)["token"]


def manifest(repo, ref, tok):
    st, body, hdr = http(f"{REGISTRY}/{repo}/manifests/{ref}",
                         headers={"Authorization": "Bearer " + tok, "Accept": ACCEPT})
    if st == 404:
        return None, None
    if st != 200:
        raise SystemExit(f"manifest {ref}: http {st}")
    return json.loads(body), hdr.get("Docker-Content-Digest")


def digest_set(repo, ref, tok):
    """Digest del indice (o manifiesto) y de todos sus hijos (arch + atestaciones)."""
    m, dg = manifest(repo, ref, tok)
    if m is None:
        return []
    out = [dg]
    if m.get("mediaType") in INDEX_TYPES or "manifests" in m:
        out += [c["digest"] for c in m.get("manifests", [])]
    return out


def list_tags(repo, tok):
    st, body, _ = http(f"{REGISTRY}/{repo}/tags/list",
                       headers={"Authorization": "Bearer " + tok})
    if st != 200:
        raise SystemExit(f"tags/list: http {st}")
    return json.loads(body).get("tags") or []


def cmd_snapshot(repo, tag):
    # Con estado guardado ya sabemos que dejo el build previo: cero llamadas a la API.
    if os.path.exists(state_path(repo, tag)):
        print("[]")
        return
    print(json.dumps(digest_set(repo, tag, token(repo, "pull"))))


LOG_RE = re.compile(r"exporting (?:attestation )?manifest(?: list)? (sha256:[0-9a-f]{64})")


def state_path(repo, tag):
    base = os.environ.get("XDG_STATE_HOME") or os.path.expanduser("~/.local/state")
    return os.path.join(base, "lfsys-build", f"{repo.replace('/', '__')}__{tag}.json")


def cmd_clean(repo, tag, snap_file, meta_file, log_file):
    """Borra lo que dejo la version anterior de <repo>:<tag>.

    'Anterior' = lo que apuntaba el tag antes del push (snapshot) + todo lo que
    creo el build previo (indices por nodo, atestaciones, imagenes), guardado en el
    archivo de estado. La API no lista los manifiestos sin tag, por eso el build
    los captura de su propio log (--progress=plain).
    """
    final = json.load(open(meta_file))["containerimage.digest"]
    created = set(LOG_RE.findall(open(log_file, errors="replace").read())) | {final}
    sp = state_path(repo, tag)
    prev = set(json.load(open(sp))) if os.path.exists(sp) else set()
    old = set(json.load(open(snap_file))) | prev

    if not (old - created):          # mismo digest que antes: nada que limpiar
        os.makedirs(os.path.dirname(sp), exist_ok=True)
        json.dump(sorted(created), open(sp, "w"))
        print("  nada que limpiar (la version no cambio); 0 llamadas a la API")
        return

    tok = token(repo, "pull,push,delete")
    keep = created | set(digest_set(repo, final, tok))
    others = [t for t in list_tags(repo, tok) if t != tag]
    for t in others:
        keep |= set(digest_set(repo, t, tok))
    if others:
        print(f"  aviso: otros tags en {repo} (no se tocan): {', '.join(others)}")

    pending = sorted(old - keep)
    deleted = 0
    # La API rechaza (403) borrar lo que aun esta referenciado: indice -> atestacion/imagen.
    # Se repite por pasadas hasta que no quede nada borrable.
    for _ in range(6):
        left = []
        for d in pending:
            st, _, _ = http(f"{REGISTRY}/{repo}/manifests/{d}", "DELETE",
                            {"Authorization": "Bearer " + tok})
            if st in (200, 202):
                deleted += 1
            elif st != 404:
                left.append((d, st))
        if not left or len(left) == len(pending):
            pending = left
            break
        pending = [d for d, _ in left]
    for d, st in (pending if pending and isinstance(pending[0], tuple) else []):
        print(f"  aviso: no se pudo borrar {d[:19]} (http {st})", file=sys.stderr)

    os.makedirs(os.path.dirname(sp), exist_ok=True)
    json.dump(sorted(created), open(sp, "w"))
    print(f"  borrados {deleted} manifiestos antiguos de {repo}"
          + f" [{CALLS} llamadas a la API]"
          + ("" if prev else "\n  (primer build con seguimiento: lo anterior a hoy se limpia 1 vez desde Image Management)"))


if __name__ == "__main__":
    a = sys.argv[1:]
    if len(a) == 3 and a[0] == "snapshot":
        cmd_snapshot(a[1], a[2])
    elif len(a) == 6 and a[0] == "clean":
        cmd_clean(*a[1:])
    else:
        raise SystemExit(__doc__)
