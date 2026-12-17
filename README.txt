Hibatűrés és helyreállítás – AZRS9P

1. Mi a Deployment feladata?

A Deploymentben adtam meg a Podok kívánt konfigurációját, például a használt image-et és az erőforrásigényeket. A Deployment ReplicaSeteken keresztül kezeli a példányokat. A Python verzióváltásakor új ReplicaSet jött létre, miközben a régi példányok száma fokozatosan nullára csökkent.

2. Mi a ReplicaSet feladata?

A ReplicaSet a kívánt számú Podot tartja fenn. A 6kqfg végű backend Pod törlése után a ReplicaSet létrehozta a klgnl végű példányt. A másik eredeti Pod közben tovább futott.

3. Mi a Service feladata?

A Service változatlan címen teszi elérhetővé a címkék alapján kiválasztott Podokat. A backendhez a python-backend:8173 címen kapcsolódott az Nginx és a terhelésgenerátor. A frontendhez a 31739-es NodePorton keresztül fértem hozzá.

4. Miért nem okozott tartós kiesést egy Pod törlése?

A Pod törlése után a Deployment és a ReplicaSet megmaradt, így a vezérlők pótolták a hiányzó példányt. Az új, kész Pod a Service-en keresztül elérhetővé vált. Az egypéldányos Nginxnél rövid kiesés lehetséges, amíg az új példány elindul.

5. Mi történik a HPA által meghatározott példányszámmal?

A kézi Pod-törlés önmagában nem változtatja meg a Deployment kívánt példányszámát. A ténylegesen elérhető példányok száma átmenetileg csökkenhet. A hiányzó Podot a ReplicaSet pótolja. A HPA a későbbi CPU-mérések alapján továbbra is módosíthatja a kívánt példányszámot a beállított 2 és 5 között.
