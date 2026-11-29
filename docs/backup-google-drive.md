# Backup Odoo pe Google Drive

Backup zilnic al bazei de producție (baza de date + fișierele atașate) pe Google Drive,
**criptat** înainte de a pleca de pe server: în CRM sunt date personale ale clienților (Legea 195/2024),
iar pe Drive ajung doar fișiere ilizibile fără parola ta.

Costul: 0 lei. Un CRM mic ocupă câțiva MB pe zi; cei 15 GB gratuiți ai contului Google ajung pentru ani.
Scriptul: [`scripts/backup_odoo.sh`](../scripts/backup_odoo.sh). Toate comenzile de mai jos se rulează
**pe server**, în folderul proiectului, în afară de pasul 2.3, care se face pe Mac.

## 1. Instalează rclone pe server
```bash
curl https://rclone.org/install.sh | sudo bash
rclone version            # verificare: afișează versiunea
```

## 2. Conectează Google Drive (o singură dată)
Folosește contul Google al Switch Digital, nu pe cel personal.

1. `rclone config` → `n` (remote nou) → nume: **`gdrive`** → tip: **`drive`**.
2. `client_id` și `client_secret`: Enter (gol). La **scope** alege
   **`drive.file`** („Access to files created by rclone only”): rclone vede doar ce urcă el, nu restul Drive-ului tău.
   `root_folder_id`, `service_account_file`: Enter. Advanced config: `n`.
3. La „Use web browser to automatically authenticate?” răspunde **`n`** (serverul nu are browser).
   rclone îți afișează o comandă `rclone authorize "drive" "..."`. Pe **Mac**:
   ```bash
   brew install rclone
   rclone authorize "drive" "<textul afișat de server>"
   ```
   Se deschide browserul, te loghezi și aprobi. Copiezi token-ul afișat în terminalul Mac-ului
   și îl lipești pe server. Shared drive: `n`. Confirmi cu `y`.
4. Verificare:
   ```bash
   rclone lsd gdrive:        # nu dă eroare (lista poate fi goală)
   ```

## 3. Adaugă criptarea
1. `rclone config` → `n` → nume: **`gdrive-crypt`** → tip: **`crypt`**.
2. remote: **`gdrive:odoo-backup`** · filename_encryption: `standard` · directory_name_encryption: `true`.
3. Parola și „salt”-ul: alege `g` (generează) pentru amândouă, lungime 128.
   **Salvează-le imediat în managerul de parole.** Fără ele backup-urile nu se mai pot deschide,
   nici de tine, nici de altcineva. Copiază și fișierul `~/.config/rclone/rclone.conf` acolo.
4. Verificare:
   ```bash
   echo test > /tmp/t.txt && rclone copy /tmp/t.txt gdrive-crypt: && rclone ls gdrive-crypt:
   rclone ls gdrive:odoo-backup     # pe Drive numele apar criptate
   rclone delete gdrive-crypt: --include t.txt && rm /tmp/t.txt
   ```

## 4. Primul backup, manual
```bash
scripts/backup_odoo.sh switch_prod
rclone ls gdrive-crypt:odoo-backup   # trebuie să vezi .dump (și _filestore.tar.gz, dacă există atașamente)
```

## 5. Programare zilnică
```bash
crontab -e
```
Adaugă linia (înlocuiește calea cu folderul proiectului de pe server):
```
30 2 * * * cd /home/ubuntu/switch-digital-odoo && scripts/backup_odoo.sh switch_prod >> $HOME/backup-odoo.log 2>&1
```
Verificare a doua zi: `tail -5 ~/backup-odoo.log` → ultima linie e „Backup switch_prod gata”.

Scriptul păstrează 7 zile pe server și 30 de zile pe Drive.

## 6. Test de restaurare (o dată pe lună)
Un backup care nu a fost restaurat niciodată nu e încă un backup. Restaurează într-o bază de test,
**nu** peste cea de producție:
```bash
F=$(rclone lsf gdrive-crypt:odoo-backup --include "*.dump" | sort | tail -1)
rclone copy "gdrive-crypt:odoo-backup/$F" /tmp/restore/
docker compose exec -T db sh -c 'createdb -U "$POSTGRES_USER" restore_test'
docker compose exec -T db sh -c 'pg_restore -U "$POSTGRES_USER" -d restore_test --no-owner' < "/tmp/restore/$F"
docker compose exec -T db sh -c 'psql -U "$POSTGRES_USER" -d restore_test -c "select count(*) from crm_lead"'
# curățare
docker compose exec -T db sh -c 'dropdb -U "$POSTGRES_USER" restore_test' && rm -rf /tmp/restore
```
Numărul de oportunități trebuie să fie cel din CRM.
