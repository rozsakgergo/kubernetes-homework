# AZRS9P – Helm telepítés

A projekt gyökeréből, Bash alatt futtasd. A kubectl és a Helm ugyanazt a klasztert használja. A CPU-alapú skálázáshoz működő Metrics API szükséges. A kézzel telepített azonos nevű erőforrásokat a Helm telepítése előtt el kell távolítani. A kind portleképezése a 31739-es NodePortra mutat.

    kubectl config current-context
    helm lint ./helm/azrs9phw
    helm template webapp ./helm/azrs9phw -n azrs9p
    ./deploy.sh
    helm list -n azrs9p
    helm status webapp -n azrs9p
    helm get values webapp -n azrs9p --all

A values.yaml alapértelmezett Python verziója a kiírás alapján 1.0. Ha a 2.0-s verzióval szeretnéd telepíteni, a python.image.tag értéke legyen "2.0". A backend és a terhelésgenerátor ugyanazt az image-et használja. A frontend tartalmát a chart index.html fájlja adja.

Frissítéshez módosítsd a values.yaml fájlban a loadGenerator.config.requestInterval értékét 1-ről 10-re, majd futtasd újra a szkriptet. A ConfigMap tartalmából számolt ellenőrzőösszeg változása új Podot indít.

    ./deploy.sh
    helm history webapp -n azrs9p
    kubectl logs deployment/python-load-generator -n azrs9p --tail=15

Eltávolítás és ellenőrzés

    helm uninstall webapp -n azrs9p
    kubectl get namespace azrs9p
    kubectl get deploy,svc,hpa,cm -n azrs9p

A release erőforrásai törlődnek. A névtér megmarad, így a ./deploy.sh ismét telepítheti az alkalmazást.
