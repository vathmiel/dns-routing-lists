# Обслуживание и кастомизация

Любое изменение в `config/` или `lists/` после пуша в ветку `main` автоматически запускает GitHub Actions и пересобирает ветку `dist` за ~2 минуты.

---

## 1. Как редактировать списки под себя

### Разблокировать домен (если что-то сломалось)
Откройте нужный файл и добавьте **точный поддомен** (не корневой домен, чтобы не пробивать лишнюю дыру в защите):
* Для пользователей VPN: [`lists/comfort-allow.txt`](../lists/comfort-allow.txt)
* Для себя: [`lists/strict-allow.txt`](../lists/strict-allow.txt)

Формат — один домен на строку (комментарии через `#` или `!`):
```text
api.needed-service.ru
cdn.bank-example.ru
```
Скрипт сам вычистит этот домен и его поддомены на этапе сборки и добавит `@@||domain^` (в `adblock.txt`) и `CNAME rpz-passthru.` (в `rpz.txt`).

### Добавить дополнительную блокировку DNS
* Для пользователей: [`lists/comfort-deny.txt`](../lists/comfort-deny.txt)
* Для себя: [`lists/strict-deny.txt`](../lists/strict-deny.txt) или [`lists/strict-ru-telemetry.txt`](../lists/strict-ru-telemetry.txt)

Формат — AdBlock (`||example.com^` блокирует домен и все его поддомены):
```text
||tracker.example.ru^
```

### Добавить `HaGeZi Native Trackers` под ваши устройства (в `strict`)
Откройте [`config/strict.compiler.json`](../config/strict.compiler.json) и добавьте в массив `sources` только нужные вам платформы (например, Windows и Apple):

```json
{
  "name": "HaGeZi Native Windows/Office Trackers",
  "source": "https://raw.githubusercontent.com/hagezi/dns-blocklists/main/adblock/native.winoffice.txt",
  "type": "adblock",
  "transformations": ["RemoveComments"]
},
{
  "name": "HaGeZi Native Apple Trackers",
  "source": "https://raw.githubusercontent.com/hagezi/dns-blocklists/main/adblock/native.apple.txt",
  "type": "adblock",
  "transformations": ["RemoveComments"]
}
```

Доступные файлы в `hagezi/dns-blocklists/main/adblock/`:
`native.winoffice.txt`, `native.apple.txt`, `native.samsung.txt`, `native.xiaomi.txt`, `native.huawei.txt`, `native.lgwebos.txt`, `native.amazon.txt`, `native.roku.txt`, `native.oppo-realme.txt`, `native.vivo.txt`, `native.tiktok.txt`.

### Изменить маршрутизацию (`user-proxy` / `user-direct` / `server-block` / `server-warp`)
* **Добавить/убрать отдельные домены или подсети:** правьте соответствующие пары файлов в `lists/`:
  * [`lists/user-proxy-extra.txt`](../lists/user-proxy-extra.txt) / [`lists/user-proxy-exclude.txt`](../lists/user-proxy-exclude.txt)
  * [`lists/user-direct-extra.txt`](../lists/user-direct-extra.txt) / [`lists/user-direct-exclude.txt`](../lists/user-direct-exclude.txt)
  * [`lists/server-block-extra.txt`](../lists/server-block-extra.txt) / [`lists/server-block-exclude.txt`](../lists/server-block-exclude.txt)
  * [`lists/server-warp-extra.txt`](../lists/server-warp-extra.txt) / [`lists/server-warp-exclude.txt`](../lists/server-warp-exclude.txt) *(если какой-то сервис работает лучше напрямую с IP VPS, чем через Cloudflare WARP — просто допишите его домен в `server-warp-exclude.txt`)*

  Поддерживаемый синтаксис:
  ```text
  example.ru                 # domain_suffix (example.ru и *.example.ru)
  full:exact.example.ru      # точное совпадение домена
  keyword:myservice          # domain_keyword
  regex:^cdn[0-9]+\.site\.ru$ # domain_regex
  192.0.2.0/24               # IPv4 CIDR
  2001:db8::/32              # IPv6 CIDR
  ```
* **Добавить/убрать целую категорию `roscomvpn-routing`:** правьте [`config/routing.json`](../config/routing.json).

---

## 2. Поиск причины блокировки (разбор жалоб пользователей)

1. Откройте **Query Log** в `agh-comfort` (или лог вашего DNS-резолвера) в момент воспроизведения проблемы.
2. Найдите заблокированный домен (помечен красным).
3. Для временного быстрого фикса разблокируйте его прямо в UI AdGuard Home, а чтобы правка сохранилась навсегда — добавьте этот домен в [`lists/comfort-allow.txt`](../lists/comfort-allow.txt) и запушьте в `main`.
4. Чтобы понять, какой именно апстрим заблокировал домен в `strict`, можно воспользоваться поиском в [HaGeZi Blocklist Lookup](https://github.com/hagezi/dns-blocklists).

---

## 3. Ручной запуск и локальная сборка

### Запустить пересборку в GitHub Actions вручную
Через веб-интерфейс: **Actions → Build DNS & Routing Lists → Run workflow**, либо через CLI:
```bash
gh workflow run build.yml --repo vathmiel/dns-routing-lists
```

### Собрать локально (на ПК или на своём VPS)
Требования: **Node.js 18+**, **Python 3.10+**, бинарник **`sing-box`** в `PATH` (или через переменную `SING_BOX_BIN=/path/to/sing-box`).

```bash
npm install
bash scripts/build.sh
```
Готовые файлы появятся в локальной папке `dist/` (она добавлена в `.gitignore` и не попадёт в коммит `main`).

Если захотите перенести автосборку на свой сервер через `cron`:
```cron
0 */6 * * * cd /opt/dns-routing-lists && bash scripts/build.sh >> /var/log/dns-lists.log 2>&1
```

---

## 4. Эксплуатационные нюансы GitHub Actions

* **Авто-пауза через 60 дней без ручных коммитов:** GitHub может приостановить `schedule`-триггер, если в репозиторий 60 дней не было ручной активности. В этом случае на почту придёт уведомление — достаточно нажать **Enable workflow** во вкладке Actions (или выполнить `gh workflow enable build.yml`).
* **Точность расписания:** cron в GitHub Actions может стартовать с задержкой 5–30 минут — для 6-часового цикла обновления списков это не критично.
* **Чистота истории:** ветка `dist` перезаписывается одним коммитом (`--force`), поэтому локально клонировать или пуллить ветку `dist` не нужно — используйте её только как источник для скачивания файлов по HTTPS.
