# Руководство по подключению

Все ссылки ниже указывают на orphan-ветку `dist` репозитория `vathmiel/dns-routing-lists`:

* Базовый URL (обновление ~5 мин после сборки): `https://raw.githubusercontent.com/vathmiel/dns-routing-lists/dist`
* CDN-зеркало (jsDelivr, кэш до ~12 ч): `https://cdn.jsdelivr.net/gh/vathmiel/dns-routing-lists@dist`

---

## 1. AdGuard Home (рекомендуемая двухпрофильная схема)

Для полного разделения списков и логов пользователей на одном сервере (8 GB RAM) проще всего поднять **2 контейнера AdGuard Home** строго на `127.0.0.1`:
* **`agh-strict`** (`127.0.0.1:5351`) — для вас;
* **`agh-comfort`** (`127.0.0.1:5352`) — для остальных пользователей VPN.

В веб-интерфейсе каждого инстанса (**Filters → DNS blocklists → Add blocklist → Add a custom list**):
* В **`agh-comfort`** добавьте **одну** ссылку:
  ```text
  https://raw.githubusercontent.com/vathmiel/dns-routing-lists/dist/comfort/adblock.txt
  ```
* В **`agh-strict`** добавьте **одну** ссылку:
  ```text
  https://raw.githubusercontent.com/vathmiel/dns-routing-lists/dist/strict/adblock.txt
  ```
* В **Filters → DNS blocklists** поставьте интервал обновления: **6 hours** (или **12 hours**).

> **Важно:** в AdGuard Home поддерживаются и `||*.tld^$denyallow=...`, и `@@||allow^` прямо внутри `adblock.txt`, поэтому дополнительные списки исключений в UI подключать не требуется.

---

## 2. Blocky (один сервис, разделение по профилям)

Если вы предпочитаете Infrastructure-as-Code без веб-панели, `Blocky` умеет назначать `comfort` и `strict` разным профилям прямо в одном `config.yml` (и различать их по DoH-пути `/dns-query/strict` и `/dns-query/comfort`):

```yaml
ports:
  dns: 127.0.0.1:5353
  http: 127.0.0.1:4000

upstreams:
  groups:
    default:
      - 127.0.0.1:5335 # Локальный Unbound (или https://dns.quad9.net/dns-query)

blocking:
  denylists:
    comfort:
      - https://raw.githubusercontent.com/vathmiel/dns-routing-lists/dist/comfort/adblock.txt
    strict:
      - https://raw.githubusercontent.com/vathmiel/dns-routing-lists/dist/strict/adblock.txt

  clientGroupsBlock:
    default:
      - comfort
    strict:
      - strict

  refreshPeriod: 6h

caching:
  minTime: 5m
  maxTime: 30m
  prefetching: true
```

---

## 3. Pi-hole v6 (Group Management)

1. В разделе **Groups** создайте группы `Comfort` (или используйте `Default`) и `Strict`.
2. В **Lists** добавьте:
   * `https://raw.githubusercontent.com/vathmiel/dns-routing-lists/dist/comfort/adblock.txt` → назначьте группе `Default`.
   * `https://raw.githubusercontent.com/vathmiel/dns-routing-lists/dist/strict/adblock.txt` → назначьте группе `Strict`.
3. В **Clients** привяжите свои устройства к группе `Strict`.

---

## 4. Unbound / BIND9 (RPZ)

Для рекурсивного резолвера без промежуточного прокси используйте `rpz.txt` (он уже содержит `CNAME rpz-passthru.` для белых списков и `$denyallow`):

1. Скачивайте файл по cron раз в 6 часов (например, в `/etc/unbound/rpz-strict.zone` + `unbound-control auth_zone_reload rpz.strict`):
   ```bash
   curl -fsSL https://raw.githubusercontent.com/vathmiel/dns-routing-lists/dist/strict/rpz.txt \
     -o /etc/unbound/rpz-strict.zone.tmp \
     && mv /etc/unbound/rpz-strict.zone.tmp /etc/unbound/rpz-strict.zone \
     && unbound-control auth_zone_reload rpz.strict
   ```
2. Подключите зону в `/etc/unbound/unbound.conf`:
   ```text
   server:
       module-config: "respip validator iterator"

   rpz:
       name: "rpz.strict"
       zonefile: "/etc/unbound/rpz-strict.zone"
   ```

---

## 5. SmartDNS

```text
domain-set -name block-strict -file /etc/smartdns/strict-domains.txt
address /domain-set:block-strict/#
```
Обновляйте `/etc/smartdns/strict-domains.txt` из `.../dist/strict/domains.txt` по cron раз в 6 часов и делайте `systemctl reload smartdns`.

---

## 6. Серверный `sing-box` (зарубежный VPS + опциональный Cloudflare WARP)

В серверном `sing-box` (v1.11 / v1.12+):
* **`route`** использует `server-block` для защиты VPS (приватные сети + торренты) и опционально `server-warp` для выборочного вывода AI/капризных сервисов через нативный `wireguard` WARP (`mtu: 1280`);
* **`dns`** маршрутизирует запросы вашего `auth_user` в `agh-strict` (`127.0.0.1:5351`), а всех остальных — в `agh-comfort` (`127.0.0.1:5352`).

```json
{
  "dns": {
    "servers": [
      {
        "type": "udp",
        "tag": "dns-strict",
        "server": "127.0.0.1",
        "server_port": 5351
      },
      {
        "type": "udp",
        "tag": "dns-comfort",
        "server": "127.0.0.1",
        "server_port": 5352
      }
    ],
    "rules": [
      {
        "auth_user": ["your-admin-username"],
        "action": "route",
        "server": "dns-strict"
      }
    ],
    "final": "dns-comfort"
  },
  "route": {
    "rule_set": [
      {
        "tag": "server-block",
        "type": "remote",
        "format": "binary",
        "url": "https://raw.githubusercontent.com/vathmiel/dns-routing-lists/dist/server-block/sing-box.srs",
        "update_interval": "6h"
      },
      {
        "tag": "server-warp",
        "type": "remote",
        "format": "binary",
        "url": "https://raw.githubusercontent.com/vathmiel/dns-routing-lists/dist/server-warp/sing-box.srs",
        "update_interval": "6h"
      }
    ],
    "rules": [
      { "action": "sniff" },
      { "protocol": ["bittorrent"], "action": "reject" },
      { "rule_set": ["server-block"], "action": "reject" },
      { "rule_set": ["server-warp"], "outbound": "warp" }
    ],
    "final": "direct"
  }
}
```
> Если WARP на сервере пока не подключён — просто уберите `server-warp` из `rule_set` и `rules`, остальной конфиг останется неизменным. При подключении WARP через `wireguard` outbound обязательно указывайте `"mtu": 1280`.

---

## 7. Клиентский `sing-box` (ПК / телефон / роутер в РФ)

Обратите внимание на порядок правил: **`user-proxy` строго выше `user-direct`** (чтобы YouTube GGC, Copilot/Xbox, Habr/4PDA и Twitch-ads не перехватывались в `direct`):

```json
{
  "route": {
    "rule_set": [
      {
        "tag": "user-proxy",
        "type": "remote",
        "format": "binary",
        "url": "https://raw.githubusercontent.com/vathmiel/dns-routing-lists/dist/user-proxy/sing-box.srs",
        "download_detour": "proxy",
        "update_interval": "6h"
      },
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
      { "action": "sniff" },
      { "ip_is_private": true, "outbound": "direct" },
      { "rule_set": ["user-proxy"], "outbound": "proxy" },
      { "rule_set": ["user-direct"], "outbound": "direct" }
    ],
    "final": "proxy"
  }
}
```

> **Совет:** всегда оставляйте `"download_detour": "proxy"` на клиенте в РФ, чтобы `user-direct/sing-box.srs` стабильно обновлялся через VPN-туннель, даже если провайдер ограничивает доступ к GitHub.

---

## 8. Роутеры (OpenWrt / MikroTik / Keenetic)

Для систем, не использующих `sing-box`, берите готовые плоские файлы:
* Домены `user-direct`: `https://raw.githubusercontent.com/vathmiel/dns-routing-lists/dist/user-direct/domains.txt`
* Схлопнутые CIDR `user-direct`: `https://raw.githubusercontent.com/vathmiel/dns-routing-lists/dist/user-direct/ip_cidr.txt`
