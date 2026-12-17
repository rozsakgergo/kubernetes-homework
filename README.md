# Kétrétegű webalkalmazás Kubernetesben

**Konténeralapú felhőplatformok tárgy**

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