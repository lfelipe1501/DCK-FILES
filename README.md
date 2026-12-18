# DCK-FILES
DockerFiles and configs to generate public container for [LEMP Stack](https://github.com/lfelipe1501/LEMPDocker) formulae and [LEPP Stack](https://github.com/lfelipe1501/LEPPDocker).


## Build multi-arch (amd64 + arm64)

`./build.sh` construye y sube a Docker Hub con el builder dedicado `lfsys`
(amd64 en este VPS, arm64 nativo en bastion por SSH).

```
./build.sh                  # menu interactivo
./build.sh nginx php        # solo esas imagenes (nginx | php | python | all)
DRY_RUN=1 ./build.sh all    # construye sin push
NO_CACHE=1 ./build.sh php   # sin cache
NO_CLEAN=1 ./build.sh php   # no limpia la version anterior en Docker Hub
```

Tras cada push correcto, `hubclean.py` borra de Docker Hub la version anterior del
mismo tag (indices, atestaciones e imagenes sin tag). Si el build no cambio, no hace
llamadas a la API. Requiere un token de acceso con permiso Read, Write, Delete.
