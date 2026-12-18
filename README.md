# Kétrétegű webalkalmazás Kubernetesben

**A projekt a "Konténeralapú felhőplatformok" tárgyhoz készült.**

## 1. Az alkalmazás áttekintése

Az Nginx egy statikus oldalt szolgál ki, a számításokat pedig egy Flask API végzi. Ugyanabból a Python image-ből kétféle konténert indítok. Az `APP_MODE=server` az API-t, az `APP_MODE=load-generator` a párhuzamos HTTP-kéréseket küldő programot indítja el. A kísérleteket Docker Desktop és kind használatával, Kubernetes v1.37.0-s klaszteren végeztem.

## 2. Architektúra (*Az ábra AI generált)

```mermaid
flowchart TD
    B["Böngésző"] -->|"127.0.0.1:31739"| N
    subgraph NS["azrs9p namespace"]
        N["NodePort Service"] -->|"80"| F["Nginx frontend"]
        CF["Nginx ConfigMap"] -.-> F
        F -->|"/api/* és /health"| S["python-backend ClusterIP :8173"]
        CL["Load generator ConfigMap"] -.-> G["Python terhelésgenerátor"]
        G -->|"/api/compute"| S
        S -->|"5000"| P["Flask backend • 2–5 Pod"]
        H["HPA • 50% CPU"] -.->|"példányszám"| P
    end
    M["Metrics Server"] -.-> H
```

A frontend és a terhelésgenerátor is a `http://python-backend:8173` címet használja. Az Nginx a gyökérútvonalon a HTML-oldalt adja vissza. A backend a `/health` végponttal jelzi az állapotát, az `/api/info` válaszában pedig a Pod neve és az alkalmazás verziója szerepel.

## 3. Docker image készítése

A parancsokat Bash alatt, a repository gyökeréből futtatom. A forráskód frissített állapotához a 2.0-s tag tartozik. Az 1.0-s változatot a verzióváltás előtt készítettem el. Ha saját Docker Hub-fiókot használsz, mindkét Python Deploymentben és a Helm values.yaml fájljában is írd át a repository nevét.

```bash
docker build -t rozsakgergo/python-homework:2.0 ./python-app
# Feltöltéshez a repository tulajdonosának jogosultsága szükséges.
docker push rozsakgergo/python-homework:2.0
```

## 4. Telepítés Kubernetes-manifesztumokból

Helyi futtatáshoz Docker, kind, kubectl és működő Metrics API szükséges. A kind-config.yaml a 31739-es portot a helyi gépre képezi le. Meglévő klaszternél a létrehozás kihagyható. A kézi és a Helm-telepítést ugyanabban a namespace-ben külön végeztem.

```bash
kind create cluster --name azrs9p --config kind-config.yaml --wait 5m
kubectl config current-context
kubectl apply -f https://github.com/kubernetes-sigs/metrics-server/releases/latest/download/components.yaml
kubectl top nodes
```

Az első metrikákra várni kell. Ha a Metrics Server naplója kubelet-tanúsítványhibát jelez, kizárólag helyi tesztklaszteren használható a következő beállítás. Ez kikapcsolja a kubelet tanúsítványának ellenőrzését.

```bash
kubectl -n kube-system patch deployment metrics-server --type=json -p '[{"op":"add","path":"/spec/template/spec/containers/0/args/-","value":"--kubelet-insecure-tls"}]'
kubectl -n kube-system rollout status deployment/metrics-server
kubectl top nodes
```

A kézi YAML-fájlok a 2.0-s, a Helm alapértékei az 1.0-s Python image-et használják. A teszthez mindkét verziót betöltöttem a kind node-okra. Ha a saját gépeden már megvan az image, a letöltése kihagyható.

```bash
for tag in 1.0 2.0; do
  docker pull "rozsakgergo/python-homework:$tag"
  kind load docker-image "rozsakgergo/python-homework:$tag" --name azrs9p
done
kubectl create namespace azrs9p --dry-run=client -o yaml | kubectl apply -f -
kubectl apply --dry-run=server -f kubernetes/ -n azrs9p
kubectl apply -f kubernetes/ -n azrs9p
kubectl get all -n azrs9p
```

## 5. Terhelésgenerálás

A load-generator-config ConfigMap BACKEND_URL értéke a Python Service címe. A COMPUTE_DURATION egy kérés időkerete másodpercben, a CONCURRENT_REQUESTS a párhuzamos kérések száma. A program egy teljes csoport befejezése után vár REQUEST_INTERVAL másodpercet. A backend legfeljebb 15 másodpercig számol egy kéréshez.

| Beállítás | Várakozás (s) | Számítás (s) | Párhuzamos kérések |
|---|---:|---:|---:|
| Alapérték | 1 | 5 | 3 |
| Alacsony | 60 | 1 | 1 |
| Közepes | 10 | 3 | 1 |
| Magas | 1 | 10 | 10 |

Kézi telepítésnél az alábbi példa magas terhelést indít. A környezeti változók frissítéséhez újraindítottam a Deploymentet.

```bash
kubectl patch configmap load-generator-config -n azrs9p --type=merge -p '{"data":{"REQUEST_INTERVAL":"1","COMPUTE_DURATION":"10","CONCURRENT_REQUESTS":"10"}}'
kubectl rollout restart deployment/python-load-generator -n azrs9p
kubectl rollout status deployment/python-load-generator -n azrs9p
kubectl logs deployment/python-load-generator -n azrs9p --tail=10
kubectl top pods -n azrs9p
kubectl describe hpa python-hpa -n azrs9p
```

A visszaskálázás méréséhez csak a terhelésgenerátort állítottam le. A figyelést Ctrl+C-vel lehet befejezni.

```bash
kubectl scale deployment/python-load-generator --replicas=0 -n azrs9p
kubectl get hpa -n azrs9p -w
```

## 6. Erőforrások

| Konténer | CPU request / limit | Memória request / limit |
|---|---|---|
| Backend | 100m / 500m | 128Mi / 256Mi |
| Nginx | 50m / 250m | 64Mi / 128Mi |
| Terhelésgenerátor | 50m / 200m | 64Mi / 128Mi |

Az ütemező a request alapján vizsgálja, hogy a Pod elfér-e egy node-on. A CPU-keret kimerülésekor a rendszer korlátozza a konténer futását. Memóriahiány esetén a kernel folyamatot állíthat le, ami a konténer újraindulásához vezethet. Magas terhelésnél a [mentett mérésben](docs/high-load-pods-12.txt) az öt Python Pod összesen 2273m, a terhelésgenerátor 3m, az Nginx 0m CPU-t használt. A prímszámkeresés a backenden futott.

## 7. Automatikus skálázás

Az autoscaling/v2 HPA a python-backend Deploymentet 2 és 5 példány között szabályozza. Az 50%-os célérték a 100m-es CPU request alapján átlagosan 50m Podonként. Alacsony terhelésnél az 1m és 31m együttesen 16%-os kihasználtságot jelentett, így két példány maradt.

A közepes terhelés 12 mintájának átlaga 37,25%, a csúcs 80% volt. A magas terhelés 12 mintájának átlaga 309%, a csúcs 454% volt. A 454% a requesthez képest értendő. A [HPA naplójában](docs/high-load-hpa-12.txt) a TooManyReplicas indok jelzi, hogy az ötös felső korlát érvényesült.

![CPU-kihasználtság és példányszám](docs/23-HPA.png)

A terhelés indítása után körülbelül egy perccel öt Pod volt kész. A generátor leállítása után 6 perc 5 másodperccel két kész Podot mértem. A HPA Current értéke egy mintával később lett kettő. A szkript külön kérdezte le a HPA és a Deployment állapotát.

![Közepes és magas terhelés](docs/24-CPU.png)

[Mérési sorozat](docs/full-scaling.csv) · [Közepes terhelés](docs/medium-load.csv) · [Skálázási események](docs/scaling-events.txt) · [Node-ok](docs/high-load-nodes-12.txt) · [Terhelésgenerátor](docs/high-load-logs-12.txt)

## 8. Hibatűrés és frissítések

A 6kqfg végű Python Pod törlésekor a pwsdf végű példány tovább futott. Az új klgnl már hat másodperces korában Ready volt. A megfigyelt HTTP-kérések sikerültek. Az egyetlen Nginx Pod (c5hb9) helyére az mszls került, amely körülbelül egy másodpercesen már futott. A mintákban nem láttam kiesést, de egy rövid megszakítás két lekérdezés közé eshetett. A vezérlők szerepét a [README.txt](README.txt) részletezi.

A frontend HTML-oldalát a ConfigMapen keresztül frissítettem. A subPath csatolás miatt újraindítottam az Nginx Deploymentet. A Python 1.0 → 2.0 gördülő frissítésnél maxSurge=1, maxUnavailable=0 és minReadySeconds=15 volt a beállítás. A régi ReplicaSet nulla, az új két kész példánnyal maradt.

## 9. Helm

A korábban kézzel telepített nyolc erőforrás eltávolítása megszakítja az alkalmazás kiszolgálását. Csak a kézi telepítésről való áttéréskor, a kind-azrs9p kontextus ellenőrzése után futtasd a törlést. Üres klaszteren közvetlenül a lint paranccsal kezdhetsz.

```bash
kubectl config current-context
kubectl delete -f kubernetes/ -n azrs9p
```

A telepítéshez a helyi tesztben Helm 4.3.3-at és Bash-t használtam.

```bash
helm lint ./helm/azrs9phw
helm template webapp ./helm/azrs9phw -n azrs9p
chmod +x deploy.sh
./deploy.sh
helm list -n azrs9p
helm status webapp -n azrs9p
helm get values webapp -n azrs9p --all
```

Frissítéshez a helm/azrs9phw/values.yaml fájlban a loadGenerator.config.requestInterval értékét 1-ről 30-ra változtattam. A ConfigMap ellenőrzőösszegének változása új Podot indít.

```bash
./deploy.sh
helm history webapp -n azrs9p
kubectl logs deployment/python-load-generator -n azrs9p | head -5
```

Az első frissítéskor a HPA és a Helm is a Deployment spec.replicas mezőjét akarta kezelni. A javított sablon csak telepítéskor adja meg a kezdeti példányszámot a .Release.IsInstall feltétellel. A javítás után a harmadik revision sikeresen települt.

Eltávolítás és ellenőrzés

```bash
helm uninstall webapp -n azrs9p --wait
helm list -n azrs9p
kubectl get all -n azrs9p
kubectl get configmaps -n azrs9p
kubectl get namespace azrs9p
```

A release törlődött. Néhány Pod még Terminating állapotban volt, az azrs9p névtér és a kube-root-ca.crt megmaradt. Az eredeti értékek visszaállítása után a ./deploy.sh újra létrehozta a release-t.

## 10. Teszteredmények

A böngészőből a [helyi frontend](http://localhost:31739/) érhető el. Ellenőrzés a NodePorton keresztül

```bash
curl -i http://localhost:31739/
curl -s http://localhost:31739/api/message
curl -s http://localhost:31739/api/info
curl -s 'http://localhost:31739/api/compute?seconds=5'
curl -i http://localhost:31739/health
```

Az alábbiak a különböző tesztek terminálkimeneteiből kiválasztott részletek.

**Nginx és backend**

A gyökérútvonalat az Nginx Pod cseréje közben ellenőriztem. A JSON-válasz a későbbi 2.0-s backendfrissítésből származik.

```text
21:19:08.988 | HTTP 200 | AVAILABLE
21:19:09.251 | HTTP 200 | AVAILABLE
{"application":"Kubernetes homework","hostname":"python-backend-79cd445458-p7kph","message":"Hello from Python v2.0!","version":"2.0"}
```

**Az /api/info végpontra küldött 100 kérés eloszlása**

```text
Name                           Count
----                           -----
python-backend-76d8ff487-4kqk9    21
python-backend-76d8ff487-x5pjw    25
python-backend-76d8ff487-hs2h6    22
python-backend-76d8ff487-pwsdf    32
```

**Gördülő frissítés** – A korábbi és az új ReplicaSet a verzióváltás végén

```text
deployment "python-backend" successfully rolled out
NAME                               DESIRED   CURRENT   READY   AGE
python-backend-76d8ff487           0         0         0       63m
python-backend-79cd445458          2         2         2       58s
```

**HPA és terhelés** – A 7. fejezetben szerepelnek a CSV-k, a két diagram és az eredeti parancskimenetek.

**Első Helm-telepítés és sikeres frissítés**

```text
Release "webapp" does not exist. Installing it now.
NAME: webapp
LAST DEPLOYED: Thu Dec 17 21:43:07 2026
NAMESPACE: azrs9p
STATUS: deployed
REVISION: 1
DESCRIPTION: Install complete

Release "webapp" has been upgraded. Happy Helming!
NAME: webapp
LAST DEPLOYED: Thu Dec 17 21:48:53 2026
NAMESPACE: azrs9p
STATUS: deployed
REVISION: 3
DESCRIPTION: Upgrade complete

Load generator started
Backend: http://python-backend:8173
Interval: 30.0s
Duration: 5s
Concurrent requests: 3
```

**Eltávolítás és újratelepítés**

```text
release "webapp" uninstalled

Release "webapp" does not exist. Installing it now.
NAME: webapp
LAST DEPLOYED: Thu Dec 17 21:57:59 2026
NAMESPACE: azrs9p
STATUS: deployed
REVISION: 1
DESCRIPTION: Install complete

{"application":"Kubernetes homework","message":"Hello from Python!"}
```
