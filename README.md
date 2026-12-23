# DNS & Routing Lists

[![Build DNS & Routing Lists](https://github.com/vathmiel/dns-routing-lists/actions/workflows/build.yml/badge.svg)](https://github.com/vathmiel/dns-routing-lists/actions/workflows/build.yml)

Автоматически обновляемый каждые **6 часов** генератор оптимизированных списков для личного DNS-резолвера и `sing-box` VPN.

Собранные артефакты публикуются в отдельную orphan-ветку **[`dist`](https://github.com/vathmiel/dns-routing-lists/tree/dist)** (всегда ровно 1 коммит — история репозитория не разрастается).

---

## Готовые списки и прямые ссылки

Актуальная статистика последней сборки и дата обновления: **[`MANIFEST.md`](https://raw.githubusercontent.com/vathmiel/dns-routing-lists/dist/MANIFEST.md)** · **[`stats.json`](https://raw.githubusercontent.com/vathmiel/dns-routing-lists/dist/stats.json)**

| Список | Назначение | Основная ссылка (`raw.githubusercontent.com`) | Все доступные форматы в ветке `dist` |
| :--- | :--- | :--- | :--- |
| **`comfort`** | DNS-фильтрация для пользователей VPN (минимум ложных срабатываний + RU/СНГ) | [`comfort/adblock.txt`](https://raw.githubusercontent.com/vathmiel/dns-routing-lists/dist/comfort/adblock.txt) | `adblock.txt`, `domains.txt`, `hosts.txt`, `rpz.txt`, `sing-box.srs`, `sing-box.json` |
| **`strict`** | Жёсткая DNS-фильтрация для себя (реклама, трекеры, безопасность, спам-TLD, сильный RU/СНГ) | [`strict/adblock.txt`](https://raw.githubusercontent.com/vathmiel/dns-routing-lists/dist/strict/adblock.txt) | `adblock.txt`, `domains.txt`, `hosts.txt`, `rpz.txt`, `sing-box.srs`, `sing-box.json` |
| **`user-proxy`** | Клиентский приоритетный обход `proxy` (**выше `user-direct`**: YouTube GGC, TG, GitHub, AI, Copilot, Discord, Meta, X, Twitch-ads) | [`user-proxy/sing-box.srs`](https://raw.githubusercontent.com/vathmiel/dns-routing-lists/dist/user-proxy/sing-box.srs) | `sing-box.srs`, `sing-box.json`, `domains.txt`, `ip_cidr.txt` |
| **`user-direct`** | Клиентская маршрутизация `direct` (RU/BY, пуши, игры) на основе `roscomvpn-routing` | [`user-direct/sing-box.srs`](https://raw.githubusercontent.com/vathmiel/dns-routing-lists/dist/user-direct/sing-box.srs) | `sing-box.srs`, `sing-box.json`, `domains.txt`, `ip_cidr.txt` |
| **`server-block`** | Серверная защита VPS (`reject`/`drop`: приватные сети и торренты) | [`server-block/sing-box.srs`](https://raw.githubusercontent.com/vathmiel/dns-routing-lists/dist/server-block/sing-box.srs) | `sing-box.srs`, `sing-box.json`, `domains.txt`, `ip_cidr.txt` |
| **`server-warp`** | Выборочный Cloudflare WARP на VPS (AI-платформы, капризные SaaS/стриминги без тяжёлого YouTube/TG) | [`server-warp/sing-box.srs`](https://raw.githubusercontent.com/vathmiel/dns-routing-lists/dist/server-warp/sing-box.srs) | `sing-box.srs`, `sing-box.json`, `domains.txt`, `ip_cidr.txt` |

> **CDN-зеркало (jsDelivr):** любой файл из ветки `dist` также доступен по адресу `https://cdn.jsdelivr.net/gh/vathmiel/dns-routing-lists@dist/<путь>` (кэш до ~12 часов; у `raw.githubusercontent.com` кэш ~5 минут).

---

## Быстрое подключение

* **AdGuard Home / Pi-hole v6 / Blocky:** добавьте `comfort/adblock.txt` для профиля пользователей и `strict/adblock.txt` для личного профиля.
* **Клиентский `sing-box`:** подключите `user-proxy/sing-box.srs` (`proxy`, **выше**) и `user-direct/sing-box.srs` (`direct`) с `"download_detour": "proxy"`, `"update_interval": "6h"` и `"final": "proxy"`.
* **Серверный `sing-box`:** подключите `server-block/sing-box.srs` (`reject` + `protocol: ["bittorrent"]`) и опционально `server-warp/sing-box.srs` (`warp`).

Готовые конфиги для всех резолверов и `sing-box` находятся в **[docs/USAGE.md](docs/USAGE.md)**.

---

## Документация

| Документ | Содержание |
| :--- | :--- |
| **[docs/ARCHITECTURE.md](docs/ARCHITECTURE.md)** | Схема пайплайна сборки, оптимизации (схлопывание поддоменов, CIDR, `$denyallow`, `OR`-логика `sing-box`) и публикация в ветку `dist` |
| **[docs/LISTS.md](docs/LISTS.md)** | Полный разбор источников каждого из 6 списков, отличия `comfort`/`strict` и `user-proxy`/`server-warp`, RU/СНГ-логика и описание всех форматов |
| **[docs/USAGE.md](docs/USAGE.md)** | Готовые примеры интеграции: AdGuard Home (2 профиля), Blocky, Pi-hole v6, Unbound/BIND (RPZ), SmartDNS, клиентский и серверный `sing-box` |
| **[docs/MAINTENANCE.md](docs/MAINTENANCE.md)** | Добавление исключений и доменов, подключение `HaGeZi Native Trackers`, разбор поломок, локальный запуск и нюансы GitHub Actions |

---

## Структура репозитория

```text
.
├── .github/workflows/build.yml   # Автосборка каждые 6 часов и публикация в orphan-ветку dist
├── config/
│   ├── comfort.compiler.json     # Источники @adguard/hostlist-compiler для comfort
│   ├── strict.compiler.json      # Источники @adguard/hostlist-compiler для strict
│   └── routing.json              # Категории roscomvpn-geosite / roscomvpn-geoip
├── lists/
│   ├── comfort-allow.txt         # Белый список comfort (1 домен на строку)
│   ├── comfort-deny.txt          # Доп. блокировки comfort
│   ├── strict-allow.txt          # Защитный белый список strict (auth/captcha/банки)
│   ├── strict-ru-telemetry.txt   # Курируемая RU/СНГ-телеметрия и счётчики для strict
│   ├── strict-deny.txt           # Доп. блокировки strict
│   ├── user-proxy-extra.txt      # Доп. домены/CIDR в user-proxy (Discord, Meta, X, AI/Dev)
│   ├── user-proxy-exclude.txt    # Исключения из user-proxy
│   ├── user-direct-extra.txt     # Доп. домены/CIDR в user-direct
│   ├── user-direct-exclude.txt   # Исключения из user-direct
│   ├── server-block-extra.txt    # Доп. домены/CIDR в server-block
│   ├── server-block-exclude.txt  # Исключения из server-block
│   ├── server-warp-extra.txt     # Доп. домены/CIDR в server-warp
│   └── server-warp-exclude.txt   # Исключения из server-warp (в direct с IP VPS)
├── scripts/
│   ├── build.sh                  # Единый скрипт полной сборки
│   ├── prepare_exclusions.py     # Генерация regex-исключений из allowlist
│   ├── convert_dns.py            # Оптимизация и экспорт DNS-списков (5 форматов + TLD)
│   └── build_routing.py          # Слияние .srs из roscomvpn, сжатие CIDR и компиляция
└── docs/                         # Подробная документация
```
