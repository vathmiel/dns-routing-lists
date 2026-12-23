# DNS & Routing Lists (Auto-updated every 6 hours)

Автоматически собираемый раз в **6 часов** набор из четырёх готовых списков под личный VPN-сервер и DNS-резолвер:

| Список | Назначение | Основные артефакты в `dist/` |
| :--- | :--- | :--- |
| **`comfort`** | DNS-блокировка для пользователей VPN (минимум ложных срабатываний): `OISD Big` + `AdGuard DNS Filter` (RU/СНГ) + `HaGeZi TIF Medium` + `HaGeZi Referral Allowlist` | `adblock.txt`, `domains.txt`, `hosts.txt`, `rpz.txt`, `sing-box.srs` |
| **`strict`** | Жёсткая DNS-блокировка для себя: `HaGeZi Multi Pro++` + `TIF Full` + `Badware Hoster` + `Spam TLDs` + `AdGuard DNS` + DNS-валидированный срез `AdGuard Russian` + ручной RU/СНГ телеметрия-слой + защитный allowlist | `adblock.txt`, `domains.txt`, `hosts.txt`, `rpz.txt`, `sing-box.srs` |
| **`user-direct`** | Клиентский список прямой маршрутизации на основе `hydraponique/roscomvpn-routing`: `whitelist`, `category-ru`, `apple`, `microsoft`, `pinterest`, игры (`steam`, `epic-games`, `riot`, `escapefromtarkov`, `faceit`) + `geoip:whitelist` и `geoip:direct` | `sing-box.srs`, `sing-box.json`, `domains.txt`, `ip_cidr.txt` |
| **`server-block`** | Серверный список защиты VPS (`drop`/`reject`) на основе `hydraponique/roscomvpn-routing`: `geosite:private`, `geoip:private`, `geosite:torrent` | `sing-box.srs`, `sing-box.json`, `domains.txt`, `ip_cidr.txt` |

---

## Быстрый старт (автообновление через GitHub Actions)

1. Создайте репозиторий на GitHub (публичный — чтобы отдавать файлы через `raw.githubusercontent.com` или `cdn.jsdelivr.net` без токена) и запушьте эту папку:
   ```bash
   cd dns-routing-lists
   git init -b main
   git add .
   git commit -m "Initial DNS & routing lists generator"
   git remote add origin https://github.com/vathmiel/dns-routing-lists.git
   git push -u origin main
   ```
2. В настройках репозитория (**Settings → Actions → General → Workflow permissions**) убедитесь, что включено **Read and write permissions**.
3. Workflow `.github/workflows/build.yml` автоматически запустится сразу после пуша и опубликует готовые артефакты в отдельную orphan-ветку **`dist`** (всегда ровно 1 коммит — история Git не раздувается), а затем будет пересобирать их **каждые 6 часов** (`0 */6 * * *`) и при каждом изменении `config/` или `lists/`.

### Локальный запуск (или через cron на своём VPS)

Требуются `node` (18+), `python3` (3.10+) и бинарник `sing-box` в `PATH`:
```bash
npm install
bash scripts/build.sh
```
Для обновления раз в 6 часов на сервере через `crontab -e`:
```cron
0 */6 * * * cd /opt/dns-routing-lists && bash scripts/build.sh >> /var/log/dns-lists.log 2>&1
```

---

## Как легко подключать готовые списки

Замените `vathmiel/dns-routing-lists` на ваш GitHub. Все собранные файлы лежат в корне ветки **`dist`**:
* `https://raw.githubusercontent.com/vathmiel/dns-routing-lists/dist/...` (обновляется через ~5 минут после сборки)
* `https://cdn.jsdelivr.net/gh/vathmiel/dns-routing-lists@dist/...` (быстрый CDN, кэш до ~12 часов)

### 1. AdGuard Home / Pi-hole v6 / Blocky
* **Для профиля пользователей (`comfort`):**
  `https://raw.githubusercontent.com/vathmiel/dns-routing-lists/dist/comfort/adblock.txt`
* **Для личного профиля (`strict`):**
  `https://raw.githubusercontent.com/vathmiel/dns-routing-lists/dist/strict/adblock.txt`

*(Для SmartDNS / Technitium можно использовать `domains.txt`, для Unbound / BIND / Knot — `rpz.txt` с готовыми `rpz-passthru.` правилами.)*

### 2. Клиентский `sing-box` (`user-direct`)
```json
{
  "route": {
    "rule_set": [
      {
        "tag": "user-direct",
        "type": "remote",
        "format": "binary",
        "url": "https://raw.githubusercontent.com/vathmiel/dns-routing-lists/dist/user-direct/sing-box.srs",
        "download_detour": "proxy",
        "update_interval": "6h"
      }
    ],
    "rules": [
      { "rule_set": ["user-direct"], "outbound": "direct" }
    ],
    "final": "proxy"
  }
}
```
> **Примечание по Twitch:** категория `twitch` не включена в `user-direct` по умолчанию, потому что в `roscomvpn-routing` для отключения рекламы на Twitch правило `twitch-ads` должно стоять выше `twitch`. Если хотите разгрузить Twitch — добавьте `twitch` в `config/routing.json` и поставьте `twitch-ads.srs` на клиенте выше `user-direct`.

### 3. Серверный `sing-box` (`server-block`)
```json
{
  "route": {
    "rule_set": [
      {
        "tag": "server-block",
        "type": "remote",
        "format": "binary",
        "url": "https://raw.githubusercontent.com/vathmiel/dns-routing-lists/dist/server-block/sing-box.srs",
        "update_interval": "6h"
      }
    ],
    "rules": [
      { "protocol": ["bittorrent"], "action": "reject" },
      { "rule_set": ["server-block"], "action": "reject" }
    ],
    "final": "direct"
  }
}
```

---

## Как редактировать списки под себя (без правки кода)

| Что хотите изменить | Какой файл править |
| :--- | :--- |
| Разблокировать домен для пользователей | `lists/comfort-allow.txt` (1 домен на строку) |
| Заблокировать доп. домен для пользователей | `lists/comfort-deny.txt` |
| Защитить домен от блокировки в `strict` | `lists/strict-allow.txt` |
| Дополнить RU/СНГ телеметрию или личные блоки в `strict` | `lists/strict-ru-telemetry.txt` / `lists/strict-deny.txt` |
| Добавить `Native Trackers` (Windows/Apple/Samsung/Xiaomi/LG) | Добавить URL в `config/strict.compiler.json` |
| Добавить или убрать домены/CIDR в `user-direct` | `lists/user-direct-extra.txt` / `lists/user-direct-exclude.txt` |
| Добавить или убрать домены/CIDR в `server-block` | `lists/server-block-extra.txt` / `lists/server-block-exclude.txt` |
| Изменить набор категорий `roscomvpn-routing` | `config/routing.json` |
